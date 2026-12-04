package httpapi

// Item 7.0a, semantic in-flight coalescing (docs/work/2026-12-03-semantic-coalescing/design.md).
//
// Every SIC test here uses sicHarness (SIC on, a fake epoch source at testEpoch) and ends with sicRecords,
// which reads the evaluation log and checks, on every record, that the SIC arm is named, that the list of
// running questions is empty and that invariants I3 and I4 of interfaces.md H hold.

import (
	"context"
	"fmt"
	"io"
	"net/http"
	"net/http/httptest"
	"strings"
	"sync/atomic"
	"testing"
	"time"

	"google.golang.org/grpc/codes"
	"google.golang.org/grpc/status"

	"github.com/hung/thesis/gateway/internal/coalesce"
	"github.com/hung/thesis/gateway/internal/ragpb"
	"github.com/hung/thesis/gateway/internal/reuse"
)

// sicHarness is newHarness with SIC on and an epoch source at testEpoch (the epoch both fakes report).
func sicHarness(t *testing.T, permits, queue int) *harness {
	t.Helper()
	hs := newHarness(t, permits, queue)
	hs.h.SIC = true
	hs.h.Epoch = &fakeEpoch{v: testEpoch}
	return hs
}

// sicRecords ends every SIC test: it reads the log, then checks the list is empty and every record names
// the arm and holds I3 and I4.
func sicRecords(t *testing.T, hs *harness) {
	t.Helper()
	hs.records(t)
	if n := hs.h.Similar.Len(); n != 0 {
		t.Errorf("%d running question(s) left in the list at the end of the test, want 0", n)
	}
	hs.mu.Lock()
	calls := append([]*call(nil), hs.calls...)
	hs.mu.Unlock()
	for _, c := range calls {
		rec := c.record(t)
		rec.str("sic", "on")
		checkCauseInvariants(t, rec) // I3 to I6; I3 and I4 are the ones this task relies on
	}
}

// fiveWordings are five different ways to ask one thing: five different Tier-1 keys.
var fiveWordings = []string{
	"Is the Aurora kettle cordless?",
	"Does the Aurora kettle work without a cable?",
	"Can I use the Aurora kettle off its base?",
	"Is the Aurora kettle wireless?",
	"Does the Aurora kettle run on battery?",
}

func waitForWaiters(t *testing.T, hs *harness, n int) {
	t.Helper()
	waitFor(t, "similar requests to wait", func() bool { return hs.h.Similar.Waiters() == n })
}

// Condition 1, first part. One permit, queue 0, five wordings of one question. The first Answer is held
// until the other four wait. Then Answer is called once, the first record is a MISS and the other four are
// TIER2_HIT on its entry, and none is shed.
func TestFiveWordingsMakeOneGeneration(t *testing.T) {
	hs := sicHarness(t, 1, 0)
	hs.embedNear(1, fiveWordings...)
	g := hs.holdAnswers()

	leader := hs.start(askReq{question: fiveWordings[0], productID: kettle.id})
	waitFor(t, "the leader's Answer to start", func() bool { return len(hs.rag.answerCalls()) == 1 })
	var followers []*call
	for _, q := range fiveWordings[1:] {
		followers = append(followers, hs.start(askReq{question: q, productID: kettle.id}))
	}
	waitForWaiters(t, hs, 4)
	// While they wait: one permit in use, none queued.
	if n := hs.h.Admission.InFlight(); n != 1 {
		t.Errorf("%d permit(s) in use while four requests wait, want 1", n)
	}
	if n := hs.h.Admission.Queued(); n != 0 {
		t.Errorf("%d request(s) queued while four requests wait, want 0", n)
	}
	g.open()
	leader.wait(t)
	for _, f := range followers {
		f.wait(t)
	}
	sicRecords(t, hs)

	if n := len(hs.rag.answerCalls()); n != 1 {
		t.Errorf("Answer was called %d time(s), want 1", n)
	}
	lrec := leader.record(t)
	lrec.str("cache", "MISS")
	lrec.absent("sic_outcome")
	lrec.absent("sic_wait_ms")
	entry := lrec.text("entry_id")
	for _, f := range followers {
		if f.w.Code != http.StatusOK {
			t.Errorf("Ask(%q): status %d, want 200: %s", f.req.question, f.w.Code, f.w.Body)
		}
		rec := f.record(t)
		rec.str("cache", "TIER2_HIT")
		rec.str("entry_id", entry)
		rec.str("sic_outcome", "reused")
		rec.notNull("sic_wait_ms")
		rec.boolean("shed", false)
		rec.notTrue("coalesced")
		if got := f.response(t).text("answer"); got != kettle.answer {
			t.Errorf("Ask(%q): answer %q, want %q", f.req.question, got, kettle.answer)
		}
	}
}

