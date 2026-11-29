package httpapi

// Item 7.0, done condition 1 (docs/work/2026-11-29-embed-once/): every Tier-1 miss embeds the question once,
// in the gateway, and hands that vector to Retrieve and to Answer. The failure is silent. A request that sent
// no vector, or another question's, would still be answered and cached, and the RAG service would embed the
// query again for each of its searches (interfaces.md B v0.41, ADR-037), or search with the wrong question.
//
// The rows are TestConfigurationPaths' (copied, not shared: that file is not edited), run through the same
// five requests.

import (
	"net/http"
	"testing"

	"google.golang.org/grpc/codes"
	"google.golang.org/grpc/status"

	"github.com/hung/thesis/gateway/internal/reuse"
)

// embeddedAs is the vector the fake embedder holds for question, narrowed to float32 as embed.Client does.
func (hs *harness) embeddedAs(t *testing.T, question string) []float32 {
	t.Helper()
	hs.embedder.mu.Lock()
	defer hs.embedder.mu.Unlock()
	v, ok := hs.embedder.vectors[nomicQueryPrefix+question]
	if !ok {
		t.Fatalf("the fake embedder holds no vector for %q", question)
	}
	return float32s(v)
}

func checkVector(t *testing.T, what string, got, want []float32) {
	t.Helper()
	if len(got) != 768 {
		t.Errorf("%s carries %d values, want 768", what, len(got))
		return
	}
	if len(got) != len(want) {
		t.Errorf("%s carries %d values, its question's vector has %d", what, len(got), len(want))
		return
	}
	for i := range want {
		if got[i] != want[i] {
			t.Errorf("%s: value %d is %v, its own question's vector has %v (another question's vector?)", what, i, got[i], want[i])
			return
		}
	}
}

func TestEveryTier1MissEmbedsOnce(t *testing.T) {
	for _, row := range []struct {
		name        string
		configID    int
		baseline    bool
		gate        reuse.Gate
		band        reuse.LaneBand
		invalidates bool
	}{
		{"1 no cache", 1, false, reuse.GateOff, cpClosed, false},
		{"2 Tier 1 only", 2, false, reuse.GateOff, cpClosed, false},
		{"3 similarity alone", 3, false, reuse.GateOff, cpClosed, false},
		{"3' similarity within the product", 3, true, reuse.GateOff, cpClosed, false},
		{"4 gate off, MIXED off", 4, false, reuse.GateOff, cpClosed, false},
		{"4 gate on, MIXED off", 4, false, reuse.GateOn, cpClosed, false},
		{"4 gate on, MIXED on", 4, false, reuse.GateOn, cpOpen, false},
		{"5 gate off, MIXED off", 5, false, reuse.GateOff, cpClosed, true},
		{"5 gate on, MIXED off", 5, false, reuse.GateOn, cpClosed, true},
		{"5 gate on, MIXED on", 5, false, reuse.GateOn, cpOpen, true},
	} {
		row := row
		t.Run(row.name, func(t *testing.T) {
			hs := newHarness(t, 1, 0)
			hs.h.ConfigID = row.configID
			hs.h.ProductBaseline = row.baseline
			hs.h.SupportGate = row.gate
			hs.h.LaneBand = row.band
			hs.h.Capacity = 1
			if row.invalidates {
				hs.h.Deps, hs.h.Epoch = &countingDeps{fakeDeps: newFakeDeps()}, &fakeEpoch{v: testEpoch}
			}
			seedConfigPathEntries(hs)
			hs.embedFresh(cpFresh)
			hs.embedder.learn(cpPara, toward(freshDirections, cpOtherDir3, hitCos))
			hs.embedder.learn(cpToHP, toward(cpDirHP, cpOtherDir1, hitCos))
			hs.embedder.learn(cpToKn, toward(cpDirKn, cpOtherDir2, hitCos))

			var calls []*call
			for _, q := range []string{cpFresh, cpFresh, cpPara, cpToHP, cpToKn} {
				calls = append(calls, hs.ask(t, askReq{question: q, productID: kettle.id}))
			}
			recs := hs.recordsOf(t, calls)

			misses := 0
			for _, rec := range recs {
				if rec.text("cache") != "TIER1_HIT" {
					misses++
				}
			}
			embeds, _ := hs.embedder.counts()
			wantEmbeds := misses
			if row.configID <= 2 {
				wantEmbeds = 0 // configurations 1 and 2 never embed in the gateway (interfaces.md I16)
			}
			if embeds != wantEmbeds {
				t.Errorf("the embedder was called %d times, want %d (%d Tier-1 misses)", embeds, wantEmbeds, misses)
			}

			sends := row.configID >= 3
			for i, rc := range hs.rag.retrieveCalls() {
				if !sends {
					if len(rc.vector) != 0 {
						t.Errorf("Retrieve %d carries a vector in configuration %d", i+1, row.configID)
					}
					continue
				}
				checkVector(t, "Retrieve of "+rc.query, rc.vector, hs.embeddedAs(t, rc.query))
			}
			for i, ac := range hs.rag.answerCalls() {
				if !sends {
					if len(ac.vector) != 0 {
						t.Errorf("Answer %d carries a vector in configuration %d", i+1, row.configID)
					}
					continue
				}
				checkVector(t, "Answer of "+ac.query, ac.vector, hs.embeddedAs(t, ac.query))
			}
			if n := len(hs.rag.retrieveCalls()); n != misses {
				t.Errorf("%d Retrieve calls for %d Tier-1 misses", n, misses)
			}
		})
	}
}

