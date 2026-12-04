package httpapi

// Item 7.0a, done condition 5: the same-words bug (docs/work/2026-12-03-semantic-coalescing/design.md).
//
// A request that retrieved AFTER an edit joined a generation that started BEFORE it, and was given the
// old answer. The key of the coalescing group is the Tier-1 key, which holds no epoch. These two tests
// are written and run on today's code first: the first must fail because Answer was called once, the
// second pins the case that must not change (equal epochs share one run).

import (
	"net/http"
	"testing"

	"github.com/hung/thesis/gateway/internal/cache"
	"github.com/hung/thesis/gateway/internal/ragpb"
)

// sameWordsPair is one question in two raw texts that normalise to the same Tier-1 key.
const (
	sameWordsFirst  = "Is the Aurora kettle cordless?"
	sameWordsSecond = "is the aurora kettle cordless"
)

func sameWordsKey(t *testing.T) string {
	t.Helper()
	key := cache.Key(cache.Normalize(sameWordsFirst), kettle.id)
	if other := cache.Key(cache.Normalize(sameWordsSecond), kettle.id); other != key {
		t.Fatalf("fixture: %q and %q must share a Tier-1 key", sameWordsFirst, sameWordsSecond)
	}
	return key
}

// Request 1 retrieves at epoch 7 and its Answer is held. Then an edit lands: the retrieval epoch, the
// Answer epoch and the answer text all change. Request 2 has the same words and retrieves at epoch 8.
// It must not join request 1's run, because that run read the old text.
func TestSameWordsAfterAnEditGetTheNewText(t *testing.T) {
	hs := newHarness(t, 2, 0)
	key := sameWordsKey(t)
	hs.embedFresh(sameWordsFirst, sameWordsSecond)
	svc := hs.useSICRAG(t)
	g := hs.holdAnswers()

	first := hs.start(askReq{question: sameWordsFirst, productID: kettle.id})
	waitFor(t, "the first Answer to start", func() bool { return len(hs.rag.answerCalls()) == 1 })

	// The edit: from here on Retrieve says epoch 8 and Answer says epoch 8 with the new text.
	const newEpoch = testEpoch + 1
	svc.setRetrieveEdit(func(_ *ragpb.RetrieveRequest, resp *ragpb.RetrieveResponse) { resp.DatasetEpoch = newEpoch })
	hs.rag.answerAtEpoch(newEpoch)
	svc.setAnswerText(kettle.otherAnswer)

	second := hs.start(askReq{question: sameWordsSecond, productID: kettle.id})
	// Either it joins the old run (today's bug) or it starts its own Answer. Both end this wait.
	waitFor(t, "the second request to join the run or start its own", func() bool {
		return hs.h.Generations.Waiters(key) == 1 || len(hs.rag.answerCalls()) == 2
	})
	g.open()
	first.wait(t)
	second.wait(t)
	hs.records(t)

	if n := len(hs.rag.answerCalls()); n != 2 {
		t.Errorf("Answer was called %d time(s), want 2: a request that retrieved after the edit must run its own generation", n)
	}
	if second.w.Code != http.StatusOK {
		t.Fatalf("second request: status %d, want 200: %s", second.w.Code, second.w.Body)
	}
	if got := second.response(t).text("answer"); got != kettle.otherAnswer {
		t.Errorf("second request got %q, want the new text %q", got, kettle.otherAnswer)
	}
	if got := first.response(t).text("answer"); got != kettle.answer {
		t.Errorf("first request got %q, want the text it read %q", got, kettle.answer)
	}
}

// With equal epochs the two requests still share one run.
func TestSameWordsAtOneEpochShareOneRun(t *testing.T) {
	hs := newHarness(t, 2, 0)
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
	hs.records(t)

	if n := len(hs.rag.answerCalls()); n != 1 {
		t.Errorf("Answer was called %d time(s), want 1", n)
	}
	second.record(t).boolean("coalesced", true)
	if got := second.response(t).text("answer"); got != kettle.answer {
		t.Errorf("second request got %q, want %q", got, kettle.answer)
	}
}