// Condition 1, second part. Four permits and one question running. A similar question waits although three
// permits are free, while another product's question and a same-product question below tau run at the same
// time: three permits in use.
func TestOnlyDifferentQuestionsRunSideBySide(t *testing.T) {
	hs := sicHarness(t, 4, 0)
	const (
		qa = "Is the Aurora kettle cordless?"
		qb = "Is the Aurora kettle wireless?"
		qc = "Do the EarBuds Pop have touch controls?"
		qd = "Can the Aurora kettle boil milk?"
	)
	hs.embedNear(1, qa, qb)
	hs.embedFresh(qc)
	hs.embedder.learn(qd, toward(1, 90, belowTauCos)) // cosine 0.97 * 0.75 = 0.73 with qa: below tau
	g := hs.holdAnswers()

	a := hs.start(askReq{question: qa, productID: kettle.id})
	waitFor(t, "A's Answer to start", func() bool { return len(hs.rag.answerCalls()) == 1 })
	b := hs.start(askReq{question: qb, productID: kettle.id})
	waitForWaiters(t, hs, 1)
	c := hs.start(askReq{question: qc, productID: headphones.id})
	d := hs.start(askReq{question: qd, productID: kettle.id})
	waitFor(t, "three Answers to run at once", func() bool {
		return hs.h.Admission.InFlight() == 3 && len(hs.rag.answerCalls()) == 3
	})
	if n := hs.h.Similar.Waiters(); n != 1 {
		t.Errorf("%d request(s) wait, want only the similar one", n)
	}
	g.open()
	for _, x := range []*call{a, b, c, d} {
		x.wait(t)
	}
	sicRecords(t, hs)

	if n := len(hs.rag.answerCalls()); n != 3 {
		t.Errorf("Answer was called %d time(s), want 3 (A, C and D)", n)
	}
	b.record(t).str("cache", "TIER2_HIT")
	for _, x := range []*call{a, c, d} {
		x.record(t).str("cache", "MISS")
		x.record(t).absent("sic_outcome")
	}
}

// Condition 7. With SIC off, two similar questions at once make two generations and one Tier-2 search each.
func TestSICOffIsTodaysPath(t *testing.T) {
	hs := newHarness(t, 2, 0) // the handler's own default: SIC false
	hs.embedNear(1, fiveWordings[0], fiveWordings[1])
	g := hs.holdAnswers()

	a := hs.start(askReq{question: fiveWordings[0], productID: kettle.id})
	b := hs.start(askReq{question: fiveWordings[1], productID: kettle.id})
	waitFor(t, "both Answers to run", func() bool { return len(hs.rag.answerCalls()) == 2 })
	g.open()
	a.wait(t)
	b.wait(t)
	hs.records(t)

	if n := hs.store.callCount("NearestTier2InNamespace"); n != 2 {
		t.Errorf("%d Tier-2 searches, want 2 (one each)", n)
	}
	for _, x := range []*call{a, b} {
		rec := x.record(t)
		rec.str("cache", "MISS")
		rec.str("sic", "off")
		rec.absent("sic_outcome")
		rec.absent("sic_wait_ms")
	}
}

// Condition 6(a). With a slow store, no follower wakes before PutTier2 has returned: the list is left only
// after the write-back, so the follower always finds the saved answer.
func TestNoFollowerWakesBeforeTheSave(t *testing.T) {
	hs := sicHarness(t, 1, 0)
	slow := newSlowStore(t, hs.store)
	hs.h.Cache = slow
	hs.embedNear(1, fiveWordings[0], fiveWordings[1])
	g := hs.holdAnswers()

	leader := hs.start(askReq{question: fiveWordings[0], productID: kettle.id})
	waitFor(t, "the leader's Answer to start", func() bool { return len(hs.rag.answerCalls()) == 1 })
	follower := hs.start(askReq{question: fiveWordings[1], productID: kettle.id})
	waitForWaiters(t, hs, 1)
	g.open()
	waitFor(t, "PutTier2 to be held", func() bool { return slow.held.Load() == 1 })

	// While PutTier2 is held the follower must not wake: the leader is still in the list. The pause gives a
	// follower that woke too early the time to show it.
	select {
	case <-follower.done:
		t.Fatal("the follower returned before PutTier2 had returned")
	case <-time.After(100 * time.Millisecond):
	}
	if n := hs.h.Similar.Len(); n != 1 {
		t.Errorf("%d entries in the list while PutTier2 is held, want 1", n)
	}
	slow.release()
	leader.wait(t)
	follower.wait(t)
	sicRecords(t, hs)

	follower.record(t).str("cache", "TIER2_HIT")
	if n := len(hs.rag.answerCalls()); n != 1 {
		t.Errorf("Answer was called %d time(s), want 1", n)
	}
}

// --- condition 2: never a wrong or old answer --------------------------------------------------

// testQuestion is a running question held in the list by a test itself: the kettle's SPEC partition, the
// epoch both fakes report and a vector similar to every embedNear(1, ...) question.
func testQuestion(key string) coalesce.Question {
	return coalesce.Question{
		Key:       key,
		Partition: string(reuse.LaneSpec) + "|" + kettle.id,
		Epoch:     testEpoch,
		Vec:       float32s(basis(1)),
	}
}

// failFirstAnswer makes the first Answer wait for the returned gate and then fail; every later Answer
// succeeds at once. The gate is opened by cleanup.
func (hs *harness) failFirstAnswer() *gate {
	g := &gate{ch: make(chan struct{})}
	hs.mu.Lock()
	hs.gates = append(hs.gates, g)
	hs.mu.Unlock()
	var n atomic.Int32
	hs.rag.onAnswer(func(ctx context.Context) error {
		if n.Add(1) > 1 {
			return nil
		}
		select {
		case <-g.ch:
		case <-ctx.Done():
			return ctx.Err()
		}
		return status.Error(codes.Unavailable, "the model server failed")
	})
	return g
}

// answeredAlone checks a follower that ended up generating for itself after its wait: 200, a MISS with the
// kettle's answer, and a wait on record.
func answeredAlone(t *testing.T, c *call, wantAnswer string) {
	t.Helper()
	if c.w.Code != http.StatusOK {
		t.Errorf("Ask(%q): status %d, want 200: %s", c.req.question, c.w.Code, c.w.Body)
		return
	}
	if got := c.response(t).text("answer"); got != wantAnswer {
		t.Errorf("Ask(%q): answer %q, want %q", c.req.question, got, wantAnswer)
	}
	rec := c.record(t)
	rec.str("cache", "MISS")
	rec.str("sic_outcome", "alone")
	rec.notNull("sic_wait_ms")
}

