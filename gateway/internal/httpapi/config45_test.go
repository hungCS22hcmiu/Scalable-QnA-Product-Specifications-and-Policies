package httpapi

// Item 6.0, done condition 3 (docs/work/2026-11-17-config-selection/): configurations 4 and 5 at `mutation: off`.
// ADR-033 reasons that configuration 5 has the same served path as configuration 4's chosen arm, and so is not swept
// apart from it; item 6.0's tests decide whether that is true. This test runs the same requests through 4 and 5 in
// each of ADR-016's three arms and compares the records field by field. `request_id`, `ts`, `config_id` and every
// `t_*` timing are left out; entry ids are random, so `entry_id` and `candidate_entry_id` are renamed by order of
// first appearance. The requests are the five of config_paths_test.go plus one coalesced pair.
//
// If the records differ, the test FAILS and says which fields: configuration 5 is then its own cell and a new
// pre-registration entry says so (ADR-033). The test is not changed to make them equal.

import (
	"fmt"
	"reflect"
	"sort"
	"strings"
	"testing"

	"github.com/hung/thesis/gateway/internal/cache"
	"github.com/hung/thesis/gateway/internal/reuse"
)

const cpPair = "Does the Aurora kettle have a water level window?"

// runFourFive runs the requests through configuration id (4 or 5) in one arm, and returns the normalised records,
// in request order, the coalesced pair last and its leader first.
func runFourFive(t *testing.T, id int, gate reuse.Gate, band reuse.LaneBand) []map[string]any {
	t.Helper()
	hs := newHarness(t, 1, 0)
	hs.h.ConfigID = id
	hs.h.Mutation = "off"
	hs.h.SupportGate = gate
	hs.h.LaneBand = band
	hs.h.Capacity = 1
	if id == 5 { // as main wires configuration 5, and no other
		hs.h.Deps, hs.h.Epoch = newFakeDeps(), &fakeEpoch{v: testEpoch}
	}

	seedConfigPathEntries(hs)
	hs.embedFresh(cpFresh, cpPair)
	hs.embedder.learn(cpPara, toward(freshDirections, cpOtherDir3, hitCos))
	hs.embedder.learn(cpToHP, toward(cpDirHP, cpOtherDir1, hitCos))
	hs.embedder.learn(cpToKn, toward(cpDirKn, cpOtherDir2, hitCos))

	var calls []*call
	for _, q := range []string{cpFresh, cpFresh, cpPara, cpToHP, cpToKn} {
		calls = append(calls, hs.ask(t, askReq{question: q, productID: kettle.id}))
	}
	// One coalesced pair: one generation, two MISS records.
	g := hs.holdAnswers()
	key := cache.Key(cache.Normalize(cpPair), kettle.id)
	leader := hs.start(askReq{question: cpPair, productID: kettle.id})
	follower := hs.start(askReq{question: cpPair, productID: kettle.id})
	waitFor(t, "the follower to wait on the leader", func() bool { return hs.h.Generations.Waiters(key) == 1 })
	g.open()
	calls = append(calls, leader, follower)

	waitFor(t, "the hit_count bump", func() bool { return hs.store.callCount("BumpHitCount") >= 1 })
	waitFor(t, "every Tier-1 write", func() bool { return hs.store.callCount("Put") >= 5 })
	recs := hs.recordsOf(t, calls)

	out := make([]map[string]any, len(recs))
	for i, r := range recs {
		out[i] = r.m
	}
	// Which of the pair is the leader is the scheduler's choice: put the leader first.
	if co, _ := out[5]["coalesced"].(bool); co {
		out[5], out[6] = out[6], out[5]
	}

	// Rename the random entry ids by order of first appearance, and drop what is allowed to differ.
	names := map[string]string{}
	rename := func(v any) any {
		id, _ := v.(string)
		if id == "" {
			return v
		}
		if _, ok := names[id]; !ok {
			names[id] = fmt.Sprintf("entry-%d", len(names)+1)
		}
		return names[id]
	}
	norm := make([]map[string]any, len(out))
	for i, r := range out {
		n := map[string]any{}
		for k, v := range r {
			switch {
			case k == "request_id" || k == "ts" || k == "config_id" || strings.HasPrefix(k, "t_"):
				continue
			case k == "entry_id" || k == "candidate_entry_id":
				n[k] = rename(v)
			default:
				n[k] = v
			}
		}
		norm[i] = n
	}
	return norm
}

func TestConfigurations4And5ServeTheSamePathAtMutationOff(t *testing.T) {
	for _, arm := range []struct {
		name string
		gate reuse.Gate
		band reuse.LaneBand
	}{
		{"gate off, MIXED off", reuse.GateOff, cpClosed},
		{"gate on, MIXED off", reuse.GateOn, cpClosed},
		{"gate on, MIXED on", reuse.GateOn, cpOpen},
	} {
		arm := arm
		t.Run(arm.name, func(t *testing.T) {
			four := runFourFive(t, 4, arm.gate, arm.band)
			five := runFourFive(t, 5, arm.gate, arm.band)
			if len(four) != len(five) {
				t.Fatalf("configuration 4 wrote %d records, configuration 5 wrote %d", len(four), len(five))
			}
			// Not vacuous: a MISS, a TIER1_HIT and a TIER2_HIT are all in the sequence, and the pair is two MISS records.
			var seen []string
			for _, r := range four {
				seen = append(seen, fmt.Sprint(r["cache"]))
			}
			if want := "MISS TIER1_HIT TIER2_HIT MISS MISS MISS MISS"; strings.Join(seen, " ") != want {
				t.Fatalf("configuration 4's cache values are %q, want %q", strings.Join(seen, " "), want)
			}

			differs := false
			for i := range four {
				if reflect.DeepEqual(four[i], five[i]) {
					continue
				}
				differs = true
				var fields []string
				keys := map[string]bool{}
				for k := range four[i] {
					keys[k] = true
				}
				for k := range five[i] {
					keys[k] = true
				}
				for k := range keys {
					if !reflect.DeepEqual(four[i][k], five[i][k]) {
						fields = append(fields, fmt.Sprintf("%s (4: %v, 5: %v)", k, four[i][k], five[i][k]))
					}
				}
				sort.Strings(fields)
				t.Errorf("request %d (%v): configuration 4 and 5 records differ in: %s", i+1, four[i]["cache"], strings.Join(fields, "; "))
			}
			if differs {
				t.Errorf("configuration 5 is NOT the same path as configuration 4 in the arm %q at mutation off: it is its own cell (ADR-033)", arm.name)
			}
		})
	}
}
