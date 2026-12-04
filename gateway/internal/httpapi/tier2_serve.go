package httpapi

// Three parts of Ask that item 7.0a runs from more than one place: the Tier-2 lookup, the writing of its
// outcome into the evaluation record, and the serving of a Tier-2 hit. They were moved here from handler.go
// with no change in behaviour (item 7.0a, plan step 3.1).

import (
	"context"
	"log"
	"net/http"
	"time"

	"github.com/hung/thesis/gateway/internal/cache"
	"github.com/hung/thesis/gateway/internal/ragclient"
	"github.com/hung/thesis/gateway/internal/telemetry"
)

// lookupTier2 runs the Tier-2 search and the rule of this configuration (config.go).
// none: no search. cache or product: configurations 3 and 3', similarity alone (trySimilarity).
// namespace: configurations 4 and 5, and the zero value: today's cascade (tryTier2).
func (h *Handler) lookupTier2(ctx context.Context, productID string, vec []float32, retrieved *ragclient.RetrieveResult, t *stageTimings) tier2Outcome {
	switch h.searchScope() {
	case SearchNone:
		return tier2Outcome{}
	case SearchCache, SearchProduct:
		return h.trySimilarity(ctx, productID, vec, retrieved, t)
	default:
		return h.tryTier2(ctx, productID, vec, retrieved, t)
	}
}

// tier2View is the part of a Tier-2 outcome that the response also carries.
type tier2View struct {
	Similarity      *float64
	SourceOverlap   *float64
	OverlapDecision *bool
}

// describeTier2 writes a Tier-2 outcome into the record and returns what the response needs.
//
// It CLEARS every Tier-2 field of the record before it fills them, so a request that looks twice (item
// 7.0a) never carries the similarity of a first, refused candidate on a record that describes the second
// lookup. Two fields are not cleared, because each says something about the whole request: Tier2SearchFailed
// (run rule 12 must still void the run if ANY search failed) and InvalidatedEntryID (it names the first
// invalidated entry the request met).
func (h *Handler) describeTier2(rec *telemetry.Record, t2 tier2Outcome, retrieved *ragclient.RetrieveResult) tier2View {
	rec.Similarity, rec.SourceOverlap = nil, nil
	rec.QueryLane = nil
	rec.SharedSimilarity, rec.SharedRefusalCause = nil, nil
	rec.EnteredBand = false
	rec.ReuseRule = ""
	rec.CandidateEntryID, rec.CandidateSources = "", nil
	rec.RefusalCause, rec.SupportLex, rec.SupportNumericOK = nil, nil, nil
	rec.RetrievedChunkIDs, rec.DatasetEpoch = nil, nil

	// The field names the FIRST invalidated entry this request met: Tier 1's wins if it set one.
	if rec.InvalidatedEntryID == "" {
		rec.InvalidatedEntryID = t2.InvalidatedEntryID
	}

	// The similarity travels on any judged candidate, served or refused. The overlap travels on a
	// banded one (sim >= tau), which is a hit unless the support gate then refused it: a SUPPORT or
	// NOT_SCORED request is a MISS that carries an overlap (interfaces.md §A v0.13).
	var view tier2View
	if t2.Found {
		s := t2.Candidate.Similarity
		view.Similarity = &s
	}
	if t2.EnteredBand {
		o := t2.Decision.Overlap
		view.SourceOverlap = &o
		// The counterfactual travels on every banded response. While F-K stands -- theta is not
		// in the served decision -- that is every TIER2_HIT and every support refusal, and
		// overlap_decision: false marks a reuse the containment conjunct would have refused.
		d := t2.Decision.Reuse
		view.OverlapDecision = &d
	}

	rec.Similarity, rec.SourceOverlap = view.Similarity, view.SourceOverlap
	if t2.QueryLane != "" {
		lane := string(t2.QueryLane)
		rec.QueryLane = &lane
	}
	rec.SharedSimilarity = t2.SharedSimilarity
	if t2.SharedCause != "" {
		cause := t2.SharedCause
		rec.SharedRefusalCause = &cause
	}
	rec.EnteredBand = t2.EnteredBand
	rec.Tier2SearchFailed = rec.Tier2SearchFailed || t2.SearchFailed
	rec.ReuseRule = t2.NSDecision.Rule
	h.recordCause(rec, t2, rec.RequestID)
	if retrieved != nil {
		rec.RetrievedChunkIDs = retrieved.ChunkIDs
		epoch := retrieved.DatasetEpoch
		rec.DatasetEpoch = &epoch
	}
	return view
}