// An edit lands during the wait. The follower reuses nothing, retrieves again with the same vector (no
// second embedding), looks at the list again, and gets the new text.
func TestSICNeverReusesAnOldAnswerAfterAnEdit(t *testing.T) {
	hs := sicHarness(t, 1, 0)
	svc := hs.useSICRAG(t)
	src := hs.h.Epoch.(*fakeEpoch)
	hs.embedNear(1, fiveWordings[0], fiveWordings[1])
	g := hs.holdAnswers()

	leader := hs.start(askReq{question: fiveWordings[0], productID: kettle.id})
	waitFor(t, "the leader's Answer to start", func() bool { return len(hs.rag.answerCalls()) == 1 })
	follower := hs.start(askReq{question: fiveWordings[1], productID: kettle.id})
	waitForWaiters(t, hs, 1)

	// The edit: the epoch moves, and from here on Retrieve and Answer report it, with the new text.
	const newEpoch = testEpoch + 1
	setEpoch(src, newEpoch)
	svc.setRetrieveEdit(func(_ *ragpb.RetrieveRequest, resp *ragpb.RetrieveResponse) { resp.DatasetEpoch = newEpoch })
	hs.rag.answerAtEpoch(newEpoch)
	svc.setAnswerText(kettle.otherAnswer)

	g.open()
	leader.wait(t)
	follower.wait(t)
	sicRecords(t, hs)

	// The leader read the old text and its write-back was discarded by the epoch guard.
	lrec := leader.record(t)
	lrec.str("cache", "MISS")
	lrec.boolean("writeback_discarded", true)
	if got := leader.response(t).text("answer"); got != kettle.answer {
		t.Errorf("leader answered %q, want the text it read %q", got, kettle.answer)
	}

	answeredAlone(t, follower, kettle.otherAnswer)
	follower.record(t).number("dataset_epoch_at_retrieval", float64(newEpoch))
	if calls, _ := hs.embedder.counts(); calls != 2 {
		t.Errorf("%d embedding calls, want 2 (one per request: the follower embeds once)", calls)
	}
	var mine []retrieveCall
	for _, rc := range hs.rag.retrieveCalls() {
		if rc.query == fiveWordings[1] {
			mine = append(mine, rc)
		}
	}
	if len(mine) != 2 {
		t.Fatalf("the follower retrieved %d time(s), want 2", len(mine))
	}
	if cosine(mine[0].vector, mine[1].vector) < 0.999999 {
		t.Errorf("the second retrieval used another vector: it must reuse the first")
	}
	if n := len(hs.rag.answerCalls()); n != 2 {
		t.Errorf("Answer was called %d time(s), want 2", n)
	}
}

// The leader fails: the follower looks at the list again, nothing similar is running, and it generates.
func TestSICNeverStrandsAFollowerWhenTheLeaderFails(t *testing.T) {
	hs := sicHarness(t, 1, 0)
	hs.embedNear(1, fiveWordings[0], fiveWordings[1])
	g := hs.failFirstAnswer()

	leader := hs.start(askReq{question: fiveWordings[0], productID: kettle.id})
	waitFor(t, "the leader's Answer to start", func() bool { return len(hs.rag.answerCalls()) == 1 })
	follower := hs.start(askReq{question: fiveWordings[1], productID: kettle.id})
	waitForWaiters(t, hs, 1)
	g.open()
	leader.wait(t)
	follower.wait(t)
	sicRecords(t, hs)

	if leader.w.Code != http.StatusBadGateway {
		t.Errorf("leader: status %d, want 502", leader.w.Code)
	}
	leader.record(t).str("cache", "GENERATION_FAILED")
	answeredAlone(t, follower, kettle.answer)
	if n := len(hs.rag.answerCalls()); n != 2 {
		t.Errorf("Answer was called %d time(s), want 2", n)
	}
}

// The leader is shed. A real shed is instant, so the test holds a place in the list itself and ends it as
// not answered, which is what a shed leader does.
func TestSICNeverStrandsAFollowerWhenTheLeaderIsShed(t *testing.T) {
	hs := sicHarness(t, 1, 0)
	hs.embedNear(1, fiveWordings[1])
	leader := hs.h.Similar.Lead(testQuestion("held by the test"))

	follower := hs.start(askReq{question: fiveWordings[1], productID: kettle.id})
	waitForWaiters(t, hs, 1)
	hs.h.Similar.End(leader, false)
	follower.wait(t)
	sicRecords(t, hs)

	answeredAlone(t, follower, kettle.answer)
	if n := len(hs.rag.answerCalls()); n != 1 {
		t.Errorf("Answer was called %d time(s), want 1", n)
	}
}

// The leader's client leaves during its Answer: the follower looks at the list again and generates.
func TestSICNeverStrandsAFollowerWhenTheLeadersClientLeaves(t *testing.T) {
	hs := sicHarness(t, 1, 0)
	hs.embedNear(1, fiveWordings[0], fiveWordings[1])
	g := hs.holdAnswers()
	leaderCtx, leave := context.WithCancel(context.Background())
	defer leave()

	leader := hs.start(askReq{question: fiveWordings[0], productID: kettle.id, ctx: leaderCtx})
	waitFor(t, "the leader's Answer to start", func() bool { return len(hs.rag.answerCalls()) == 1 })
	follower := hs.start(askReq{question: fiveWordings[1], productID: kettle.id})
	waitForWaiters(t, hs, 1)
	leave()
	leader.wait(t)
	g.open()
	follower.wait(t)
	sicRecords(t, hs)

	leader.record(t).str("cache", "ABANDONED")
	answeredAlone(t, follower, kettle.answer)
}

