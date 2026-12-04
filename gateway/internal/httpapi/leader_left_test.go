package httpapi

// Item 7.0a, done condition 11: a client that leaves does not fail the others (finding F-D;
// docs/work/2026-12-03-semantic-coalescing/design.md).
//
// Three requests have the same words, in three raw texts. The first one's client leaves. The two others
// have live clients, so one of them must generate and the other must share that answer: no 502, no empty
// 200. The tests are written and run on today's code first, where the followers share the leader's
// cancellation.

import (
	"context"
	"net/http"
	"testing"

	"github.com/hung/thesis/gateway/internal/cache"
)

const (
	leaverRaw0 = "Is the Aurora kettle cordless?"
	leaverRaw1 = "is the aurora kettle cordless"
	leaverRaw2 = "IS THE AURORA KETTLE CORDLESS??"
)

func leaverKey(t *testing.T) string {
	t.Helper()
	key := cache.Key(cache.Normalize(leaverRaw0), kettle.id)
	for _, raw := range []string{leaverRaw1, leaverRaw2} {
		if other := cache.Key(cache.Normalize(raw), kettle.id); other != key {
			t.Fatalf("fixture: %q must share a Tier-1 key with %q", raw, leaverRaw0)
		}
	}
	return key
}

// kettleAnswers counts the Answer calls made for the kettle product.
func kettleAnswers(hs *harness) int {
	n := 0
	for _, c := range hs.rag.answerCalls() {
		if c.productID == kettle.id {
			n++
		}
	}
	return n
}

// checkLiveFollower is the common check: a 200 with the answer, a MISS record, and something written.
func checkLiveFollower(t *testing.T, c *call) {
	t.Helper()
	if c.w.wroteNothing() {
		t.Errorf("Ask(%q): nothing was written to a live client (an empty 200 on the wire)", c.req.question)
		return
	}
	if c.w.Code != http.StatusOK {
		t.Errorf("Ask(%q): status %d, want 200: %s", c.req.question, c.w.Code, c.w.Body)
		return
	}
	if got := c.response(t).text("answer"); got != kettle.answer {
		t.Errorf("Ask(%q): answer %q, want %q", c.req.question, got, kettle.answer)
	}
	c.record(t).str("cache", "MISS")
}

// The leader's client leaves during its Answer. One of the two others generates anew and the other
// shares that run.
func TestALeaderThatLeavesDuringItsAnswerFailsNobody(t *testing.T) {
	hs := newHarness(t, 1, 4)
	key := leaverKey(t)
	hs.embedFresh(leaverRaw0, leaverRaw1, leaverRaw2)
	g := hs.holdAnswers()
	leaderCtx, leave := context.WithCancel(context.Background())
	defer leave()

	leader := hs.start(askReq{question: leaverRaw0, productID: kettle.id, ctx: leaderCtx})
	waitFor(t, "the leader's Answer to start", func() bool { return len(hs.rag.answerCalls()) == 1 })
	f1 := hs.start(askReq{question: leaverRaw1, productID: kettle.id})
	f2 := hs.start(askReq{question: leaverRaw2, productID: kettle.id})
	waitFor(t, "two followers to wait on the leader", func() bool { return hs.h.Generations.Waiters(key) == 2 })

	leave()
	leader.wait(t)
	g.open()
	f1.wait(t)
	f2.wait(t)
	hs.records(t)

	leader.record(t).str("cache", "ABANDONED")
	checkLiveFollower(t, f1)
	checkLiveFollower(t, f2)
	if n := kettleAnswers(hs); n != 2 {
		t.Errorf("Answer was called %d time(s) for the kettle, want 2 (the leader's, and exactly one new run)", n)
	}
}

// The leader's client leaves while it waits for a permit. The permit is held by another product's
// request, so the leader never reaches Answer.
func TestALeaderThatLeavesInTheQueueFailsNobody(t *testing.T) {
	hs := newHarness(t, 1, 4)
	key := leaverKey(t)
	const holder = "Do the EarBuds Pop have touch controls?"
	hs.embedFresh(leaverRaw0, leaverRaw1, leaverRaw2, holder)
	g := hs.holdAnswers()
	leaderCtx, leave := context.WithCancel(context.Background())
	defer leave()

	h := hs.start(askReq{question: holder, productID: headphones.id})
	waitFor(t, "the holder to hold the permit", func() bool { return hs.h.Admission.InFlight() == 1 })
	leader := hs.start(askReq{question: leaverRaw0, productID: kettle.id, ctx: leaderCtx})
	waitFor(t, "the leader to queue", func() bool { return hs.h.Admission.Queued() == 1 })
	f1 := hs.start(askReq{question: leaverRaw1, productID: kettle.id})
	f2 := hs.start(askReq{question: leaverRaw2, productID: kettle.id})
	waitFor(t, "two followers to wait on the leader", func() bool { return hs.h.Generations.Waiters(key) == 2 })

	leave()
	leader.wait(t)
	g.open()
	h.wait(t)
	f1.wait(t)
	f2.wait(t)
	hs.records(t)

	leader.record(t).str("cache", "ABANDONED")
	checkLiveFollower(t, f1)
	checkLiveFollower(t, f2)
	if n := kettleAnswers(hs); n != 1 {
		t.Errorf("Answer was called %d time(s) for the kettle, want exactly 1 (the leader never reached Answer)", n)
	}
}

// Item 7.0a, done condition 3 (SIC off): a request that shares a run stays in DoAt until the run ends and
// holds no permit and no queue place. When its client has left, the loop must not start a new run for it.
// Two requests share the leader's words. Their clients leave, then the leader's client leaves. Still one
// Answer call, three ABANDONED records, and no permit in use.
func TestNoClientMeansNoNewRun(t *testing.T) {
	hs := newHarness(t, 1, 4)
	key := leaverKey(t)
	hs.embedFresh(leaverRaw0, leaverRaw1, leaverRaw2)
	g := hs.holdAnswers()
	leaderCtx, leaveLeader := context.WithCancel(context.Background())
	defer leaveLeader()
	ctx1, leave1 := context.WithCancel(context.Background())
	defer leave1()
	ctx2, leave2 := context.WithCancel(context.Background())
	defer leave2()

	leader := hs.start(askReq{question: leaverRaw0, productID: kettle.id, ctx: leaderCtx})
	waitFor(t, "the leader's Answer to start", func() bool { return len(hs.rag.answerCalls()) == 1 })
	s1 := hs.start(askReq{question: leaverRaw1, productID: kettle.id, ctx: ctx1})
	s2 := hs.start(askReq{question: leaverRaw2, productID: kettle.id, ctx: ctx2})
	waitFor(t, "two sharers to wait on the leader", func() bool { return hs.h.Generations.Waiters(key) == 2 })

	leave1()
	leave2()
	leaveLeader()
	leader.wait(t)
	s1.wait(t)
	s2.wait(t)
	g.open()
	hs.records(t)

	for _, c := range []*call{leader, s1, s2} {
		c.record(t).str("cache", "ABANDONED")
	}
	if n := len(hs.rag.answerCalls()); n != 1 {
		t.Errorf("Answer was called %d time(s), want 1: a client that left must not start a new run", n)
	}
	if n := hs.h.Admission.InFlight(); n != 0 {
		t.Errorf("%d permit(s) in use at the end, want 0", n)
	}
}
