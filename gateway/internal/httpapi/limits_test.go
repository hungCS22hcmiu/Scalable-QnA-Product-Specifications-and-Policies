package httpapi

// Item 7.0a, done condition 10: the four time limits. One test per row of the table, with a limit of 100 ms
// and a fake that never answers. A limit that ran out is marked in the record (`timeouts`), because a
// timed-out embedding looks like a normal miss and lowers the hit rate with no error.

import (
	"context"
	"net/http"
	"testing"
	"time"

	"google.golang.org/grpc/codes"
	"google.golang.org/grpc/status"
)

const testLimit = 100 * time.Millisecond

// Embedding (gateway to Ollama): the request goes on without a vector, as when an embedding fails.
func TestLimitEmbedding(t *testing.T) {
	hs := newHarness(t, 1, 0)
	hs.h.Limits = Limits{Embed: testLimit}
	hangingEmbedder(t, hs)

	c := hs.ask(t, askReq{question: "Is the Aurora kettle cordless?", productID: kettle.id})
	hs.records(t)

	if c.w.Code != http.StatusOK {
		t.Fatalf("status %d, want 200: %s", c.w.Code, c.w.Body)
	}
	rec := c.record(t)
	rec.str("cache", "MISS")
	rec.strs("timeouts", []string{"embed"})
	rec.null("refusal_cause")
	if n := hs.h.Eval.TimeLimitRecords(); n != 1 {
		t.Errorf("TimeLimitRecords = %d, want 1", n)
	}
}

// Retrieval (gateway to the RAG service): the request goes on as a miss, as when a retrieval fails.
func TestLimitRetrieval(t *testing.T) {
	hs := newHarness(t, 1, 0)
	hs.h.Limits = Limits{Retrieve: testLimit}
	svc := hs.useSICRAG(t)
	const q = "Is the Aurora kettle cordless?"
	hs.embedFresh(q)
	svc.setRetrieveHook(func(ctx context.Context) error {
		<-ctx.Done() // never answers
		return ctx.Err()
	})

	c := hs.ask(t, askReq{question: q, productID: kettle.id})
	hs.records(t)

	if c.w.Code != http.StatusOK {
		t.Fatalf("status %d, want 200: %s", c.w.Code, c.w.Body)
	}
	rec := c.record(t)
	rec.str("cache", "MISS")
	rec.strs("timeouts", []string{"retrieve"})
	rec.null("dataset_epoch_at_retrieval")
	if n := hs.h.Eval.TimeLimitRecords(); n != 1 {
		t.Errorf("TimeLimitRecords = %d, want 1", n)
	}
}

// LLM answer: the call is closed, the permit is given back, and the client gets the 502 of a failed
// generation, never a client that left. A request with the same words that shared the run gets the same 502
// and the same mark.
func TestLimitAnswer(t *testing.T) {
	hs := newHarness(t, 1, 0)
	hs.h.Limits = Limits{Answer: testLimit}
	key := leaverKey(t)
	hs.embedFresh(leaverRaw0, leaverRaw1)
	hs.rag.onAnswer(func(ctx context.Context) error {
		<-ctx.Done() // never answers
		return ctx.Err()
	})

	leader := hs.start(askReq{question: leaverRaw0, productID: kettle.id})
	waitFor(t, "the leader's Answer to start", func() bool { return len(hs.rag.answerCalls()) == 1 })
	sharer := hs.start(askReq{question: leaverRaw1, productID: kettle.id})
	waitFor(t, "the sharer to wait on the leader", func() bool { return hs.h.Generations.Waiters(key) == 1 })
	leader.wait(t)
	sharer.wait(t)
	hs.records(t)

	for _, c := range []*call{leader, sharer} {
		if c.w.Code != http.StatusBadGateway {
			t.Errorf("Ask(%q): status %d, want 502: %s", c.req.question, c.w.Code, c.w.Body)
		}
		rec := c.record(t)
		rec.str("cache", "GENERATION_FAILED") // and not ABANDONED: the client was still there
		rec.strs("timeouts", []string{"answer"})
	}
	if n := hs.h.Admission.InFlight(); n != 0 {
		t.Errorf("%d permit(s) in use after the limit, want 0", n)
	}
	if n := hs.h.Eval.TimeLimitRecords(); n != 2 {
		t.Errorf("TimeLimitRecords = %d, want 2", n)
	}
	if n := len(hs.rag.answerCalls()); n != 1 {
		t.Errorf("Answer was called %d time(s), want 1: the sharer must not start its own run", n)
	}
}