// The leader panics (in its Tier-2 write-back). net/http recovers a handler's panic, so this goes through a
// real server. The list entry is removed by the deferred End, and the follower generates for itself.
func TestSICNeverStrandsAFollowerWhenTheLeaderPanics(t *testing.T) {
	hs := sicHarness(t, 1, 0)
	hs.h.Cache = &panicStore{fakeStore: hs.store}
	hs.embedNear(1, fiveWordings[0], fiveWordings[1])
	g := hs.holdAnswers()
	srv := httptest.NewServer(http.HandlerFunc(hs.h.Ask))
	defer srv.Close()

	post := func(question string) (code int, body string) {
		payload := `{"question":"` + question + `","product_id":"` + kettle.id + `"}`
		req, err := http.NewRequest(http.MethodPost, srv.URL+"/ask", strings.NewReader(payload))
		if err != nil {
			t.Error(err)
			return 0, ""
		}
		req.Header.Set("Content-Type", "application/json")
		req.Header.Set("X-Thesis-Stratum", testStratum)
		resp, err := http.DefaultClient.Do(req)
		if err != nil {
			return 0, err.Error() // the leader's connection is closed by the panic
		}
		defer resp.Body.Close()
		b, _ := io.ReadAll(resp.Body)
		return resp.StatusCode, string(b)
	}

	leaderDone := make(chan struct{})
	go func() { defer close(leaderDone); post(fiveWordings[0]) }()
	waitFor(t, "the leader's Answer to start", func() bool { return len(hs.rag.answerCalls()) == 1 })
	var code int
	var body string
	followerDone := make(chan struct{})
	go func() { defer close(followerDone); code, body = post(fiveWordings[1]) }()
	waitForWaiters(t, hs, 1)
	g.open()
	<-leaderDone
	select {
	case <-followerDone:
	case <-time.After(waitDeadline):
		t.Fatal("the follower did not return after the leader panicked")
	}
	srv.Close() // drains every handler before the log is read
	if err := hs.h.Eval.Close(); err != nil {
		t.Fatalf("closing the eval log: %v", err)
	}

	if code != http.StatusOK || !strings.Contains(body, kettle.answer) {
		t.Errorf("follower: status %d, body %q, want 200 with %q", code, body, kettle.answer)
	}
	if n := hs.h.Similar.Len(); n != 0 {
		t.Errorf("%d running question(s) left in the list after a panic, want 0", n)
	}
	// The same checks sicRecords makes, by hand: the harness does not know about these two calls.
	recs := readJSONL(t, hs.logPath)
	if len(recs) != 2 {
		t.Fatalf("%d eval records, want 2 (the panicked leader still emits one)", len(recs))
	}
	var misses int
	for _, r := range recs {
		f := fields{t: t, what: "record of " + r["query_raw"].(string), m: r}
		f.str("sic", "on")
		checkCauseInvariants(t, f)
		if r["query_raw"] == fiveWordings[1] {
			misses++
			f.str("cache", "MISS")
			f.str("sic_outcome", "alone")
		}
	}
	if misses != 1 {
		t.Errorf("found %d follower record(s), want 1", misses)
	}
}

// The leader's answer is the fallback sentence, which is never stored. The follower finds nothing to reuse
// and runs its own generation.
func TestSICNeverReusesAFallbackAnswer(t *testing.T) {
	hs := sicHarness(t, 1, 0)
	svc := hs.useSICRAG(t)
	hs.embedNear(1, fiveWordings[0], fiveWordings[1])
	g := hs.holdAnswers()
	svc.setNoAnswer(true)

	leader := hs.start(askReq{question: fiveWordings[0], productID: kettle.id})
	waitFor(t, "the leader's Answer to start", func() bool { return len(hs.rag.answerCalls()) == 1 })
	follower := hs.start(askReq{question: fiveWordings[1], productID: kettle.id})
	waitForWaiters(t, hs, 1)
	svc.setNoAnswer(false) // the leader already read it; the follower's own run answers normally
	g.open()
	leader.wait(t)
	follower.wait(t)
	sicRecords(t, hs)

	leader.record(t).boolean("no_answer", true)
	answeredAlone(t, follower, kettle.answer)
	follower.record(t).boolean("no_answer", false)
	if n := len(hs.rag.answerCalls()); n != 2 {
		t.Errorf("Answer was called %d time(s), want 2: a fallback is not shared", n)
	}
}

// The support gate refuses the leader's answer for the follower (its words are in no chunk). The follower
// runs its own generation, and its record keeps the refusal.
func TestSICNeverReusesWhatTheSupportGateRefuses(t *testing.T) {
	hs := sicHarness(t, 1, 0)
	svc := hs.useSICRAG(t)
	hs.embedNear(1, fiveWordings[0], fiveWordings[1])
	g := hs.holdAnswers()
	svc.setAnswerText("zebras juggle lanterns beneath violet pillows") // in no chunk

	leader := hs.start(askReq{question: fiveWordings[0], productID: kettle.id})
	waitFor(t, "the leader's Answer to start", func() bool { return len(hs.rag.answerCalls()) == 1 })
	follower := hs.start(askReq{question: fiveWordings[1], productID: kettle.id})
	waitForWaiters(t, hs, 1)
	svc.setAnswerText("") // the follower's own run answers from the chunk
	g.open()
	leader.wait(t)
	follower.wait(t)
	sicRecords(t, hs)

	leader.record(t).str("cache", "MISS")
	answeredAlone(t, follower, kettle.answer)
	follower.record(t).str("refusal_cause", "SUPPORT")
	if n := len(hs.rag.answerCalls()); n != 2 {
		t.Errorf("Answer was called %d time(s), want 2", n)
	}
}

