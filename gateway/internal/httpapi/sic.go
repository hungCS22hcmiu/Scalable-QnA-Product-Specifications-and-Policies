package httpapi

// Semantic in-flight coalescing (item 7.0a, docs/work/2026-12-03-semantic-coalescing/design.md D1, D5).
//
// With SIC on, a Tier-2 miss that is similar to a question whose generation is running waits for that
// generation, WITHOUT a permit, and then runs the normal Tier-2 lookup again. It never copies the leader's
// answer: whether it may be reused is decided by the same rule as any hit, in reuse/.

import (
	"context"
	"time"

	"github.com/hung/thesis/gateway/internal/coalesce"
	"github.com/hung/thesis/gateway/internal/ragclient"
	"github.com/hung/thesis/gateway/internal/reuse"
	"github.com/hung/thesis/gateway/internal/telemetry"
)

// The values of the record's sic_outcome (interfaces.md H v0.43).
const (
	sicReused  = "reused"  // served from the cache after waiting for a similar question
	sicAlone   = "alone"   // the leader ended and left nothing this request could reuse
	sicTimeout = "timeout" // the SIC wait ran out
	sicLeft    = "left"    // the client left while it waited
)

// followEnd is how followSimilar ended.
type followEnd int

const (
	followGenerate followEnd = iota // go on to the generation (the request may hold a place in the list)
	followHit                       // a Tier-2 hit was found after the wait: serve it
	followLeft                      // the client left: record ABANDONED and write nothing
)

// missState is what a Tier-1 miss knows after its embedding, retrieval and first Tier-2 lookup, and what a
// second lookup replaces.
type missState struct {
	vec       []float32
	retrieved *ragclient.RetrieveResult
	t2        tier2Outcome
	view      tier2View
}

// question is the request as the list of running questions sees it. The partition is the lane and the
// namespace of the request's own retrieval, so a lookup that would never reach an entry never waits for it.
func (m *missState) question(key string) coalesce.Question {
	return coalesce.Question{
		Key:       key,
		Partition: string(m.t2.QueryLane) + "|" + m.t2.QueryNS,
		Epoch:     epochOf(m.retrieved),
		Vec:       m.vec,
	}
}

// lookup runs the Tier-2 lookup again and writes its outcome into the record. When the request's context has
// ended it leaves the record and the state alone: a search cut short by the client is not a failed search,
// and must not void a run (interfaces.md H rule 12).
func (m *missState) lookup(ctx context.Context, h *Handler, req askRequest, rec *telemetry.Record, t *stageTimings) {
	t2 := h.lookupTier2(ctx, req.ProductID, m.vec, m.retrieved, t)
	if ctx.Err() != nil {
		return
	}
	m.t2 = t2
	m.view = h.describeTier2(rec, t2, m.retrieved)
}

// sicArm is the record's sic: "on" or "off", from the one field that also steers the behaviour.
func (h *Handler) sicArm() string {
	if h.SIC {
		return "on"
	}
	return "off"
}

// SICName is sicArm for cmd/gateway, which prints it in its start line: main reads the label back from the
// handler, so a value that never reached it shows there. It adds no logic of its own.
func (h *Handler) SICName() string { return h.sicArm() }

// sicApplies is true when the request can wait for a similar question: SIC is on, and the Tier-2 lookup had
// what it needs (a vector, at least one chunk, a namespace) and did not fail. Otherwise the request is a
// normal miss.
func (h *Handler) sicApplies(m *missState) bool {
	return h.SIC && m.vec != nil && m.retrieved != nil && len(m.retrieved.ChunkIDs) > 0 &&
		m.t2.QueryNS != "" && !m.t2.SearchFailed
}

// epochUnchanged is true when the dataset epoch is still the one this request retrieved under. It is false
// when the epoch cannot be read, so nothing is reused.
func (h *Handler) epochUnchanged(retrieved *ragclient.RetrieveResult) bool {
	if h.Epoch == nil || retrieved == nil {
		return false
	}
	now, err := h.Epoch.Current()
	return err == nil && now == retrieved.DatasetEpoch
}

