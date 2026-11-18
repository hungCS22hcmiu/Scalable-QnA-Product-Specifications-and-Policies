package httpapi

// Item 6.0, done condition 8, Go side (docs/work/2026-11-17-config-selection/): the write-disabled mode, the static
// arm of ADR-034 and item 6.5. With Handler.WritesOff set, EVERY exit path of Ask makes no write to the cache:
// no Put (a miss's Tier-1 write, or a hit's promotion), PutTier2, Touch, TrimToCapacity, BumpHitCount or Register.
// A run in this mode must not change the cache it reads, or M15 would join two different caches and print a rate.
//
// One handler is driven through seven exits: a Tier-1 hit, a Tier-2 hit, a plain miss, a shed, an abandoned
// request, a miss that finished under a held answer, and a failed generation. The same sequence also runs with
// writes ON as a control: the five counts are then all non-zero, so the zeros of the static arm cannot be zeros
// of a path that never wrote. The hit's bump and promotion are detached goroutines, so every count is read after
// they have had their chance.

import (
	"context"
	"net/http"
	"testing"
	"time"

	"google.golang.org/grpc/codes"
	"google.golang.org/grpc/status"

	"github.com/hung/thesis/gateway/internal/cache"
	"github.com/hung/thesis/gateway/internal/reuse"
)

