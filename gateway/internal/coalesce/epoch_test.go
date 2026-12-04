package coalesce

import (
	"testing"
)

// Item 7.0a: DoAt joins a running call only when that call's epoch is the same or newer, so a request
// that retrieved after an edit never receives an answer generated from the text before it.

// held is one running call that blocks until release is closed.
type held struct {
	release chan struct{}
	done    chan outcome
}

type outcome struct {
	val    string
	err    error
	shared bool
}

// lead starts DoAt(key, epoch) with a function that waits for release and returns val, and waits until
// the key points to a call of that epoch.
func lead(t *testing.T, g *Group[string], key string, epoch uint64, val string) *held {
	t.Helper()
	h := &held{release: make(chan struct{}), done: make(chan outcome, 1)}
	go func() {
		v, err, shared := g.DoAt(key, epoch, func() (string, error) {
			<-h.release
			return val, nil
		})
		h.done <- outcome{v, err, shared}
	}()
	spinUntil(func() bool { e, ok := keyEpoch(g, key); return ok && e == epoch })
	return h
}

func (h *held) finish() outcome {
	close(h.release)
	return <-h.done
}

func keyEpoch(g *Group[string], key string) (uint64, bool) {
	g.mu.Lock()
	defer g.mu.Unlock()
	c, ok := g.m[key]
	if !ok {
		return 0, false
	}
	return c.epoch, true
}

// asyncDoAt runs DoAt with a function that returns val at once.
func asyncDoAt(g *Group[string], key string, epoch uint64, val string) chan outcome {
	ch := make(chan outcome, 1)
	go func() {
		v, err, shared := g.DoAt(key, epoch, func() (string, error) { return val, nil })
		ch <- outcome{v, err, shared}
	}()
	return ch
}

func TestDoAtSameEpochShares(t *testing.T) {
	var g Group[string]
	leader := lead(t, &g, "k", 7, "old")
	follower := asyncDoAt(&g, "k", 7, "SECOND EXECUTION")
	spinUntil(func() bool { return g.waiters("k") == 1 })
	if got := leader.finish(); got.shared || got.val != "old" {
		t.Fatalf("leader: %+v", got)
	}
	if got := <-follower; !got.shared || got.val != "old" {
		t.Fatalf("follower of the same epoch: %+v, want it to share the leader's result", got)
	}
}

func TestDoAtAnOlderCallerJoinsANewerRun(t *testing.T) {
	var g Group[string]
	leader := lead(t, &g, "k", 8, "new")
	follower := asyncDoAt(&g, "k", 7, "SECOND EXECUTION")
	spinUntil(func() bool { return g.waiters("k") == 1 })
	leader.finish()
	if got := <-follower; !got.shared || got.val != "new" {
		t.Fatalf("an older caller: %+v, want it to share the newer run", got)
	}
}

func TestDoAtANewerCallerTakesTheKeyAndRuns(t *testing.T) {
	var g Group[string]
	oldRun := lead(t, &g, "k", 7, "old")
	newRun := lead(t, &g, "k", 8, "new") // runs its own function: lead waits for the key to point to epoch 8
	// A later caller of epoch 8 meets the NEW run.
	follower := asyncDoAt(&g, "k", 8, "SECOND EXECUTION")
	spinUntil(func() bool { return g.waiters("k") == 1 })

	if got := newRun.finish(); got.shared || got.val != "new" {
		t.Fatalf("the newer caller: %+v, want it to run and not share", got)
	}
	if got := <-follower; !got.shared || got.val != "new" {
		t.Fatalf("a caller of epoch 8: %+v, want it to share the new run, not the old one", got)
	}
	if got := oldRun.finish(); got.val != "old" {
		t.Fatalf("the old run's own result: %+v", got)
	}
}

func TestDoAtZeroJoinsOnlyZero(t *testing.T) {
	var g Group[string]

	// Unknown joins unknown.
	unknown := lead(t, &g, "u", 0, "u-answer")
	same := asyncDoAt(&g, "u", 0, "SECOND EXECUTION")
	spinUntil(func() bool { return g.waiters("u") == 1 })
	unknown.finish()
	if got := <-same; !got.shared || got.val != "u-answer" {
		t.Fatalf("0 meeting 0: %+v, want it to share", got)
	}

	// A known caller does not join an unknown run: it takes the key and runs.
	unknown = lead(t, &g, "v", 0, "u-answer")
	known := lead(t, &g, "v", 7, "k-answer")
	if got := known.finish(); got.shared || got.val != "k-answer" {
		t.Fatalf("7 meeting 0: %+v, want it to run its own function", got)
	}
	unknown.finish()
}

func TestDoAtAnUnknownCallerRunsAloneAndLeavesTheKey(t *testing.T) {
	var g Group[string]
	leader := lead(t, &g, "k", 7, "old")

	got := <-asyncDoAt(&g, "k", 0, "alone")
	if got.shared || got.val != "alone" {
		t.Fatalf("an unknown caller meeting a known run: %+v, want it to run alone", got)
	}
	// The key still points to the epoch-7 run, so an epoch-7 caller joins it.
	if e, ok := keyEpoch(&g, "k"); !ok || e != 7 {
		t.Fatalf("the key points to (%d, %v), want the epoch-7 run", e, ok)
	}
	follower := asyncDoAt(&g, "k", 7, "SECOND EXECUTION")
	spinUntil(func() bool { return g.waiters("k") == 1 })
	leader.finish()
	if got := <-follower; !got.shared || got.val != "old" {
		t.Fatalf("an epoch-7 caller after the lone run: %+v, want it to share the leader's result", got)
	}
}

func TestDoAtAnUnknownCallerKeepsThePanicBehaviour(t *testing.T) {
	var g Group[string]
	leader := lead(t, &g, "k", 7, "old")
	defer leader.finish()

	panicked := make(chan any, 1)
	go func() {
		defer func() { panicked <- recover() }()
		_, _, _ = g.DoAt("k", 0, func() (string, error) { panic("boom") })
	}()
	if r := <-panicked; r == nil {
		t.Fatal("an unknown caller that runs alone must still re-panic")
	}
	if e, ok := keyEpoch(&g, "k"); !ok || e != 7 {
		t.Fatalf("the key points to (%d, %v), want the epoch-7 run still in place", e, ok)
	}
}

func TestDoAtTheOldCallsEndDoesNotDeleteTheNewCallsKey(t *testing.T) {
	var g Group[string]
	oldRun := lead(t, &g, "k", 7, "old")
	newRun := lead(t, &g, "k", 8, "new")

	if got := oldRun.finish(); got.val != "old" {
		t.Fatalf("the old run: %+v", got)
	}
	if e, ok := keyEpoch(&g, "k"); !ok || e != 8 {
		t.Fatalf("after the old run ended the key points to (%d, %v), want the epoch-8 run", e, ok)
	}
	follower := asyncDoAt(&g, "k", 8, "SECOND EXECUTION")
	spinUntil(func() bool { return g.waiters("k") == 1 })
	newRun.finish()
	if got := <-follower; !got.shared || got.val != "new" {
		t.Fatalf("a caller after the old run ended: %+v, want it to share the new run", got)
	}
	if g.inflight() != 0 {
		t.Fatalf("%d key(s) left in the group after every call ended", g.inflight())
	}
}
