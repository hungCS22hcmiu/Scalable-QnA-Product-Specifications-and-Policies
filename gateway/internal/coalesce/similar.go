package coalesce

// The list of running questions (item 7.0a, semantic in-flight coalescing). Group above merges requests with
// the SAME words. Similar merges requests that ask the same thing in DIFFERENT words: a request that is
// similar to a question whose generation is running waits for that generation, then looks in the cache
// again, instead of starting its own LLM run.
//
// This package only says whom to wait for. It holds no permit, imports no sibling package, and never decides
// whether an answer may be reused: that stays with the Tier-2 rule in reuse/, which the waiting request runs
// again after the wait. "Similar" here means the same partition, the same epoch and a cosine of at least tau,
// where tau is the run's own threshold, passed in.

import (
	"math"
	"sync"
	"sync/atomic"
)

// Question is a running (or arriving) question.
type Question struct {
	Key       string    // the Tier-1 key: same words, same product
	Partition string    // the lane and the namespace of the request's own retrieval
	Epoch     uint64    // the dataset epoch at retrieval
	Vec       []float32 // the question's embedding; read-only, the list keeps this slice
}

// Running is one question in the list. Wait on Done, then read Answered.
type Running struct {
	q        Question
	done     chan struct{}
	answered atomic.Bool
	ended    bool // guarded by Similar.mu
	waiting  int  // callers that joined this entry; guarded by Similar.mu
}

// Done is closed when the question's leader has ended.
func (r *Running) Done() <-chan struct{} { return r.done }

// Answered reports whether the leader left an answer. Read it after Done is closed: it is set before.
func (r *Running) Answered() bool { return r.answered.Load() }

// Similar is the list of running questions. The zero value is ready to use.
type Similar struct {
	mu      sync.Mutex
	running []*Running
}

// JoinOrLead looks in the list and joins it under one lock, so two requests that arrive together cannot both
// find nothing and both lead. Exactly one of the results is non-nil.
//
// If an entry has the same Key (the same words), the caller leads: same words are merged by Group, not here.
// Otherwise the most similar entry with the same partition and epoch and a cosine of at least tau is returned
// as wait, and the caller must wait for it. With no such entry the caller joins the list and is returned as
// mine; it must call End when its run is over. The cost is one dot product per running question, and there are
// only a few.
func (s *Similar) JoinOrLead(q Question, tau float64) (wait, mine *Running) {
	s.mu.Lock()
	defer s.mu.Unlock()

	var best *Running
	bestCos := math.Inf(-1)
	for _, r := range s.running {
		if r.q.Partition != q.Partition || r.q.Epoch != q.Epoch {
			continue
		}
		if r.q.Key == q.Key {
			return nil, s.add(q)
		}
		c := cosine(r.q.Vec, q.Vec)
		// The positive form: a NaN compares false and never joins.
		if c >= tau && c > bestCos {
			best, bestCos = r, c
		}
	}
	if best != nil {
		best.waiting++
		return best, nil
	}
	return nil, s.add(q)
}

// Lead joins the list without looking. The caller must call End.
func (s *Similar) Lead(q Question) *Running {
	s.mu.Lock()
	defer s.mu.Unlock()
	return s.add(q)
}

// add appends a new entry. The caller holds s.mu.
func (s *Similar) add(q Question) *Running {
	r := &Running{q: q, done: make(chan struct{})}
	s.running = append(s.running, r)
	return r
}

// End removes r from the list and wakes everyone waiting for it. answered says whether the leader left an
// answer. It is safe with nil, and only the first call for an entry counts, so a deferred End after a normal
// one does nothing.
func (s *Similar) End(r *Running, answered bool) {
	if r == nil {
		return
	}
	s.mu.Lock()
	if r.ended {
		s.mu.Unlock()
		return
	}
	r.ended = true
	for i, x := range s.running {
		if x == r {
			s.running = append(s.running[:i], s.running[i+1:]...)
			break
		}
	}
	r.answered.Store(answered) // before Done closes
	s.mu.Unlock()
	close(r.done)
}

// Len is the number of questions in the list. Test seam; never call it on a request path.
func (s *Similar) Len() int {
	s.mu.Lock()
	defer s.mu.Unlock()
	return len(s.running)
}

// Waiters is the number of callers waiting for an entry that is still in the list. Test seam.
func (s *Similar) Waiters() int {
	s.mu.Lock()
	defer s.mu.Unlock()
	n := 0
	for _, r := range s.running {
		n += r.waiting
	}
	return n
}

// cosine is the cosine similarity of a and b. Vectors of different length, an empty vector or a zero vector
// give NaN, which never reaches tau.
func cosine(a, b []float32) float64 {
	if len(a) != len(b) || len(a) == 0 {
		return math.NaN()
	}
	var dot, na, nb float64
	for i := range a {
		x, y := float64(a[i]), float64(b[i])
		dot += x * y
		na += x * x
		nb += y * y
	}
	if na == 0 || nb == 0 {
		return math.NaN()
	}
	return dot / math.Sqrt(na*nb)
}