// runSideBySide starts A and then B with 4 permits and asserts that B does not wait: two Answers run and
// nobody waits. Used by the three "does not wait at all" cases.
func runSideBySide(t *testing.T, hs *harness, a, b askReq) {
	t.Helper()
	g := hs.holdAnswers()
	ca := hs.start(a)
	waitFor(t, "A's Answer to start", func() bool { return len(hs.rag.answerCalls()) == 1 })
	cb := hs.start(b)
	waitFor(t, "B's Answer to start", func() bool { return len(hs.rag.answerCalls()) == 2 })
	if n := hs.h.Similar.Waiters(); n != 0 {
		t.Errorf("%d request(s) wait, want 0: the second question must not wait at all", n)
	}
	g.open()
	ca.wait(t)
	cb.wait(t)
	sicRecords(t, hs)
	for _, c := range []*call{ca, cb} {
		c.record(t).str("cache", "MISS")
		c.record(t).absent("sic_outcome")
		c.record(t).absent("sic_wait_ms")
	}
}

func TestSICNeverWaitsBelowTau(t *testing.T) {
	hs := sicHarness(t, 4, 0)
	hs.embedNear(1, fiveWordings[0])
	hs.embedder.learn(fiveWordings[1], toward(1, 90, belowTauCos)) // cosine 0.73 with the first
	runSideBySide(t, hs, askReq{question: fiveWordings[0], productID: kettle.id}, askReq{question: fiveWordings[1], productID: kettle.id})
}

func TestSICNeverWaitsForAnotherProduct(t *testing.T) {
	hs := sicHarness(t, 4, 0)
	const other = "Do the EarBuds Pop have touch controls?"
	hs.embedNear(1, fiveWordings[0], other) // as similar as two wordings, but another product
	runSideBySide(t, hs, askReq{question: fiveWordings[0], productID: kettle.id}, askReq{question: other, productID: headphones.id})
}

// Another namespace within one product: the second retrieval is mostly policy chunks (with a kettle chunk
// first, so the fake Answer can ground on it), so its lane and namespace are not the first one's.
func TestSICNeverWaitsInAnotherNamespace(t *testing.T) {
	hs := sicHarness(t, 4, 0)
	svc := hs.useSICRAG(t)
	hs.embedNear(1, fiveWordings[0], fiveWordings[1])
	svc.setRetrieveEdit(func(req *ragpb.RetrieveRequest, resp *ragpb.RetrieveResponse) {
		if req.GetQuery() != fiveWordings[1] {
			return
		}
		resp.ChunkIds = []string{kettle.chunkIDs()[0], "policy-returns-01#chunk-0", "policy-returns-01#chunk-1", "policy-returns-01#chunk-2"}
		resp.Texts = []string{kettle.texts[0], "Unopened items may be returned.", "Returns need the receipt.", "Refunds go to the original payment."}
		resp.Scores = []float32{0.9, 0.8, 0.7, 0.6}
	})
	runSideBySide(t, hs, askReq{question: fiveWordings[0], productID: kettle.id}, askReq{question: fiveWordings[1], productID: kettle.id})
}

// --- condition 3: the waiting rules ------------------------------------------------------------

// answersInTwoStages makes the first Answer wait for the first gate and then return firstErr, and every later
// Answer wait for the second gate and succeed. Both gates are opened by cleanup.
func (hs *harness) answersInTwoStages(firstErr error) (first, rest *gate) {
	first, rest = &gate{ch: make(chan struct{})}, &gate{ch: make(chan struct{})}
	hs.mu.Lock()
	hs.gates = append(hs.gates, first, rest)
	hs.mu.Unlock()
	var n atomic.Int32
	hs.rag.onAnswer(func(ctx context.Context) error {
		isFirst := n.Add(1) == 1
		g := rest
		if isFirst {
			g = first
		}
		select {
		case <-g.ch:
		case <-ctx.Done():
			return ctx.Err()
		}
		if isFirst {
			return firstErr
		}
		return nil
	})
	return first, rest
}

// startFollowers starts every wording after the first.
func startFollowers(hs *harness, wordings []string) []*call {
	var out []*call
	for _, q := range wordings[1:] {
		out = append(out, hs.start(askReq{question: q, productID: kettle.id}))
	}
	return out
}

// With 4 permits, a leader that fails while four followers wait is followed by ONE new generation, and the
// other three reuse it.
func TestAFailedLeaderIsFollowedByOneGeneration(t *testing.T) {
	hs := sicHarness(t, 4, 0)
	hs.embedNear(1, fiveWordings...)
	first, rest := hs.answersInTwoStages(status.Error(codes.Unavailable, "the model server failed"))

	leader := hs.start(askReq{question: fiveWordings[0], productID: kettle.id})
	waitFor(t, "the leader's Answer to start", func() bool { return len(hs.rag.answerCalls()) == 1 })
	followers := startFollowers(hs, fiveWordings)
	waitForWaiters(t, hs, 4)
	first.open()
	// One follower leads the new run, which is held, and the other three wait for it.
	waitFor(t, "one new generation and three waiting again", func() bool {
		return len(hs.rag.answerCalls()) == 2 && hs.h.Similar.Waiters() == 3
	})
	rest.open()
	leader.wait(t)
	for _, f := range followers {
		f.wait(t)
	}
	sicRecords(t, hs)

	if n := len(hs.rag.answerCalls()); n != 2 {
		t.Errorf("Answer was called %d time(s), want 2", n)
	}
	leader.record(t).str("cache", "GENERATION_FAILED")
	var misses, hits int
	for _, f := range followers {
		switch f.record(t).get("cache") {
		case "MISS":
			misses++
		case "TIER2_HIT":
			hits++
		}
	}
	if misses != 1 || hits != 3 {
		t.Errorf("followers: %d MISS and %d TIER2_HIT, want 1 and 3", misses, hits)
	}
}