// SIC follower: the wait runs out and the request goes on as a normal miss. It is only marked in
// sic_outcome, never in `timeouts`, so the run stays admissible.
func TestLimitSICWait(t *testing.T) {
	hs := sicHarness(t, 1, 0)
	hs.h.Limits = Limits{SICWait: testLimit}
	hs.embedNear(1, fiveWordings[1])
	holder := hs.h.Similar.Lead(testQuestion("held by the test")) // a running question that never ends

	c := hs.ask(t, askReq{question: fiveWordings[1], productID: kettle.id})
	hs.h.Similar.End(holder, false)
	sicRecords(t, hs)

	if c.w.Code != http.StatusOK {
		t.Fatalf("status %d, want 200: %s", c.w.Code, c.w.Body)
	}
	rec := c.record(t)
	rec.str("cache", "MISS")
	rec.str("sic_outcome", "timeout")
	rec.absent("timeouts")
	if n := hs.h.Eval.TimeLimitRecords(); n != 0 {
		t.Errorf("TimeLimitRecords = %d, want 0: a SIC wait that runs out is only marked in sic_outcome", n)
	}
}

// The real values (ADR-040).
func TestLimitDefaults(t *testing.T) {
	want := Limits{Embed: 5 * time.Second, Retrieve: 15 * time.Second, Answer: 30 * time.Second, SICWait: 20 * time.Second}
	if DefaultLimits != want {
		t.Errorf("DefaultLimits = %+v, want %+v", DefaultLimits, want)
	}
	if got := (&Handler{}).Limits; got != (Limits{}) {
		t.Errorf("a Handler built as a literal has limits %+v, want none (today's path)", got)
	}
}

// An ordinary failure is not a time limit. The limits are on and long, and each call fails at once with the
// client still there: the record must carry no `timeouts`, or one failure would void a run (run rule 13)
// for a reason that is not true.
func TestLimitIsNotBlamedForAnOrdinaryFailure(t *testing.T) {
	const q = "Is the Aurora kettle cordless?"
	long := Limits{Embed: time.Minute, Retrieve: time.Minute, Answer: time.Minute}
	for _, tc := range []struct {
		name  string
		fail  func(hs *harness)
		cache string
	}{
		{"embed", func(hs *harness) { hs.embedder.failEverything() }, "MISS"},
		{"retrieve", func(hs *harness) { hs.rag.failRetrieve(status.Error(codes.Internal, "the index is gone")) }, "MISS"},
		{"answer", func(hs *harness) {
			hs.rag.onAnswer(func(context.Context) error { return status.Error(codes.Internal, "the model runner crashed") })
		}, "GENERATION_FAILED"},
	} {
		t.Run(tc.name, func(t *testing.T) {
			hs := newHarness(t, 1, 0)
			hs.h.Limits = long
			hs.embedFresh(q)
			tc.fail(hs)

			c := hs.ask(t, askReq{question: q, productID: kettle.id})
			hs.records(t)

			rec := c.record(t)
			rec.str("cache", tc.cache)
			rec.absent("timeouts")
			if n := hs.h.Eval.TimeLimitRecords(); n != 0 {
				t.Errorf("TimeLimitRecords = %d, want 0", n)
			}
		})
	}
}