func TestWritesOffMakesNoWriteOnAnyExit(t *testing.T) {
	const (
		qTier1   = "Is the Aurora kettle cordless?"
		qTier2   = "Which material is the Aurora kettle body?"
		qMiss    = "Does the Aurora kettle have a filter?"
		qLeader  = "Is the Aurora kettle dishwasher safe?"
		qQueued  = "Does the Aurora kettle have a travel cord?"
		qShed    = "Can the Aurora kettle boil half a litre?"
		qFailing = "How long is the Aurora kettle warranty?"
	)
	for _, row := range []struct {
		name      string
		configID  int
		gate      reuse.Gate
		writesOff bool
	}{
		{"configuration 5, writes off", 5, reuse.GateOn, true},
		{"configuration 3, writes off", 3, reuse.GateOff, true},
		{"configuration 5, writes on (control)", 5, reuse.GateOn, false},
		{"configuration 3, writes on (control)", 3, reuse.GateOff, false},
	} {
		row := row
		t.Run(row.name, func(t *testing.T) {
			hs := newHarness(t, 1, 1)
			hs.h.ConfigID = row.configID
			hs.h.SupportGate = row.gate
			hs.h.WritesOff = row.writesOff
			hs.h.Capacity = 1
			// A dependency map and an epoch source on both rows, so a Register call or a guarded write-back on
			// the static arm would show; main wires them for configuration 5 only.
			fd := &countingDeps{fakeDeps: newFakeDeps()}
			hs.h.Deps, hs.h.Epoch = fd, &fakeEpoch{v: testEpoch}

			// Seeded state: a Tier-1 entry, and a Tier-2 entry that qTier2 reaches at 0.95.
			hs.store.seedTier1(qTier1, kettle.id, cache.Entry{
				Answer: kettle.answer, SourceChunkIDs: kettle.answerSources(), ModelUsed: testModel, EntryID: cache.NewEntryID(),
			})
			seeded := hs.seedHit(kettle, "What is the Aurora kettle's body made of?", 1)
			hs.embedder.learn(qTier2, toward(1, 2, hitCos))
			hs.embedFresh(qMiss, qLeader, qQueued, qShed, qFailing)

			var calls []*call
			ask := func(q string) *call {
				c := hs.ask(t, askReq{question: q, productID: kettle.id})
				calls = append(calls, c)
				return c
			}

			ask(qTier1) // TIER1_HIT
			ask(qTier2) // TIER2_HIT
			ask(qMiss)  // MISS

			// SHED and ABANDONED: one permit, one queue slot. The leader holds the permit, a second request
			// queues, a third finds the queue full and is shed; then the queued one leaves.
			g := hs.holdAnswers()
			leader := hs.start(askReq{question: qLeader, productID: kettle.id})
			waitFor(t, "the leader to hold the permit", func() bool { return hs.h.Admission.InFlight() == 1 })
			ctx, cancel := context.WithCancel(context.Background())
			defer cancel()
			queued := hs.start(askReq{question: qQueued, productID: kettle.id, ctx: ctx})
			waitFor(t, "a request to queue", func() bool { return hs.h.Admission.Queued() == 1 })
			shed := ask(qShed)
			cancel()
			queued.wait(t)
			g.open()
			leader.wait(t)
			calls = append(calls, leader, queued)

			// A failed generation.
			hs.rag.onAnswer(func(context.Context) error { return status.Error(codes.Internal, "the model runner crashed") })
			failing := ask(qFailing)

			if shed.w.Code != http.StatusServiceUnavailable {
				t.Fatalf("the shed request got status %d, want 503", shed.w.Code)
			}
			if failing.w.Code != http.StatusBadGateway {
				t.Fatalf("the failing request got status %d, want 502", failing.w.Code)
			}

			// The detached bump and promotion of the Tier-2 hit: wait for them where they must happen, and give
			// them the same time where they must not.
			if !row.writesOff {
				waitFor(t, "the hit_count bump", func() bool { return hs.store.callCount("BumpHitCount") >= 1 })
				waitFor(t, "the Tier-1 promotion", func() bool { return hs.store.callCount("Put") >= 2 })
			}
			time.Sleep(100 * time.Millisecond)
			recs := hs.recordsOf(t, calls)

			// In the order the calls were added: the three plain ones, the shed one, the leader, the queued one that
			// left, and the failing one.
			wantCache := []string{"TIER1_HIT", "TIER2_HIT", "MISS", "SHED", "MISS", "ABANDONED", "GENERATION_FAILED"}
			wantWrites := "on"
			if row.writesOff {
				wantWrites = "off"
			}
			for i, rec := range recs {
				rec.str("cache", wantCache[i])
				rec.str("cache_writes", wantWrites)
				rec.number("config_id", float64(row.configID))
			}

			// The writes.
			writes := map[string]int{
				"Put":            hs.store.callCount("Put"),
				"PutTier2":       hs.store.callCount("PutTier2"),
				"Touch":          hs.store.callCount("Touch"),
				"TrimToCapacity": hs.store.callCount("TrimToCapacity"),
				"BumpHitCount":   hs.store.callCount("BumpHitCount"),
				"Register":       len(fd.registrations()),
			}
			for name, n := range writes {
				switch {
				case row.writesOff && n != 0:
					t.Errorf("%s was called %d times with writes off, want 0", name, n)
				case !row.writesOff && n == 0:
					t.Errorf("%s was never called with writes on: the control does not show that this path writes", name)
				}
			}
			if row.writesOff {
				if n := len(hs.store.tier1Written()) + len(hs.store.tier2Written()); n != 0 {
					t.Errorf("the fake store holds %d new entries after a write-disabled run, want 0", n)
				}
			}

			// What a write-disabled run still does: it reads, and it generates.
			if n := hs.store.callCount("Get"); n != 7 {
				t.Errorf("Get called %d times, want 7: every request reads Tier 1", n)
			}
			// The plain miss and the leader generate and finish; the failing one generates and fails.
			if n := len(hs.rag.answerCalls()); n != 3 {
				t.Errorf("Answer called %d times, want 3 (the miss, the leader and the failing request)", n)
			}
			recs[0].str("entry_id", recs[0].text("entry_id")) // a Tier-1 hit names the entry it read
			recs[1].str("entry_id", seeded.EntryID)           // and so does a Tier-2 hit
			for _, i := range []int{2, 4} {                   // a miss that wrote nothing names no entry
				if row.writesOff {
					recs[i].str("entry_id", "")
					recs[i].null("entry_sources")
					recs[i].null("write_scope")
				} else {
					recs[i].notNull("write_scope")
				}
				recs[i].boolean("no_answer", false) // the answer is a real one: only the write was skipped
			}
		})
	}
}