// The same after an edit instead of a failure: one new generation, and every follower gets the new text.
func TestAnEditIsFollowedByOneGeneration(t *testing.T) {
	hs := sicHarness(t, 4, 0)
	svc := hs.useSICRAG(t)
	src := hs.h.Epoch.(*fakeEpoch)
	hs.embedNear(1, fiveWordings...)
	first, rest := hs.answersInTwoStages(nil)

	leader := hs.start(askReq{question: fiveWordings[0], productID: kettle.id})
	waitFor(t, "the leader's Answer to start", func() bool { return len(hs.rag.answerCalls()) == 1 })
	followers := startFollowers(hs, fiveWordings)
	waitForWaiters(t, hs, 4)

	const newEpoch = testEpoch + 1
	setEpoch(src, newEpoch)
	svc.setRetrieveEdit(func(_ *ragpb.RetrieveRequest, resp *ragpb.RetrieveResponse) { resp.DatasetEpoch = newEpoch })
	hs.rag.answerAtEpoch(newEpoch)
	svc.setAnswerText(kettle.otherAnswer)
	first.open()
	waitFor(t, "one new generation and three waiting again", func() bool {
		return len(hs.rag.answerCalls()) == 2 && hs.h.Similar.Waiters() == 3
	})
	rest.open()
	leader.wait(t)
	for _, f := range followers {
		f.wait(t)
	}
	sicRecords(t, hs)

	if n := len(hs.rag.answerCalls()); n != 2 {
		t.Errorf("Answer was called %d time(s), want 2", n)
	}
	var misses, hits int
	for _, f := range followers {
		if got := f.response(t).text("answer"); got != kettle.otherAnswer {
			t.Errorf("Ask(%q): answer %q, want the new text %q", f.req.question, got, kettle.otherAnswer)
		}
		f.record(t).number("dataset_epoch_at_retrieval", float64(newEpoch))
		switch f.record(t).get("cache") {
		case "MISS":
			misses++
		case "TIER2_HIT":
			hits++
		}
	}
	if misses != 1 || hits != 3 {
		t.Errorf("followers: %d MISS and %d TIER2_HIT, want 1 and 3", misses, hits)
	}
}

// A follower whose client leaves is ABANDONED, writes nothing, and does not affect the leader.
func TestAFollowerWhoseClientLeavesIsAbandoned(t *testing.T) {
	hs := sicHarness(t, 1, 0)
	hs.embedNear(1, fiveWordings[0], fiveWordings[1])
	g := hs.holdAnswers()
	ctx, leave := context.WithCancel(context.Background())
	defer leave()

	leader := hs.start(askReq{question: fiveWordings[0], productID: kettle.id})
	waitFor(t, "the leader's Answer to start", func() bool { return len(hs.rag.answerCalls()) == 1 })
	follower := hs.start(askReq{question: fiveWordings[1], productID: kettle.id, ctx: ctx})
	waitForWaiters(t, hs, 1)
	leave()
	follower.wait(t)
	g.open()
	leader.wait(t)
	sicRecords(t, hs)

	if !follower.w.wroteNothing() {
		t.Errorf("a follower whose client left was written something: status %d, body %q", follower.w.Code, follower.w.Body)
	}
	rec := follower.record(t)
	rec.str("cache", "ABANDONED")
	rec.str("sic_outcome", "left")
	rec.notNull("sic_wait_ms")
	leader.record(t).str("cache", "MISS")
	if n := len(hs.rag.answerCalls()); n != 1 {
		t.Errorf("Answer was called %d time(s), want 1", n)
	}
}

// The follower's client leaves, and THEN the leader's Answer fails. The follower never starts an LLM run.
func TestAFollowerWhoseClientLeftNeverGenerates(t *testing.T) {
	hs := sicHarness(t, 1, 0)
	hs.embedNear(1, fiveWordings[0], fiveWordings[1])
	g := hs.failFirstAnswer()
	ctx, leave := context.WithCancel(context.Background())
	defer leave()

	leader := hs.start(askReq{question: fiveWordings[0], productID: kettle.id})
	waitFor(t, "the leader's Answer to start", func() bool { return len(hs.rag.answerCalls()) == 1 })
	follower := hs.start(askReq{question: fiveWordings[1], productID: kettle.id, ctx: ctx})
	waitForWaiters(t, hs, 1)
	leave()
	follower.wait(t)
	g.open()
	leader.wait(t)
	sicRecords(t, hs)

	if n := len(hs.rag.answerCalls()); n != 1 {
		t.Errorf("Answer was called %d time(s), want 1: a follower whose client left must not generate", n)
	}
	if !follower.w.wroteNothing() {
		t.Errorf("a follower whose client left was written something: status %d", follower.w.Code)
	}
	rec := follower.record(t)
	rec.str("cache", "ABANDONED")
	rec.absent("tier2_search_failed") // a search cut short by the client is not a failed search
	leader.record(t).str("cache", "GENERATION_FAILED")
}

