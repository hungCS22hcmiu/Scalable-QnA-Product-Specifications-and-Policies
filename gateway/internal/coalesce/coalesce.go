// Package coalesce collapses concurrent duplicate work onto a single execution.
//
// Why the gateway needs it: N identical questions arriving together are N Tier-1 misses, and
// without coalescing each one takes a generation permit and runs the LLM. On a machine whose
// whole thesis is that generation is the scarce resource, that is the worst possible way to spend
// it -- and it also corrupts the measurement, because the no-cache baseline's generation count
// then depends on the load generator's concurrency rather than on the workload's redundancy.
//
// Hand-rolled rather than golang.org/x/sync/singleflight: a new dependency requires sign-off
// for a new dependency, and the shape is forty lines.
package coalesce

import (
	"fmt"
	"sync"
)

// Group runs one function per key at a time. The zero value is ready to use.
type Group[T any] struct {
	mu sync.Mutex
	m  map[string]*call[T]
}

type call[T any] struct {
	done chan struct{}
	val  T
	err  error

	// epoch is the dataset epoch the leader retrieved under, 0 when it is unknown (the retrieval
	// failed). Immutable after the call is created.
	epoch uint64

	// waiting counts callers that joined this execution instead of starting their own. It is
	// guarded by Group.mu, and it is the raw signal for "generations avoided by coalescing" --
	// a quantity distinct from cache hits and not derivable from them.
	waiting int
}

// joins is the rule of DoAt: may a caller of epoch c join a running call of epoch r?
// Two unknown epochs join each other. A known caller joins a run of the same or a newer epoch, because
// that run read text at least as new as the caller's own retrieval. Anything else must not: an unknown
// caller never joins a known run (and the reverse), and a caller that retrieved after an edit never
// joins a run that started before it.
func joins(r, c uint64) bool {
	if r == 0 && c == 0 {
		return true
	}
	return c > 0 && r >= c
}

// Do runs fn for key, or waits for an in-flight call with the same key and returns its result.
// It is DoAt with an unknown epoch.
func (g *Group[T]) Do(key string, fn func() (T, error)) (val T, err error, shared bool) {
	return g.DoAt(key, 0, fn)
}

// DoAt runs fn for key, or waits for an in-flight call with the same key and returns its result.
// shared reports whether this caller waited on someone else's execution rather than running fn --
// it is what lets a run count generations avoided by coalescing separately from cache hits.
//
// epoch is the dataset epoch the caller retrieved under. A caller joins a running call only when
// joins(running, caller) holds (see joins). A caller with a known epoch that cannot join takes over
// the key: later callers meet it, and the old call's end does not delete the new key (release). A caller
// with an unknown epoch that cannot join runs alone and does not take the key.
//
// fn runs under the LEADER's context, so a leader that is cancelled fails every follower. This matches
// golang.org/x/sync/singleflight. The group does not choose a new leader itself: the handler calls
// DoAt again in a loop when the error says the leader's client left (finding F-D), and the first
// caller of the next round leads while the others share.
func (g *Group[T]) DoAt(key string, epoch uint64, fn func() (T, error)) (val T, err error, shared bool) {
	g.mu.Lock()
	running, taken := g.m[key]
	if taken && joins(running.epoch, epoch) {
		running.waiting++
		g.mu.Unlock()
		<-running.done
		return running.val, running.err, true
	}
	c := &call[T]{done: make(chan struct{}), epoch: epoch}
	if g.m == nil {
		g.m = make(map[string]*call[T])
	}
	if !taken || epoch > 0 {
		g.m[key] = c
	}
	g.mu.Unlock()

	// The key is removed BEFORE the waiters are released. Releasing first would let a waiter
	// wake, issue the same key, find the finished call still in the map and block on a channel
	// that is already closed -- returning a stale result forever after.
	defer func() {
		// A panic in fn must not hand every follower a zero value with a nil error -- they would
		// serve it as a successful answer. Convert it to an error for them, then re-panic so the
		// leader's own request still fails loudly.
		if r := recover(); r != nil {
			c.err = fmt.Errorf("coalesce: shared call panicked: %v", r)
			g.release(key, c)
			panic(r)
		}
		g.release(key, c)
	}()

	c.val, c.err = fn()
	return c.val, c.err, false
}

// release removes the key BEFORE waking the waiters. Waking first would let a waiter re-issue the
// same key, find the finished call still in the map, and block on a channel that is already
// closed -- returning that one stale result to every future caller of the key.
//
// It deletes the key only if the key still points to THIS call: a newer caller may have taken the
// key over, and an unknown-epoch caller that ran alone never held it.
func (g *Group[T]) release(key string, c *call[T]) {
	g.mu.Lock()
	if g.m[key] == c {
		delete(g.m, key)
	}
	g.mu.Unlock()
	close(c.done)
}

// inflight reports how many keys are currently executing. Test seam: it is what lets a test wait
// for the leader to be registered rather than sleep and hope.
func (g *Group[T]) inflight() int {
	g.mu.Lock()
	defer g.mu.Unlock()
	return len(g.m)
}

// Waiters reports how many callers are blocked on key's in-flight call. A test seam for packages
// that coalesce through a Group (httpapi's coalescing test); never call it on a request path,
// since it takes the group's lock.
func (g *Group[T]) Waiters(key string) int { return g.waiters(key) }

// waiters reports how many callers are blocked on key. Test seam, same reason.
func (g *Group[T]) waiters(key string) int {
	g.mu.Lock()
	defer g.mu.Unlock()
	if c, ok := g.m[key]; ok {
		return c.waiting
	}
	return 0
}