// serveTier2Hit answers a request from the Tier-2 candidate the rule served: it fills the record, makes the
// three writes a hit makes, and writes the response. The caller returns afterwards.
func (h *Handler) serveTier2Hit(ctx context.Context, w http.ResponseWriter, req askRequest, rec *telemetry.Record,
	t2 tier2Outcome, view tier2View, timings *stageTimings, start time.Time) {
	modelUsed := modelUsedConstant
	rec.Cache, rec.EntryID = cacheTier2Hit, t2.Candidate.Entry.EntryID
	hitScope := t2.HitScope
	rec.HitScope = &hitScope
	rec.EntrySources = t2.Candidate.Entry.SourceChunkIDs
	rec.SetAnswer(t2.Candidate.Entry.Answer)
	// The three writes a hit makes -- the hit_count bump, the LRU touch and the Tier-1 promotion -- run
	// only while the run writes to the cache (h.writes(), config.go): the static arm makes none.
	if h.writes() {
		// Fire-and-forget, and it must actually BE that. Awaiting it put a Redis round-trip on
		// the hit path -- inside mu_hit, the quantity the S1 turns on -- to update a
		// counter no caller reads. Detached from the request context so the write is not
		// cancelled the moment the response is flushed.
		go func(entryID string) {
			bumpCtx, cancel := context.WithTimeout(context.WithoutCancel(ctx), bumpTimeout)
			defer cancel()
			if err := h.Cache.BumpHitCount(bumpCtx, entryID); err != nil {
				log.Printf("gateway: hit_count bump failed for %s: %v", entryID, err)
			}
		}(t2.Candidate.Entry.EntryID)
		h.touch(ctx, t2.Candidate.Entry.EntryID)

		// Promote into Tier 1: a repeat of THIS query (byte-identical, same product) previously
		// paid Tier-2's cost (embed + search) every single time, because only the MISS path
		// wrote Tier 1 -- a Tier-2 hit never did. Fire-and-forget for the same reason as the
		// hit_count bump above: this must never add a Redis round-trip to the hit path.
		//
		// Every Tier-1 key of an entry is recorded in lru:t1keys:{entry_id}, so eviction and purge find
		// this one. The promotion is written only while t2:{entry_id} exists (interfaces.md §D v0.19).
		go func(entryID, question, productID, answer, modelUsed string, sources []string) {
			putCtx, cancel := context.WithTimeout(context.WithoutCancel(ctx), bumpTimeout)
			defer cancel()
			if err := h.Cache.Put(putCtx, question, productID, cache.Entry{
				Answer:         answer,
				SourceChunkIDs: sources,
				ModelUsed:      modelUsed,
				EntryID:        entryID,
				Promotion:      true,
			}); err != nil {
				log.Printf("gateway: tier-1 promotion failed for %s: %v", entryID, err)
			}
		}(t2.Candidate.Entry.EntryID, req.Question, req.ProductID, t2.Candidate.Entry.Answer, modelUsed, t2.Candidate.Entry.SourceChunkIDs)
	}
	log.Printf("gateway: request_id=%s cache=TIER2_HIT t_tier1=%s t_embed=%s t_search=%s t_overlap=%s",
		rec.RequestID, timings.Tier1, timings.Embed, timings.Search, timings.Overlap)
	writeJSON(w, askResponse{
		Answer:          t2.Candidate.Entry.Answer,
		Cache:           cacheTier2Hit,
		LatencyMs:       time.Since(start).Milliseconds(),
		Similarity:      view.Similarity,
		SourceOverlap:   view.SourceOverlap,
		Sources:         t2.Candidate.Entry.SourceChunkIDs,
		ModelUsed:       &modelUsed,
		RequestID:       rec.RequestID,
		Lane:            string(t2.QueryLane),
		Namespace:       t2.NSDecision.QueryNS, // the shared namespace on a shared hit, else t2.QueryNS
		ReuseRule:       t2.NSDecision.Rule,
		OverlapDecision: view.OverlapDecision,
	})
}