// A client that leaves at the very moment the leader ends is still "left": Go's select alone would pick one
// of the two ready cases at random.
func TestAFollowerWhoseClientLeftAtTheSameMoment(t *testing.T) {
	var list coalesce.Similar
	ctx, leave := context.WithCancel(context.Background())
	leave()
	for i := 0; i < 100; i++ {
		r := list.Lead(testQuestion(fmt.Sprintf("running %d", i)))
		list.End(r, true) // the leader has ended too
		if outcome, _ := waitForSimilar(ctx, r, time.Time{}); outcome != sicLeft {
			t.Fatalf("round %d: outcome %q, want %q", i, outcome, sicLeft)
		}
	}
}

// Twenty similar requests released together make exactly one leader.
func TestTwentySimilarRequestsHaveOneLeader(t *testing.T) {
	hs := sicHarness(t, 1, 0)
	const n = 20
	wordings := make([]string, n)
	for i := range wordings {
		wordings[i] = fmt.Sprintf("Is wording number %d of the Aurora kettle question fine?", i)
	}
	hs.embedNear(1, wordings...)
	g := hs.holdAnswers()

	var calls []*call
	for _, q := range wordings {
		calls = append(calls, hs.start(askReq{question: q, productID: kettle.id}))
	}
	waitForWaiters(t, hs, n-1)
	g.open()
	for _, c := range calls {
		c.wait(t)
	}
	sicRecords(t, hs)

	if got := len(hs.rag.answerCalls()); got != 1 {
		t.Errorf("Answer was called %d time(s), want 1", got)
	}
	var misses, hits int
	for _, c := range calls {
		switch c.record(t).get("cache") {
		case "MISS":
			misses++
		case "TIER2_HIT":
			hits++
		}
	}
	if misses != 1 || hits != n-1 {
		t.Errorf("%d MISS and %d TIER2_HIT, want 1 and %d", misses, hits, n-1)
	}
}

// One limit covers all the waits of a request. The first leader fails after about 400 ms, and the follower
// then waits for a second running question (held in the list by the test) until the 600 ms limit, so the
// total is about 600 ms. A limit for each wait would give about 1,000.
func TestOneWaitLimitCoversAllWaits(t *testing.T) {
	hs := sicHarness(t, 2, 0)
	hs.h.Limits = Limits{SICWait: 600 * time.Millisecond}
	hs.embedNear(1, fiveWordings[0], fiveWordings[1])
	hs.rag.onAnswer(func(ctx context.Context) error {
		// Only the first Answer is slow; the follower's own run, after the limit, is not.
		if len(hs.rag.answerCalls()) > 1 {
			return nil
		}
		select {
		case <-time.After(400 * time.Millisecond):
			return status.Error(codes.Unavailable, "the model server failed")
		case <-ctx.Done():
			return ctx.Err()
		}
	})
	// The second running question: similar to the follower (cosine 0.87), but less than the first leader is
	// (0.94), so the follower waits for the leader first and for this one second. Only the test ends it.
	second := testQuestion("held by the test")
	second.Vec = float32s(toward(1, 60, 0.90))
	holder := hs.h.Similar.Lead(second)

	leader := hs.start(askReq{question: fiveWordings[0], productID: kettle.id})
	waitFor(t, "the leader's Answer to start", func() bool { return len(hs.rag.answerCalls()) == 1 })
	follower := hs.start(askReq{question: fiveWordings[1], productID: kettle.id})
	follower.wait(t)
	leader.wait(t)
	hs.h.Similar.End(holder, false)
	sicRecords(t, hs)

	rec := follower.record(t)
	rec.str("cache", "MISS")
	rec.str("sic_outcome", "timeout")
	waited, _ := rec.get("sic_wait_ms").(float64)
	if waited < 500 || waited >= 900 {
		t.Errorf("sic_wait_ms = %.0f, want between 500 and 900 (one limit of 600; a limit for each wait gives about 1,000)", waited)
	}
}

// --- conditions 5 and 11 with SIC on --------------------------------------------------------

// Condition 5 with SIC on: the scene of TestSameWordsAfterAnEditGetTheNewText. The second request retrieved
// after an edit and must run its own generation, not join the first.
func TestSICSameWordsAfterAnEdit(t *testing.T) {
	hs := sicHarness(t, 2, 0)
	svc := hs.useSICRAG(t)
	src := hs.h.Epoch.(*fakeEpoch)
	hs.embedFresh(sameWordsFirst, sameWordsSecond)
	sameWordsKey(t)
	g := hs.holdAnswers()

	first := hs.start(askReq{question: sameWordsFirst, productID: kettle.id})
	waitFor(t, "the first Answer to start", func() bool { return len(hs.rag.answerCalls()) == 1 })

	const newEpoch = testEpoch + 1
	setEpoch(src, newEpoch)
	svc.setRetrieveEdit(func(_ *ragpb.RetrieveRequest, resp *ragpb.RetrieveResponse) { resp.DatasetEpoch = newEpoch })
	hs.rag.answerAtEpoch(newEpoch)
	svc.setAnswerText(kettle.otherAnswer)

	second := hs.start(askReq{question: sameWordsSecond, productID: kettle.id})
	waitFor(t, "the second request to start its own Answer", func() bool { return len(hs.rag.answerCalls()) == 2 })
	g.open()
	first.wait(t)
	second.wait(t)
	sicRecords(t, hs)

	if n := len(hs.rag.answerCalls()); n != 2 {
		t.Errorf("Answer was called %d time(s), want 2", n)
	}
	if got := second.response(t).text("answer"); got != kettle.otherAnswer {
		t.Errorf("second request got %q, want the new text %q", got, kettle.otherAnswer)
	}
	second.record(t).notTrue("coalesced")
}

