package httpapi

// Item 6.0, done conditions 2, 4 and 6 (docs/work/2026-11-17-config-selection/): CONFIG_ID chooses the served
// path, and every record's labels come from the same helpers that choose it. One table sends the SAME five
// requests through every configuration and arm, against the fakes, and checks the `cache` value of each request,
// the fake store's call counts, the embedder's, the RAG service's, and the labels of every record.
//
// This file is new on purpose: no existing httpapi test is edited. It does not call harness.records(), because
// that checks config_id against the harness's own constant (testConfigID, 5) and these rows run other
// configurations; recordsOf below does the same join and leaves that one check out.
//
// Invalidation (condition 6) is wired in cmd/gateway's main, for configuration 5 only: the handler skips the
// tombstone check, the epoch guard and Register when Deps and Epoch are nil. So the rows of configurations 1 to 4
// are built as main builds them, with neither attached, and the row of configuration 5 attaches both; what pins
// main itself is cmd/gateway's config_wiring_test.go.

import (
	"sync"
	"testing"
	"time"

	"github.com/hung/thesis/gateway/internal/cache"
	"github.com/hung/thesis/gateway/internal/reuse"
)

// countingDeps is a fake dependency map that also counts the hit-path tombstone checks.
type countingDeps struct {
	*fakeDeps
	cmu    sync.Mutex
	checks int
}

func (c *countingDeps) Invalidated(entryID string) bool {
	c.cmu.Lock()
	c.checks++
	c.cmu.Unlock()
	return c.fakeDeps.Invalidated(entryID)
}

func (c *countingDeps) checkCount() int {
	c.cmu.Lock()
	defer c.cmu.Unlock()
	return c.checks
}

// The five requests, all about the kettle. The fresh question starts a miss; the paraphrase is 0.95 from it; the
// third is 0.95 from the seeded HEADPHONES entry; the fourth is 0.95 from the seeded KETTLE entry that lives in
// another namespace (a policy namespace of the same product).
const (
	cpFresh = "Is the Aurora kettle dishwasher safe?"
	cpPara  = "Can the Aurora kettle go in the dishwasher?"
	cpToHP  = "What does the Aurora kettle come with?"
	cpToKn  = "Can I send back the Aurora kettle?"
)

const (
	cpDirHP     = 1 // the seeded headphones entry
	cpDirKn     = 2 // the seeded kettle entry in another namespace
	cpKnNS      = "policy-returns-electronics@product-kettle-01"
	cpOtherDir1 = 50
	cpOtherDir2 = 51
	cpOtherDir3 = 52
)

// cpWant is what one configuration must do with the five requests, counted at the fakes.
type cpWant struct {
	cache []string // the `cache` value of each of the five requests

	get, put, putT2                         int
	searchAll, searchProduct, searchNS      int
	embeds, answers, retrieves              int
	bumps, touches, trims                   int
	scope, writes, gate, mixed, hitRuleName string
}

var (
	cpClosed = reuse.LaneBand{Lo: reuse.PinnedLo, Hi: reuse.PinnedLo}
	cpOpen   = reuse.LaneBand{Lo: reuse.PinnedLo, Hi: reuse.PinnedHiOn}
)