// When Retrieve fails but the embedding worked, Answer's own fallback retrieval gets the vector, so the
// service embeds nothing.
func TestAnswerFallbackCarriesTheVector(t *testing.T) {
	hs := newHarness(t, 1, 0)
	const q = "Is the Aurora kettle safe on a gas hob?"
	hs.embedFresh(q)
	hs.rag.failRetrieve(status.Error(codes.Unavailable, "the corpus index is offline"))

	c := hs.ask(t, askReq{question: q, productID: kettle.id})
	hs.records(t)

	if c.w.Code != http.StatusOK {
		t.Fatalf("status %d, want 200: %s", c.w.Code, c.w.Body)
	}
	answers := hs.rag.answerCalls()
	if len(answers) != 1 {
		t.Fatalf("%d Answer calls, want 1", len(answers))
	}
	if len(answers[0].retrievedIDs) != 0 {
		t.Errorf("Answer got chunk ids %v although Retrieve failed", answers[0].retrievedIDs)
	}
	checkVector(t, "the fallback Answer", answers[0].vector, hs.embeddedAs(t, q))
}

// When the embedding fails the request is still answered (MISS), Retrieve goes by text, and the record keeps
// what that retrieval returned.
func TestEmbedFailureRetrievesByText(t *testing.T) {
	hs := newHarness(t, 1, 0)
	const q = "Which material is the Aurora kettle body?"
	hs.embedder.learn(q, toward(1, 2, hitCos))
	hs.embedder.failEverything()

	c := hs.ask(t, askReq{question: q, productID: kettle.id})
	hs.records(t)

	if c.w.Code != http.StatusOK {
		t.Fatalf("status %d, want 200: %s", c.w.Code, c.w.Body)
	}
	c.response(t).str("cache", "MISS")
	retrieves := hs.rag.retrieveCalls()
	if len(retrieves) != 1 {
		t.Fatalf("%d Retrieve calls, want 1", len(retrieves))
	}
	if retrieves[0].query != q || len(retrieves[0].vector) != 0 {
		t.Errorf("Retrieve got query %q with %d vector values, want the question and none", retrieves[0].query, len(retrieves[0].vector))
	}
	rec := c.record(t)
	rec.notNull("retrieved_chunk_ids")
	rec.number("dataset_epoch_at_retrieval", float64(testEpoch))
}
