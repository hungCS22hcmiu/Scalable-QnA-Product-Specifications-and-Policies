package coalesce

import (
	"math"
	"sync"
	"sync/atomic"
	"testing"
)

// Item 7.0a: the list of running questions. It only says whom to wait for.

const dim = 8

// vecAt is a unit vector with cosine c to e_0: c*e_0 + sqrt(1-c^2)*e_other.
func vecAt(c float64, other int) []float32 {
	v := make([]float32, dim)
	v[0] = float32(c)
	v[other] = float32(math.Sqrt(1 - c*c))
	return v
}

func q(key string, epoch uint64, vec []float32) Question {
	return Question{Key: key, Partition: "SPEC|kettle", Epoch: epoch, Vec: vec}
}

func TestSimilarTheMostSimilarEntryWins(t *testing.T) {
	var s Similar
	a := s.Lead(q("a", 7, vecAt(0.90, 1)))
	b := s.Lead(q("b", 7, vecAt(0.95, 2)))

	wait, mine := s.JoinOrLead(q("c", 7, vecAt(1, 3)), 0.85) // cosine 0.95 with b's vector, 0.90 with a's
	if mine != nil || wait != b {
		t.Fatalf("wait=%v mine=%v, want to wait for the more similar entry b (a=%p b=%p)", wait, mine, a, b)
	}
	if s.Waiters() != 1 || s.Len() != 2 {
		t.Fatalf("Waiters=%d Len=%d, want 1 and 2", s.Waiters(), s.Len())
	}
}

func TestSimilarNoJoinBelowTauAnotherPartitionAnotherEpoch(t *testing.T) {
	cases := []struct {
		name string
		q    Question
	}{
		{"below tau", q("x", 7, vecAt(0.80, 1))},
		{"another partition", Question{Key: "x", Partition: "SPEC|headphones", Epoch: 7, Vec: vecAt(0.99, 1)}},
		{"another epoch", q("x", 8, vecAt(0.99, 1))},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			var s Similar
			s.Lead(q("running", 7, vecAt(1, 5)))
			// vecAt(c,..) against e_0-aligned vector: running is vecAt(1,5) = e_0.
			wait, mine := s.JoinOrLead(tc.q, 0.85)
			if wait != nil || mine == nil {
				t.Fatalf("wait=%v mine=%v, want it to lead", wait, mine)
			}
			if s.Waiters() != 0 || s.Len() != 2 {
				t.Fatalf("Waiters=%d Len=%d, want 0 and 2", s.Waiters(), s.Len())
			}
		})
	}
}

func TestSimilarNaNNeverJoins(t *testing.T) {
	for _, bad := range [][]float32{
		{float32(math.NaN()), 0, 0, 0, 0, 0, 0, 0},
		make([]float32, dim), // a zero vector
		{1, 0},               // another length
		nil,
	} {
		var s Similar
		s.Lead(q("running", 7, vecAt(1, 5)))
		wait, mine := s.JoinOrLead(q("x", 7, bad), 0.85)
		if wait != nil || mine == nil {
			t.Errorf("vector %v: wait=%v mine=%v, want it to lead", bad, wait, mine)
		}
	}
}

func TestSimilarTheSameKeyLeads(t *testing.T) {
	var s Similar
	first := s.Lead(q("same words", 7, vecAt(1, 5)))
	wait, mine := s.JoinOrLead(q("same words", 7, vecAt(1, 5)), 0.85)
	if wait != nil || mine == nil || mine == first {
		t.Fatalf("wait=%v mine=%v: the same words must lead, with a place of their own", wait, mine)
	}
	if s.Len() != 2 {
		t.Fatalf("Len=%d, want 2", s.Len())
	}
}

func TestSimilarTwentyReleasedTogetherMakeOneLeader(t *testing.T) {
	var s Similar
	const n = 20
	var leaders atomic.Int64
	var waiters atomic.Int64
	start := make(chan struct{})
	var wg sync.WaitGroup
	for i := 0; i < n; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			<-start
			// Cosine of any two of these is about 0.94, above tau 0.85.
			wait, mine := s.JoinOrLead(q(string(rune('a'+i)), 7, vecAt(0.97, 1+i%6)), 0.85)
			switch {
			case mine != nil && wait == nil:
				leaders.Add(1)
			case wait != nil && mine == nil:
				waiters.Add(1)
			default:
				t.Errorf("wait=%v mine=%v: exactly one must be non-nil", wait, mine)
			}
		}()
	}
	close(start)
	wg.Wait()
	// The vectors share the e_0 part (0.97) and differ elsewhere; with other=1+i%6 two requests can have the
	// same "other" and be even closer. All pairs are above 0.85.
	if leaders.Load() != 1 || waiters.Load() != n-1 {
		t.Fatalf("leaders=%d waiters=%d, want 1 and %d", leaders.Load(), waiters.Load(), n-1)
	}
	if s.Waiters() != n-1 || s.Len() != 1 {
		t.Fatalf("Waiters=%d Len=%d, want %d and 1", s.Waiters(), s.Len(), n-1)
	}
}

func TestSimilarEndIsSafeAndOnlyTheFirstCounts(t *testing.T) {
	var s Similar
	s.End(nil, true) // safe with nil

	r := s.Lead(q("a", 7, vecAt(1, 1)))
	s.End(r, true)
	s.End(r, false) // the second call does nothing
	select {
	case <-r.Done():
	default:
		t.Fatal("Done is not closed after End")
	}
	if !r.Answered() {
		t.Fatal("only the first End counts: Answered must stay true")
	}
	if s.Len() != 0 {
		t.Fatalf("Len=%d after End, want 0", s.Len())
	}

	r2 := s.Lead(q("b", 7, vecAt(1, 1)))
	s.End(r2, false)
	s.End(r2, true)
	if r2.Answered() {
		t.Fatal("only the first End counts: Answered must stay false")
	}
}

func TestSimilarAnsweredIsSetBeforeDone(t *testing.T) {
	var s Similar
	r := s.Lead(q("a", 7, vecAt(1, 1)))
	got := make(chan bool, 1)
	go func() {
		<-r.Done()
		got <- r.Answered()
	}()
	s.End(r, true)
	if !<-got {
		t.Fatal("a waiter woke and read Answered false: it must be set before Done closes")
	}
}

func TestSimilarAnEndedEntryIsNotJoined(t *testing.T) {
	var s Similar
	r := s.Lead(q("a", 7, vecAt(1, 1)))
	s.End(r, true)
	wait, mine := s.JoinOrLead(q("b", 7, vecAt(1, 2)), 0.85)
	if wait != nil || mine == nil {
		t.Fatalf("wait=%v mine=%v: an ended entry must not be waited for", wait, mine)
	}
}