// cpShape is what each served path does, whatever its labels; the rows below add the labels.
var (
	// 1: no cache. Nothing read, nothing written, nothing embedded, every request generates.
	cpShapeNone = cpWant{
		cache:     []string{"MISS", "MISS", "MISS", "MISS", "MISS"},
		answers:   5,
		retrieves: 5,
		scope:     "none", writes: "off",
	}
	// 2: Tier 1 only. The repeat hits; the paraphrase misses; no embedding, no Tier-2 call, no Tier-2 write.
	// Every miss touches the LRU and trims to capacity, so Tier 1 is bounded like the others.
	cpShapeTier1 = cpWant{
		cache: []string{"MISS", "TIER1_HIT", "MISS", "MISS", "MISS"},
		get:   5, put: 4,
		answers: 4, retrieves: 4,
		touches: 5, trims: 4,
		scope: "none", writes: "on",
	}
	// 3: similarity alone over the whole cache. The headphones entry serves a kettle question.
	cpShapeCache = cpWant{
		cache: []string{"MISS", "TIER1_HIT", "TIER2_HIT", "TIER2_HIT", "TIER2_HIT"},
		get:   5, put: 4, putT2: 1,
		searchAll: 4,
		embeds:    4, answers: 1, retrieves: 4,
		bumps: 3, touches: 5, trims: 1,
		scope: "cache", writes: "on", hitRuleName: "similarity",
	}
	// 3': similarity within the product. The headphones entry is refused; the kettle entry from another policy
	// namespace is served.
	cpShapeProduct = cpWant{
		cache: []string{"MISS", "TIER1_HIT", "TIER2_HIT", "MISS", "TIER2_HIT"},
		get:   5, put: 4, putT2: 2,
		searchProduct: 4,
		embeds:        4, answers: 2, retrieves: 4,
		bumps: 2, touches: 5, trims: 2,
		scope: "product", writes: "on", hitRuleName: "similarity",
	}
	// 4 and 5: the served rule. Both seeded entries are in other namespaces, so both are refused.
	cpShapeNamespace = cpWant{
		cache: []string{"MISS", "TIER1_HIT", "TIER2_HIT", "MISS", "MISS"},
		get:   5, put: 4, putT2: 3,
		searchNS: 4,
		embeds:   4, answers: 3, retrieves: 4,
		bumps: 1, touches: 5, trims: 3,
		scope: "namespace", writes: "on", hitRuleName: "namespace",
	}
)

func cpWith(w cpWant, gate, mixed string) cpWant {
	w.gate, w.mixed = gate, mixed
	return w
}

// seedConfigPathEntries stores the two entries every row of the table starts from: a headphones entry (its own
// product and namespace) and a kettle entry in another, policy, namespace. Both carry the product_id that
// configuration 3's search filters on.
func seedConfigPathEntries(hs *harness) (hp, kn cache.Tier2Entry) {
	hp = hitFixture(headphones, "What comes in the EarBuds Pop box?")
	hp.ProductID = headphones.id
	hs.store.seedTier2(hp, float32s(basis(cpDirHP)))
	kn = hitFixture(kettle, "How do I return the Aurora kettle?")
	kn.Namespace, kn.Lane, kn.ProductID, kn.Answer = cpKnNS, string(reuse.LanePolicy), kettle.id, kettle.otherAnswer
	hs.store.seedTier2(kn, float32s(basis(cpDirKn)))
	return hp, kn
}

// recordsOf is harness.records without its config_id check: it joins the calls, closes the log, reads it back
// and returns each call's record. A call is matched by the request_id of its response when it has one (a 200 or
// a shed) and otherwise by its question, which must then be unique among the calls (an abandoned request
// writes no response, and a failed generation answers with plain text).
func (hs *harness) recordsOf(t *testing.T, calls []*call) []fields {
	t.Helper()
	if !joinWithin(&hs.asks, waitDeadline) {
		t.Fatalf("an Ask call did not return within %v", waitDeadline)
	}
	if err := hs.h.Eval.Close(); err != nil {
		t.Fatalf("closing the eval log: %v", err)
	}
	recs := readJSONL(t, hs.logPath)
	if len(recs) != len(calls) {
		t.Fatalf("%d eval records for %d Ask calls; §H requires exactly one per request", len(recs), len(calls))
	}
	claimed := make([]bool, len(recs))
	byID := map[string]int{}
	for i, r := range recs {
		id, _ := r["request_id"].(string)
		byID[id] = i
	}
	for _, c := range calls {
		c.wait(t)
		if id, ok := c.resp["request_id"].(string); ok {
			i, found := byID[id]
			if !found {
				t.Fatalf("Ask(%q) answered with request_id %q, which no eval record carries", c.req.question, id)
			}
			c.rec, claimed[i] = recs[i], true
		}
	}
	for _, c := range calls {
		if c.rec != nil {
			continue
		}
		match := -1
		for i, r := range recs {
			if !claimed[i] && r["query_raw"] == c.req.question {
				if match >= 0 {
					t.Fatalf("Ask(%q) matches more than one unclaimed record; give it a question no other call uses", c.req.question)
				}
				match = i
			}
		}
		if match < 0 {
			t.Fatalf("Ask(%q) has no eval record", c.req.question)
		}
		c.rec, claimed[match] = recs[match], true
	}
	out := make([]fields, len(calls))
	for i, c := range calls {
		out[i] = c.record(t)
	}
	return out
}