// Condition 5 with SIC on and equal epochs: the same words still share one generation.
func TestSICSameWordsAtOneEpoch(t *testing.T) {
	hs := sicHarness(t, 2, 0)
	key := sameWordsKey(t)
	hs.embedFresh(sameWordsFirst, sameWordsSecond)
	g := hs.holdAnswers()

	first := hs.start(askReq{question: sameWordsFirst, productID: kettle.id})
	waitFor(t, "the first Answer to start", func() bool { return len(hs.rag.answerCalls()) == 1 })
	second := hs.start(askReq{question: sameWordsSecond, productID: kettle.id})
	waitFor(t, "the second request to wait on the first", func() bool { return hs.h.Generations.Waiters(key) == 1 })
	g.open()
	first.wait(t)
	second.wait(t)
	sicRecords(t, hs)

	if n := len(hs.rag.answerCalls()); n != 1 {
		t.Errorf("Answer was called %d time(s), want 1", n)
	}
	second.record(t).boolean("coalesced", true)
}

// Condition 5, last sentence: a request whose retrieval failed has no epoch, and never joins a run that has
// one. With SIC off and on.
func TestSICSameWordsWithNoRetrievalNeverJoinAKnownRun(t *testing.T) {
	for _, tc := range []struct {
		name  string
		sicOn bool
	}{{"sic off", false}, {"sic on", true}} {
		t.Run(tc.name, func(t *testing.T) {
			hs := newHarness(t, 2, 0)
			if tc.sicOn {
				hs.h.SIC, hs.h.Epoch = true, &fakeEpoch{v: testEpoch}
			}
			hs.embedFresh(sameWordsFirst, sameWordsSecond)
			sameWordsKey(t)
			g := hs.holdAnswers()

			first := hs.start(askReq{question: sameWordsFirst, productID: kettle.id})
			waitFor(t, "the first Answer to start", func() bool { return len(hs.rag.answerCalls()) == 1 })
			hs.rag.failRetrieve(status.Error(codes.Unavailable, "retrieval is down"))
			second := hs.start(askReq{question: sameWordsSecond, productID: kettle.id})
			waitFor(t, "the second request to start its own Answer", func() bool { return len(hs.rag.answerCalls()) == 2 })
			g.open()
			first.wait(t)
			second.wait(t)
			if tc.sicOn {
				sicRecords(t, hs)
			} else {
				hs.records(t)
			}

			if second.w.Code != http.StatusOK {
				t.Fatalf("second request: status %d, want 200: %s", second.w.Code, second.w.Body)
			}
			second.record(t).notTrue("coalesced")
			first.record(t).str("cache", "MISS")
		})
	}
}

// Condition 11 with SIC on. 4 permits: A, two requests with A's words and two similar ones; A's client leaves.
// One new Answer call, and all four others are answered: similar questions that wait at the same time add no
// generation.
func TestALeaderThatLeavesCostsOneGeneration(t *testing.T) {
	hs := sicHarness(t, 4, 0)
	key := leaverKey(t)
	similar := []string{fiveWordings[2], fiveWordings[4]}
	hs.embedNear(1, leaverRaw0, leaverRaw1, leaverRaw2, similar[0], similar[1])
	g := hs.holdAnswers()
	ctx, leave := context.WithCancel(context.Background())
	defer leave()

	a := hs.start(askReq{question: leaverRaw0, productID: kettle.id, ctx: ctx})
	waitFor(t, "A's Answer to start", func() bool { return len(hs.rag.answerCalls()) == 1 })
	b1 := hs.start(askReq{question: leaverRaw1, productID: kettle.id})
	b2 := hs.start(askReq{question: leaverRaw2, productID: kettle.id})
	s1 := hs.start(askReq{question: similar[0], productID: kettle.id})
	s2 := hs.start(askReq{question: similar[1], productID: kettle.id})
	waitFor(t, "two requests with A's words to share its run", func() bool { return hs.h.Generations.Waiters(key) == 2 })
	waitForWaiters(t, hs, 2)

	leave()
	a.wait(t)
	// One of A's twins leads the new run (held), and both similar questions wait for it.
	waitFor(t, "one new generation and two similar questions waiting", func() bool {
		return len(hs.rag.answerCalls()) == 2 && hs.h.Similar.Waiters() == 2
	})
	g.open()
	for _, c := range []*call{b1, b2, s1, s2} {
		c.wait(t)
	}
	sicRecords(t, hs)

	a.record(t).str("cache", "ABANDONED")
	for _, c := range []*call{b1, b2, s1, s2} {
		if c.w.Code != http.StatusOK || c.w.wroteNothing() {
			t.Errorf("Ask(%q): status %d, body %q, want an answer", c.req.question, c.w.Code, c.w.Body)
			continue
		}
		if got := c.response(t).text("answer"); got != kettle.answer {
			t.Errorf("Ask(%q): answer %q, want %q", c.req.question, got, kettle.answer)
		}
	}
	for _, c := range []*call{s1, s2} {
		c.record(t).str("cache", "TIER2_HIT")
	}
	if n := kettleAnswers(hs); n != 2 {
		t.Errorf("Answer was called %d time(s) for the kettle, want 2 (A's, and exactly one new run)", n)
	}
}