// retrieveAgain retrieves again with the SAME vector (no second embedding) after an edit. It replaces the
// retrieval (nil if it fails) and sets an outcome with the new lane and namespace and no candidate, so the
// record then names the new chunks and epoch and no judged candidate. It runs NO lookup: an edit advances the
// epoch first and purges after (interfaces.md §E), and a lookup between the two could still find the old
// answer.
func (h *Handler) retrieveAgain(ctx context.Context, req askRequest, m *missState, rec *telemetry.Record, t *stageTimings) {
	m.retrieved = h.retrieve(ctx, req, m.vec, rec, t)
	m.t2 = tier2Outcome{}
	if m.retrieved != nil && len(m.retrieved.ChunkIDs) > 0 {
		m.t2.QueryLane = reuse.Classify(m.retrieved.ChunkIDs, h.LaneBand)
		m.t2.QueryNS = reuse.Namespace(m.t2.QueryLane, m.retrieved.ChunkIDs, req.ProductID)
	}
	m.view = h.describeTier2(rec, m.t2, m.retrieved)
}

// waitForSimilar waits for the running question r without a permit. It ends when the leader ends (sicAlone),
// when the deadline passes (sicTimeout; a zero deadline never does) or when the request's own context ends
// (sicLeft). A client that left wins over the others even when they happen at the same moment: Go's select
// would pick one at random.
func waitForSimilar(ctx context.Context, r *coalesce.Running, deadline time.Time) (outcome string, waited time.Duration) {
	start := time.Now()
	var expire <-chan time.Time
	if !deadline.IsZero() {
		timer := time.NewTimer(time.Until(deadline))
		defer timer.Stop()
		expire = timer.C
	}
	select {
	case <-ctx.Done():
	case <-r.Done():
	case <-expire:
	}
	waited = time.Since(start)
	if ctx.Err() != nil {
		return sicLeft, waited
	}
	select {
	case <-r.Done():
		return sicAlone, waited
	default:
		return sicTimeout, waited
	}
}

// followSimilar runs after a Tier-2 miss, before the same-words coalescing and the permit. It returns the
// place this request holds in the list (nil when it never joined; the caller must End it) and how it ended.
//
// One limit (Limits.SICWait) covers all the waits of the request, set at the first one. When it runs out the
// request leads without looking again. If the leader left an answer but this request could not reuse it (a
// fallback, or the support gate refused), it leads without looking too: the same thing would probably
// happen again.
func (h *Handler) followSimilar(ctx context.Context, req askRequest, key string, m *missState,
	rec *telemetry.Record, t *stageTimings) (mine *coalesce.Running, end followEnd) {
	var deadline time.Time // one limit for all the waits, set at the first one
	left := func() (*coalesce.Running, followEnd) { rec.SICOutcome = sicLeft; return nil, followLeft }
	for h.sicApplies(m) {
		q := m.question(key)
		if !deadline.IsZero() && !time.Now().Before(deadline) {
			return h.Similar.Lead(q), followGenerate
		}
		wait, lead := h.Similar.JoinOrLead(q, h.Thresholds.Tau)
		if lead != nil {
			return lead, followGenerate
		}
		if deadline.IsZero() && h.Limits.SICWait > 0 {
			deadline = time.Now().Add(h.Limits.SICWait)
		}
		outcome, waited := waitForSimilar(ctx, wait, deadline) // sicAlone (the leader ended), sicTimeout or sicLeft
		rec.AddSICWait(outcome, waited)
		if outcome == sicLeft {
			return left()
		}
		if !h.epochUnchanged(m.retrieved) {
			h.retrieveAgain(ctx, req, m, rec, t) // and NO lookup: see retrieveAgain
			if ctx.Err() != nil {
				return left()
			}
			continue
		}
		if outcome == sicTimeout || !wait.Answered() {
			continue
		}
		m.lookup(ctx, h, req, rec, t)
		if ctx.Err() != nil {
			return left()
		}
		if m.t2.Served {
			rec.SICOutcome = sicReused
			return nil, followHit
		}
		return h.Similar.Lead(q), followGenerate
	}
	return nil, followGenerate
}