func TestConfigurationPaths(t *testing.T) {
	for _, row := range []struct {
		name        string
		configID    int
		baseline    bool
		gate        reuse.Gate
		band        reuse.LaneBand
		invalidates bool
		want        cpWant
	}{
		{"1 no cache", 1, false, reuse.GateOff, cpClosed, false, cpWith(cpShapeNone, "off", "off")},
		{"2 Tier 1 only", 2, false, reuse.GateOff, cpClosed, false, cpWith(cpShapeTier1, "off", "off")},
		{"3 similarity alone", 3, false, reuse.GateOff, cpClosed, false, cpWith(cpShapeCache, "off", "off")},
		{"3' similarity within the product", 3, true, reuse.GateOff, cpClosed, false, cpWith(cpShapeProduct, "off", "off")},
		{"4 gate off, MIXED off", 4, false, reuse.GateOff, cpClosed, false, cpWith(cpShapeNamespace, "off", "off")},
		{"4 gate on, MIXED off", 4, false, reuse.GateOn, cpClosed, false, cpWith(cpShapeNamespace, "on", "off")},
		{"4 gate on, MIXED on", 4, false, reuse.GateOn, cpOpen, false, cpWith(cpShapeNamespace, "on", "on")},
		{"5 gate off, MIXED off", 5, false, reuse.GateOff, cpClosed, true, cpWith(cpShapeNamespace, "off", "off")},
		{"5 gate on, MIXED off", 5, false, reuse.GateOn, cpClosed, true, cpWith(cpShapeNamespace, "on", "off")},
		{"5 gate on, MIXED on", 5, false, reuse.GateOn, cpOpen, true, cpWith(cpShapeNamespace, "on", "on")},
	} {
		row := row
		t.Run(row.name, func(t *testing.T) {
			hs := newHarness(t, 1, 0)
			hs.h.ConfigID = row.configID
			hs.h.ProductBaseline = row.baseline
			hs.h.SupportGate = row.gate
			hs.h.LaneBand = row.band
			hs.h.Capacity = 1

			var fd *countingDeps
			var ep *fakeEpoch
			if row.invalidates { // as main wires configuration 5, and no other
				fd = &countingDeps{fakeDeps: newFakeDeps()}
				ep = &fakeEpoch{v: testEpoch}
				hs.h.Deps, hs.h.Epoch = fd, ep
			}

			// Two seeded entries: a headphones entry (its own product and namespace) and a kettle entry in
			// another, policy, namespace. Both carry the product_id the 3' search filters on.
			hp, kn := seedConfigPathEntries(hs)

			hs.embedFresh(cpFresh) // direction freshDirections (100): orthogonal to everything seeded
			hs.embedder.learn(cpPara, toward(freshDirections, cpOtherDir3, hitCos))
			hs.embedder.learn(cpToHP, toward(cpDirHP, cpOtherDir1, hitCos))
			hs.embedder.learn(cpToKn, toward(cpDirKn, cpOtherDir2, hitCos))

			var calls []*call
			for _, q := range []string{cpFresh, cpFresh, cpPara, cpToHP, cpToKn} {
				calls = append(calls, hs.ask(t, askReq{question: q, productID: kettle.id}))
			}

			// The detached writes of a Tier-2 hit (the bump, the promotion) finish after the response. Wait for
			// the ones this configuration must make, then give a path that must make none a moment to prove it.
			w := row.want
			waitFor(t, "the hit_count bumps", func() bool { return hs.store.callCount("BumpHitCount") >= w.bumps })
			waitFor(t, "every Tier-1 write", func() bool { return hs.store.callCount("Put") >= w.put })
			time.Sleep(50 * time.Millisecond)
			recs := hs.recordsOf(t, calls)

			// The `cache` value of every request, in the response and in the record.
			for i, c := range calls {
				if got := c.response(t).get("cache"); got != w.cache[i] {
					t.Errorf("request %d (%q): response cache = %v, want %s", i+1, c.req.question, got, w.cache[i])
				}
				recs[i].str("cache", w.cache[i])
			}

			// The fakes' call counts.
			for _, n := range []struct {
				what      string
				got, want int
			}{
				{"Get", hs.store.callCount("Get"), w.get},
				{"Put", hs.store.callCount("Put"), w.put},
				{"PutTier2", hs.store.callCount("PutTier2"), w.putT2},
				{"NearestTier2", hs.store.callCount("NearestTier2"), w.searchAll},
				{"NearestTier2ForProduct", hs.store.callCount("NearestTier2ForProduct"), w.searchProduct},
				{"NearestTier2InNamespace", hs.store.callCount("NearestTier2InNamespace"), w.searchNS},
				{"BumpHitCount", hs.store.callCount("BumpHitCount"), w.bumps},
				{"Touch", hs.store.callCount("Touch"), w.touches},
				{"TrimToCapacity", hs.store.callCount("TrimToCapacity"), w.trims},
				{"embedder calls", func() int { c, _ := hs.embedder.counts(); return c }(), w.embeds},
				{"Answer calls", len(hs.rag.answerCalls()), w.answers},
				{"Retrieve calls", len(hs.rag.retrieveCalls()), w.retrieves},
			} {
				if n.got != n.want {
					t.Errorf("%s called %d times, want %d", n.what, n.got, n.want)
				}
			}
			for _, c := range hs.store.trimmedTo() {
				if c != 1 {
					t.Errorf("TrimToCapacity was given capacity %d, want 1", c)
				}
			}

			// Labels, on every record: they come from the same helpers that chose the path.
			for i, rec := range recs {
				rec.number("config_id", float64(row.configID))
				rec.str("search_scope", w.scope)
				rec.str("cache_writes", w.writes)
				rec.str("support_gate", w.gate)
				rec.str("mixed_lane", w.mixed)
				if w.cache[i] == "TIER2_HIT" {
					rec.str("reuse_rule", w.hitRuleName)
					rec.str("refusal_cause", "NONE")
					rec.str("hit_scope", "product")
				}
				if row.configID <= 3 {
					rec.null("query_lane") // no lane was derived: configurations 1 to 3 have none
				} else if w.cache[i] == "TIER2_HIT" {
					rec.str("query_lane", "SPEC")
				}
				if row.configID <= 2 { // the Tier-2 fields stay null (interfaces.md A)
					rec.null("similarity")
					rec.null("source_overlap")
					rec.null("refusal_cause")
					rec.null("t_embed_ms")
					rec.null("t_search_ms")
				}
			}

			// Which entry each Tier-2 hit served.
			switch row.want.scope {
			case "cache":
				recs[3].str("entry_id", hp.EntryID) // 3 serves another product's entry
				calls[3].response(t).str("answer", headphones.answer)
				recs[4].str("entry_id", kn.EntryID)
				calls[4].response(t).str("answer", kettle.otherAnswer)
				recs[3].null("support_lex") // the gate did not run
			case "product":
				// A candidate was judged (the nearest of the same product), and it is not the headphones entry.
				if got := recs[3].text("candidate_entry_id"); got == hp.EntryID {
					t.Errorf("3' judged the headphones entry (another product) as the nearest candidate")
				}
				recs[3].str("refusal_cause", "SIMILARITY")
				recs[4].str("entry_id", kn.EntryID) // ...and the other-namespace kettle entry serves
				calls[4].response(t).str("answer", kettle.otherAnswer)
			case "namespace":
				for _, i := range []int{3, 4} { // both seeded entries are refused, and neither is served
					calls[i].response(t).str("answer", kettle.answer)
					if recs[i].get("entry_id") == hp.EntryID || recs[i].get("entry_id") == kn.EntryID {
						t.Errorf("request %d served a seeded entry from another namespace", i+1)
					}
				}
			}
			// A repeat serves the entry the first request wrote, when anything was written.
			if w.writes == "on" {
				recs[1].str("entry_id", recs[0].text("entry_id"))
			} else {
				for _, rec := range recs {
					rec.str("entry_id", "")
				}
			}

			// Invalidation: configuration 5 only (condition 6).
			if row.invalidates {
				if n := len(fd.registrations()); n != w.putT2 {
					t.Errorf("configuration 5 made %d Register calls, want %d (one per write-back)", n, w.putT2)
				}
				if fd.checkCount() == 0 {
					t.Errorf("configuration 5 never ran the hit-path tombstone check")
				}
				if ep.readCount() != w.putT2 {
					t.Errorf("configuration 5 read the epoch %d times, want %d (one per write-back)", ep.readCount(), w.putT2)
				}
			}
		})
	}
}

// The helpers are the only place a configuration is mapped to behaviour (config.go); this pins the map itself,
// including the zero value, which must stay today's path (the property that lets every test that predates item
// 6.0 run unedited).
func TestConfigHelpersMapEachPath(t *testing.T) {
	for _, c := range []struct {
		name                  string
		id                    int
		baseline, writesOff   bool
		scope                 SearchScope
		reads, embeds, writes bool
		cacheWrites           string
	}{
		{"zero value", 0, false, false, SearchNamespace, true, true, true, "on"},
		{"1", 1, false, false, SearchNone, false, false, false, "off"},
		{"2", 2, false, false, SearchNone, true, false, true, "on"},
		{"3", 3, false, false, SearchCache, true, true, true, "on"},
		{"3'", 3, true, false, SearchProduct, true, true, true, "on"},
		{"4", 4, false, false, SearchNamespace, true, true, true, "on"},
		{"5", 5, false, false, SearchNamespace, true, true, true, "on"},
		{"3 static", 3, false, true, SearchCache, true, true, false, "off"},
		{"5 static", 5, false, true, SearchNamespace, true, true, false, "off"},
		{"2 static", 2, false, true, SearchNone, true, false, false, "off"},
		{"1 static", 1, false, true, SearchNone, false, false, false, "off"},
		{"4 with the 3' flag set", 4, true, false, SearchNamespace, true, true, true, "on"}, // 3' is an arm of 3 only
	} {
		h := &Handler{ConfigID: c.id, ProductBaseline: c.baseline, WritesOff: c.writesOff}
		if got := h.searchScope(); got != c.scope {
			t.Errorf("%s: searchScope = %q, want %q", c.name, got, c.scope)
		}
		if got := h.readsTier1(); got != c.reads {
			t.Errorf("%s: readsTier1 = %v, want %v", c.name, got, c.reads)
		}
		if got := h.embeds(); got != c.embeds {
			t.Errorf("%s: embeds = %v, want %v", c.name, got, c.embeds)
		}
		if got := h.writes(); got != c.writes {
			t.Errorf("%s: writes = %v, want %v", c.name, got, c.writes)
		}
		if got := h.cacheWrites(); got != c.cacheWrites {
			t.Errorf("%s: cacheWrites = %q, want %q", c.name, got, c.cacheWrites)
		}
		if h.SearchScopeName() != string(c.scope) || h.CacheWritesName() != c.cacheWrites {
			t.Errorf("%s: the exported label accessors disagree with the helpers", c.name)
		}
	}
}
