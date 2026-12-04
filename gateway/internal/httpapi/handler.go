package httpapi

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"log"
	"net/http"
	"strconv"
	"strings"
	"sync/atomic"
	"time"

	"github.com/hung/thesis/gateway/internal/admission"
	"github.com/hung/thesis/gateway/internal/cache"
	"github.com/hung/thesis/gateway/internal/catalog"
	"github.com/hung/thesis/gateway/internal/coalesce"
	"github.com/hung/thesis/gateway/internal/deps"
	"github.com/hung/thesis/gateway/internal/embed"
	"github.com/hung/thesis/gateway/internal/ragclient"
	"github.com/hung/thesis/gateway/internal/reuse"
	"github.com/hung/thesis/gateway/internal/telemetry"
)

// topKServerDefault is deliberately 0, not 5. The proto makes Go the sender of top_k, but Go
// has no config pinned to the frozen chunking, so a literal here would keep sending the old value the day
// the frozen chunking changes -- silently, since both sides would still work. Sending 0 makes the RAG
// service resolve it from rag/src/rag/config.py's TOP_K, leaving exactly one source of truth
// for the frozen value (impact.md lead risk; interfaces.md B: "default 5; pinned per run").
const topKServerDefault = 0

// modelUsedConstant mirrors rag/src/rag/config.py's LLM_MODEL_ID.
//
// It is a Go-side literal rather than a stored field because interfaces.md A defines model_used
// as "Constant (qwen3.5-2b) — retained for forward compatibility with routing (future
// work)", and the D Tier-2 schema has no model_used field to read it from. The alternatives were
// both worse: adding a field to a frozen schema needs an ADR, and fetching the co-written Tier-1
// record on every Tier-2 hit puts an extra Redis round-trip on the path that bounds mu_hit.
//
// The drift risk is real but bounded: routing was rejected, so this changes only if the
// generation model itself changes -- which already requires an ADR that would touch both sides.
const modelUsedConstant = "qwen3.5-2b"

// bumpTimeout bounds the detached hit_count write. Without it a stalled Redis would accumulate
// one goroutine per hit for as long as the stall lasts, which under load is precisely when the
// gateway has the least memory to spare.
const bumpTimeout = 2 * time.Second

// cacheStore is the part of *cache.Store that the request path uses. It exists so the tests can
// drive every exit path of Ask without Redis: RediSearch indexes only DB 0, which the dev cache
// occupies. *cache.Store is the only production implementation.
type cacheStore interface {
	Get(ctx context.Context, query, productID string) (*cache.Entry, bool, error)
	Put(ctx context.Context, query, productID string, e cache.Entry) error
	PutTier2(ctx context.Context, e cache.Tier2Entry, vec []float32) error
	NearestTier2InNamespace(ctx context.Context, vec []float32, namespace string, k int) ([]cache.Candidate, error)
	// NearestTier2 and NearestTier2ForProduct are the searches of configurations 3 and 3' (item 6.0).
	NearestTier2(ctx context.Context, vec []float32, k int) ([]cache.Candidate, error)
	NearestTier2ForProduct(ctx context.Context, vec []float32, productID string, k int) ([]cache.Candidate, error)
	BumpHitCount(ctx context.Context, entryID string) error
	Touch(ctx context.Context, entryID string, nowUnixNano int64) error
	TrimToCapacity(ctx context.Context, capacity int) ([]cache.EvictedEntry, error)
}

var _ cacheStore = (*cache.Store)(nil) // the real store must keep satisfying it

// dependencyMap is the part of *deps.Map that the request path uses (C2, interfaces.md §E): Register
// after a write-back, Invalidated on a hit. An interface so the tests can drive the hit path with a
// fake map and no Redis.
type dependencyMap interface {
	Register(deps.Registration)
	Invalidated(entryID string) bool
}

var _ dependencyMap = (*deps.Map)(nil) // the real map must keep satisfying it

// epochSource is the dataset epoch as the write-back guard reads it (interfaces.md §E, ADR-008).
// *deps.EpochFile is the production implementation; it re-reads its file on every call.
type epochSource interface {
	Current() (uint64, error)
}

var _ epochSource = (*deps.EpochFile)(nil) // the real source must keep satisfying it

// Handler serves POST /ask: cache.Get -> miss -> ragclient.Answer -> cache.Put. Single call
// site, so W16's admission control has exactly one place to insert later
// (docs/architecture.md §2: admission/ must be the sole place a permit is acquired --
// no miss path may bypass it).
//
// The cascade is orchestrated HERE rather than inside cache/ or reuse/. httpapi is the leftmost
// package and may import rightward; putting it here is what keeps reuse/ free of Redis, gRPC and
// HTTP so C1 stays falsifiable in isolation (docs/architecture.md 2).
type Handler struct {
	Cache      cacheStore
	RAG        *ragclient.Client
	Embed      *embed.Client
	Thresholds reuse.Thresholds

	// Admission bounds in-flight generations to the slots the model server serves (one, ADR-003),
	// queues a bounded number behind them, and sheds the rest. It must
	// be the SOLE place a permit is acquired (docs/architecture.md §2), which is why the miss
	// path has exactly one call site.
	Admission *admission.Pool

	// Generations collapses concurrent duplicate misses onto one execution. Keyed per handler,
	// not global, so a test can observe one handler's coalescing in isolation.
	Generations coalesce.Group[*generation]

	// Eval is the per-request evaluation log (interfaces.md H). A nil Logger is valid and does
	// nothing, which is what `make dev` runs with -- a functional run writes no measurement.
	Eval     *telemetry.Logger
	RunID    string
	Mutation string

	// ConfigID is the configuration (1 to 5, item 6.0): it labels the record AND chooses the served path
	// (config.go). Zero, the value of a struct literal, is configuration 4's path with the label 0, so
	// every test that predates item 6.0 runs as before. Set once, in main, from configFromEnv.
	ConfigID int

	// ProductBaseline selects configuration 3' (ADR-034) when ConfigID is 3: the Tier-2 search is
	// restricted to the request's product_id instead of the whole cache. The ZERO VALUE IS FALSE, which is
	// today's path (and configuration 3 when ConfigID is 3). Ignored for every other ConfigID.
	ProductBaseline bool

	// WritesOff is the static-cache arm (ADR-034, item 6.5): true makes every exit path write nothing to the
	// cache, so a run does not change the cache it reads. The ZERO VALUE IS FALSE, which is today's path.
	// The record's cache_writes says "off". Configuration 1 writes nothing whatever this says (config.go).
	WritesOff bool

	// SupportGate is the support gate's arm (item 2.4, interfaces.md H v0.14): GateOn runs the gate,
	// GateOff is the ablation arm. The ZERO VALUE IS GateOn, on purpose: this struct is built as a
	// literal by the test harness and the field is never set there, so a zero value that meant "off"
	// would ablate the gate in all of it. ONE field feeds both the Judge call (cascade.go) and the
	// record's support_gate key (Ask), so the behaviour and its label cannot come from two places
	// (design.md F2). It is set once, in main, before the server listens, and never changed.
	SupportGate reuse.Gate

	// Capacity is the bounded cache's size in ENTRIES, round(0.25 * K) per the capacity ratio. Zero means
	// unbounded, which is a valid thing to measure but never a thing to measure by accident --
	// main.go logs which one is in force at startup.
	Capacity int

	// LaneBand is the lane selector, widened from one sigma to two bounds so stratum D has a lane.
	// It is one of ADR-016's two pinned bands, checked at start by main's bandFromEnv: the closed band
	// (Lo == Hi, the default) is the MIXED-off arm and reproduces the original two-lane rule exactly,
	// and [0.20, 0.60) is the MIXED-on arm. It is the single source for both lane decisions (Classify,
	// for the query and for the write-back) and the record's mixed_lane label (LaneBand.Arm()).
	LaneBand reuse.LaneBand

	// Deps is the dependency map (C2). A nil Deps disables both the registration and the hit-path check,
	// so a Handler built as a struct literal (every test that predates item 4.1) behaves as it did.
	// cmd/gateway sets it in configuration 5 only (ADR-036): configurations 1 to 4 register nothing and
	// skip the tombstone check, on purpose, so (3, on) keeps its stale answers as a plain cache would.
	// In configuration 5 a gateway without a map would register nothing, silently, and no purge could
	// then reach its entries (done condition 12 reads main.go for it).
	Deps dependencyMap

	// Epoch is the dataset epoch the write-back guard reads (item 4.2, interfaces.md §E). Nil turns the
	// guard off, so a Handler built as a struct literal (every test that predates item 4.2) writes back
	// as before. cmd/gateway sets it in configuration 5 only (ADR-036). In configuration 5 a gateway
	// without a source would never discard, and writeback_discarded would then stay false, which reads
	// as "no race happened" (done condition 9 reads main.go for it).
	Epoch epochSource

	// Invalidator serves POST /invalidate (item 4.4, interfaces.md §E). It is a separate field from Deps
	// so that dependencyMap stays as it is and every fake that predates item 4.4 still compiles. Nil
	// makes the endpoint answer 503; cmd/gateway sets it in configuration 5 only (ADR-036).
	Invalidator invalidator

	// ScopeOn is the scope arm (item 6.0a, ADR-030): true runs the second, shared search for a POLICY
	// request and writes a neutral POLICY answer once for all products of its category. The ZERO VALUE IS
	// OFF, so a Handler built as a struct literal (every test that predates the arm) runs today's single
	// search and writes "{policy_doc}@{product_id}". It is set once, in main, and one field feeds both the
	// behaviour and the record's scope_arm label (Ask), as SupportGate does.
	ScopeOn bool

	// DocMeta is `docmeta:{doc_id}` for every document, loaded once at start (cache.LoadDocMeta, converted
	// in main) and read-only afterwards. Nil with the arm off.
	DocMeta map[string]reuse.DocMeta

	// Catalog backs GET /products for the demo UI. Nil is valid and yields an empty list --
	// the gateway must start and serve /ask whether or not a corpus index exists.
	Catalog *catalog.Catalog

	// Limits are the time limits of item 7.0a (limits.go): embedding, retrieval, one generation, and a SIC
	// follower's waits. Zero means no limit, so a Handler built as a struct literal runs today's path. Set
	// once, in main, from limitsFromEnv.
	Limits Limits

	// SIC is semantic in-flight coalescing's arm (item 7.0a, sic.go): true makes a Tier-2 miss that is similar
	// to a question already being generated wait for it, then look in the cache again. The ZERO VALUE IS
	// OFF, which is today's path. One field feeds both the behaviour and the record's sic label (Ask). Set
	// once, in main, from sicFromEnv, which refuses it outside configuration 5.
	SIC bool

	// Similar is the list of running questions SIC waits on. Its zero value is ready to use.
	Similar coalesce.Similar

	// Counters back GET /stats for the demo's required counters sidebar. In-memory and
	// process-local; the measurement channel is the evaluation log, never this.
	Counters Counters

	// notScoredLogged keeps the NOT_SCORED alarm to one line per process. A stale RAG server answers
	// every request the same way, and a line per request would bury the one that matters. Its zero
	// value is ready to use, so a Handler built as a struct literal still works.
	notScoredLogged atomic.Bool
}

func NewHandler(c cacheStore, r *ragclient.Client, e *embed.Client, t reuse.Thresholds, band reuse.LaneBand, pool *admission.Pool) *Handler {
	return &Handler{Cache: c, RAG: r, Embed: e, Thresholds: t, LaneBand: band, Admission: pool}
}

// generation is the shared result of one miss: everything a coalesced follower needs to answer
// without generating. It carries the entry identity too, so every request that shared a
// generation reports the same entry_id in the evaluation log -- which is what lets "generations
// avoided by coalescing" be counted separately from cache hits.
type generation struct {
	Text           string
	SourceChunkIDs []string
	ModelUsed      string
	EntryID        string
	Lane           reuse.Lane
	Namespace      string

	// Discarded marks a generation whose write-back the epoch guard refused: nothing was written to
	// either tier or the dependency map, so there is no entry. Every request that shared the
	// generation then reports entry_id "" (interfaces.md §H).
	Discarded bool

	// NoAnswer marks a generation whose answer is the service's fixed fallback sentence (the model wrote
	// NO_ANSWER). Nothing was written, for the same reason as Discarded and by the same shape: no entry,
	// entry_id "". WriteScope is the scope of the entry a normal generation wrote ("product" or "shared").
	NoAnswer   bool
	WriteScope string

	// NoWrite marks a generation that wrote nothing because the run does not write to the cache
	// (Handler.writes() is false: configuration 1, or the static arm). Same shape as NoAnswer: no entry
	// exists, so every request that shared the generation reports entry_id "" and no entry_sources.
	// Unlike NoAnswer it leaves no_answer false: the answer is a real one.
	NoWrite bool
}

// retryAfterSeconds is the frozen Retry-After of interfaces.md A's shed response.
const retryAfterSeconds = 2

// shedResponse is interfaces.md A's 503 body, verbatim. The field names are the contract; a
// load generator counts graceful degradation by matching on them.
type shedResponse struct {
	Error     string `json:"error"`
	Reason    string `json:"reason"`
	RequestID string `json:"request_id"`
}

// maxAskBody is the most bytes /ask reads from a request body: 8,192, about 34 times the longest body the
// frozen v1 workload sends (242 bytes). A larger body is refused with 413 before any record exists
// (interfaces.md §A v0.36).
const maxAskBody = 8 << 10

// decodeAsk reads the /ask body through a size limit and decodes it. A body over maxAskBody, however it
// shows itself, returns a *http.MaxBytesError, so one errors.As in the caller covers every size case. The
// order is: the declared length first, before a byte is read; then the JSON object; then the rest of the
// body through the same reader. Decode stops at the end of the first JSON value, so without the last read a
// small object followed by a large padding would never touch the limit. Data after the object that fits under
// the limit is still ignored, as before.
func decodeAsk(w http.ResponseWriter, r *http.Request) (askRequest, error) {
	var req askRequest
	if r.ContentLength > maxAskBody {
		return req, &http.MaxBytesError{Limit: maxAskBody}
	}
	mb := http.MaxBytesReader(w, r.Body, maxAskBody)
	if err := json.NewDecoder(mb).Decode(&req); err != nil {
		return req, err
	}
	if _, err := io.Copy(io.Discard, mb); err != nil {
		return req, err
	}
	return req, nil
}

func (h *Handler) Ask(w http.ResponseWriter, r *http.Request) {
	start := time.Now()

	if r.Method != http.MethodPost {
		http.Error(w, "method not allowed", http.StatusMethodNotAllowed)
		return
	}

	req, decodeErr := decodeAsk(w, r)
	var tooLarge *http.MaxBytesError
	if errors.As(decodeErr, &tooLarge) {
		http.Error(w, "request too large: the body is over 8192 bytes", http.StatusRequestEntityTooLarge)
		return
	}
	if decodeErr != nil || req.Question == "" {
		http.Error(w, "invalid request: expected {\"question\": \"...\", \"product_id\": \"...\"}", http.StatusBadRequest)
		return
	}
	// ADR-025: every request names its product. Refused here, on the malformed-request path and
	// before any record exists, so no new outcome enters the evaluation log (§H). Only an empty or
	// blank id is refused: whether the id names a real product is not checked, because that needs
	// the corpus on this path, and catalog/ is deliberately off it.
	if strings.TrimSpace(req.ProductID) == "" {
		http.Error(w, "invalid request: product_id is required", http.StatusBadRequest)
		return
	}

	requestID := cache.NewEntryID()
	ctx := r.Context()
	var timings stageTimings

	// interfaces.md H: exactly one record per request, on EVERY exit path -- hit, miss, shed and
	// abandonment alike. A deferred emit is what guarantees "every", because a return added later
	// cannot forget it.
	normalized := cache.Normalize(req.Question)
	// The Tier-1 key includes product_id (ADR-018; see cache.Key). Computed ONCE and reused everywhere below, so the formula cannot drift between
	// the eval-log record, the Tier-1 lookup, the coalescing key and Tier-2's t1_key -- a
	// four-way duplication this replaces (approvals.md).
	t1Key := cache.Key(normalized, req.ProductID)
	rec := telemetry.Record{
		RequestID: requestID, RunID: h.RunID, ConfigID: h.ConfigID, Mutation: h.Mutation,
		// Both arms are set HERE, in the literal, with config_id and mutation: every exit below emits this
		// record, so the Tier-1 lookup error, TIER1_HIT, SHED, ABANDONED and GENERATION_FAILED all carry
		// them. Set later, a Tier-1 record would carry "" and read as a different era of log (H, v0.14,
		// v0.16). mixed_lane comes from h.LaneBand, the same field Classify reads, so label and behaviour
		// cannot come from two places (ADR-016, item 4.5).
		SupportGate: h.SupportGate.String(),
		MixedLane:   h.LaneBand.Arm(),
		ScopeArm:    h.scopeArm(),
		SIC:         h.sicArm(),
		// search_scope and cache_writes come from the same helpers that choose the path (config.go), so
		// the label and the behaviour cannot come from two places (item 6.0, ADR-036).
		SearchScope:     string(h.searchScope()),
		CacheWrites:     h.cacheWrites(),
		TS:              start.UTC().Format(time.RFC3339Nano),
		QueryRaw:        req.Question,
		QueryNormalized: normalized,
		T1Key:           t1Key,
		ProductID:       req.ProductID,
		Stratum:         stratumHeader(r),
	}
	var pastTier1 bool
	defer func() {
		rec.TotalMS = durMS(time.Since(start))
		rec.Tier1MS = durMS(timings.Tier1)
		if pastTier1 {
			// Null where the stage did not run (interfaces.md H). A stage that ran cannot take
			// exactly zero, so zero is an unambiguous "absent" here.
			rec.EmbedMS, rec.SearchMS, rec.OverlapMS =
				msPtr(timings.Embed), msPtr(timings.Search), msPtr(timings.Overlap)
		}
		h.Eval.Log(rec)
		// One bump per request, at the one point every path reaches. Driven off rec so the
		// counters and the evaluation log can never disagree about what happened.
		h.Counters.record(rec.Cache, rec.Coalesced)
	}()

	// --- Tier 1: exact match. No vectors, no judgement, just sha256 equality. ---
	// Configuration 1 (no cache) never reads it; every other configuration does (config.go).
	var (
		entry *cache.Entry
		hit   bool
	)
	if h.readsTier1() {
		t1Start := time.Now()
		var err error
		entry, hit, err = h.Cache.Get(ctx, req.Question, req.ProductID)
		timings.Tier1 = time.Since(t1Start)
		if err != nil {
			http.Error(w, "cache lookup failed: "+err.Error(), http.StatusInternalServerError)
			return
		}
	}
	// C2's hit-path check, AFTER the Redis read: the dependency map swaps its tombstones in before it
	// deletes anything, so a read that could still see a purged entry also sees its tombstone here.
	// The request then goes on as a Tier-1 miss, and the record names the entry it refused.
	if hit && h.Deps != nil && h.Deps.Invalidated(entry.EntryID) {
		rec.InvalidatedEntryID = entry.EntryID
		hit = false
	}
	if hit {
		modelUsed := entry.ModelUsed
		rec.Cache, rec.EntryID = cacheTier1Hit, entry.EntryID
		rec.EntrySources = entry.SourceChunkIDs
		rec.SetAnswer(entry.Answer)
		if h.writes() { // an LRU access is a write: the static arm makes none
			h.touch(ctx, entry.EntryID)
		}
		log.Printf("gateway: request_id=%s cache=TIER1_HIT t_tier1=%s", requestID, timings.Tier1)
		writeJSON(w, askResponse{
			Answer:        entry.Answer,
			Cache:         cacheTier1Hit,
			LatencyMs:     time.Since(start).Milliseconds(),
			Similarity:    nil,
			SourceOverlap: nil,
			Sources:       entry.SourceChunkIDs,
			ModelUsed:     &modelUsed,
			RequestID:     requestID,
		})
		return
	}

	pastTier1 = true

	// --- Embed, THEN retrieve (ADR-037). Retrieval takes the vector as input, so the RAG service
	// embeds nothing: every Tier-1 miss makes exactly one embedding call, the gateway's. The two
	// used to run in parallel, but the embedding runner serves one slot, so the second call only
	// waited behind the first inside Ollama, and the service then embedded the query again for each
	// of its up-to-three searches. Serial sends less work instead of the same work in parallel.
	//
	// So t_embed_ms and t_overlap_ms no longer overlap in wall-clock, and t_overlap_ms holds no
	// embedding in configurations 3-5 (interfaces.md H, v0.41).
	//
	// Retrieval is speculative -- it runs even for a request that will find no candidate above tau --
	// and its chunk ids are handed to Answer, so a miss does not retrieve a second time.
	var (
		vec       []float32
		retrieved *ragclient.RetrieveResult
	)
	// Configurations 1 and 2 never search Tier 2, so they never embed (h.embeds(), config.go); they
	// send no vector, and the service embeds once itself. Retrieval runs in every configuration,
	// because the generation that follows a miss is handed these chunks.
	if h.embeds() {
		vec = h.embedQuestion(ctx, req, &rec, &timings)
	}
	retrieved = h.retrieve(ctx, req, vec, &rec, &timings)

	// --- Tier 2: nearest neighbour, then the rule of this configuration (config.go). ---
	// The lookup, the record's Tier-2 fields and the hit itself live in tier2_serve.go, because item 7.0a
	// runs them from more than one place.
	t2 := h.lookupTier2(ctx, req.ProductID, vec, retrieved, &timings)
	view := h.describeTier2(&rec, t2, retrieved)

	// The lane rule AND the support gate decide (the gate only while h.SupportGate is GateOn), through
	// the one cause: serve only on NONE (reuse.Judgement.Served), never on "no arm refused", which would
	// serve a stale server.
	// Containment is computed but not consulted -- it is the baseline being measured against.
	if t2.Served {
		h.serveTier2Hit(ctx, w, req, &rec, t2, view, &timings, start)
		return
	}

	// --- Semantic in-flight coalescing (item 7.0a, sic.go). With SIC on, a miss that is similar to a
	// question whose generation is running waits for it WITHOUT a permit, then looks in the cache again.
	// The state it may change (a second retrieval after an edit, a second lookup) lives in m; everything
	// below reads the chunks and the epoch from m, AFTER the wait. ---
	m := &missState{vec: vec, retrieved: retrieved, t2: t2, view: view}
	var mine *coalesce.Running // this request's place in the list of running questions, nil if it has none
	if h.SIC {
		var end followEnd
		mine, end = h.followSimilar(ctx, req, t1Key, m, &rec, &timings)
		// A panic must not leave a question in the list: every similar request would wait for it. End does
		// nothing the second time, so the normal End after the generation below is not undone by this.
		defer func() { h.Similar.End(mine, false) }()
		switch end {
		case followLeft:
			// The client left while it waited. Nothing is written, as for a client that left while generating.
			rec.Cache = cacheAbandoned
			log.Printf("gateway: request_id=%s abandoned while waiting for a similar question", requestID)
			return
		case followHit:
			h.serveTier2Hit(ctx, w, req, &rec, m.t2, m.view, &timings, start)
			return
		}
		retrieved, view = m.retrieved, m.view
	}

	// --- Miss: generate under a permit, coalesced, then write BOTH tiers from one identity. ---
	//
	// The nesting is load-bearing: COALESCING WRAPS THE PERMIT, never the other way round. N
	// identical questions arriving together must consume ONE permit and cause ONE generation. If
	// admission sat outside, N permits would be spent to produce one answer -- the opposite of
	// governing the envelope, and it would also make the no-cache baseline's generation count a
	// function of the load generator's concurrency instead of the workload's redundancy.
	//
	// product_id is INSIDE t1Key itself (ADR-018, cache.Key), so reusing it here
	// needs no separate suffix: two requests with the same question text but different
	// product_id already hash to different keys, and collapsing them would partition one
	// caller's answer under the other's product.
	coalesceKey := t1Key

	var retrievedIDs []string
	if retrieved != nil {
		retrievedIDs = retrieved.ChunkIDs
	}

	var permitWait *time.Duration
	var queueDepth *int
	var generateMS *float64
	generate := func() (*generation, error) {
		permit, err := h.Admission.Acquire(ctx)
		if err != nil {
			return nil, markLeft(ctx, err)
		}
		defer permit.Release()
		permitWait, queueDepth = &permit.Waited, &permit.QueueDepth
		rec.PermitWaitMS, rec.PermitQueue = msPtr(permit.Waited), permit.QueueDepth

		genStart := time.Now()
		// Hand the service the chunks already retrieved above, so it does not retrieve a second
		// time. retrievedIDs is nil when retrieval failed, in which case the service
		// falls back to retrieving for itself rather than generating over nothing.
		answerCtx, cancelAnswer := withLimit(ctx, h.Limits.Answer)
		result, err := h.RAG.AnswerWithVector(answerCtx, req.Question, vec, topKServerDefault, retrievedIDs, req.ProductID)
		cancelAnswer()
		generateMS = msPtr(time.Since(genStart))
		if err != nil {
			// The answer's own time limit (limits.go). It wraps no context error, so it is a 502 for the
			// leader and for every request that shared the run, and never a client that left.
			if limitRanOut(ctx, answerCtx, h.Limits.Answer, err) {
				return nil, fmt.Errorf("%w (%s): %v", errAnswerLimit, h.Limits.Answer, err)
			}
			return nil, markLeft(ctx, err)
		}

		// The entry is partitioned by ITS OWN grounding, not by the incoming query's. Those
		// differ: the query's lane came from retrieve(q) in the cascade, this one comes from the
		// chunks the answer was actually generated over. Using the query's would let a request
		// that never entered the band write an entry with no partition at all.
		writeLane := reuse.Classify(result.SourceChunkIDs, h.LaneBand)
		writeNS := reuse.Namespace(writeLane, result.SourceChunkIDs, req.ProductID)

		// A fallback answer (the model wrote NO_ANSWER) is served and never stored (item 6.0a, ADR-029).
		// This return is BEFORE the epoch check and before an entry id exists: no Put, PutTier2, Register,
		// touch or TrimToCapacity runs, so no Tier-1 key, no Tier-2 record and no dep:* member can name
		// it. Cached, "no detail" would be served to a later question that does have an answer.
		if result.NoAnswer {
			return &generation{
				Text:           result.Text,
				SourceChunkIDs: result.SourceChunkIDs,
				ModelUsed:      result.ModelUsed,
				Lane:           writeLane,
				Namespace:      writeNS,
				NoAnswer:       true,
			}, nil
		}

		// A run that does not write to the cache (configuration 1, or the static arm) serves the answer and
		// stores nothing (item 6.0, ADR-036). Same shape and same place as the NoAnswer return: BEFORE the
		// epoch check and before an entry id exists, so no Put, PutTier2, Register, touch or TrimToCapacity
		// runs and no epoch is read. no_answer stays false: the answer is a real one.
		if !h.writes() {
			return &generation{
				Text:           result.Text,
				SourceChunkIDs: result.SourceChunkIDs,
				ModelUsed:      result.ModelUsed,
				Lane:           writeLane,
				Namespace:      writeNS,
				NoWrite:        true,
			}, nil
		}

		// entry_id is minted here, not inside Put, so both tiers carry the SAME id. Divergence
		// would break the Phase-2 purge, which finds t2 by entry_id and t1 through its t1_key.
		// t1Key is the OUTER, hoisted key (closure capture) -- the same one used for the Tier-1
		// lookup above, so Tier-2's t1_key can never drift from what Tier-1 actually wrote under.
		entryID := cache.NewEntryID()

		// The epoch guard (item 4.2, interfaces.md §E): any difference between the epoch Answer read
		// the chunk texts under and the epoch now discards the write-back, and so does a failed read.
		// A generation that started before an edit and finished after its purge would otherwise write
		// the old answer back with no trace. The compare is against ANSWER's epoch, because Answer
		// read the texts the answer was made from. Nothing below runs on this path: no Put, PutTier2,
		// Register, touch or TrimToCapacity. The client still gets the answer.
		if h.Epoch != nil {
			now, eerr := h.Epoch.Current()
			if eerr != nil || now != result.DatasetEpoch {
				// The leader's own record: this closure never runs for a coalesced follower, so only
				// the leader carries the flag and a discard is counted once.
				rec.WritebackDisc = true
				if eerr != nil {
					log.Printf("gateway: request_id=%s write-back discarded: epoch read failed: %v", requestID, eerr)
				} else {
					log.Printf("gateway: request_id=%s write-back discarded: answer epoch %d, current epoch %d",
						requestID, result.DatasetEpoch, now)
				}
				return &generation{
					Text:           result.Text,
					SourceChunkIDs: result.SourceChunkIDs,
					ModelUsed:      result.ModelUsed,
					Lane:           writeLane,
					Namespace:      writeNS,
					Discarded:      true,
				}, nil
			}
		}

		// The scope arm's write side (item 6.0a, ADR-030). With the arm on, a POLICY answer that names
		// nothing of its product is stored ONCE for every product of its category: in the policy document's
		// own namespace, keyed by the projected question vector. Every other answer is stored as ADR-024
		// says. With the arm off this block does nothing: the scope stays "product", the key is the raw
		// vector and the namespace is "{policy_doc}@{product_id}". The test reads the ANSWER, never the
		// question, and the same Project and SharedNamespace serve the read side (sharedCandidate).
		writeScope := reuse.ScopeProduct
		tier2Key := vec
		if h.ScopeOn && vec != nil {
			policyDoc := reuse.Namespace(reuse.LanePolicy, result.SourceChunkIDs, "")
			policy, hasPolicy := h.DocMeta[policyDoc]
			product := h.DocMeta[req.ProductID]
			if reuse.DecideScope(writeLane, result.Text, product, policy, hasPolicy) == reuse.ScopeShared {
				if projected := reuse.Project(vec, product.TitleVec); projected != nil {
					writeScope, tier2Key = reuse.ScopeShared, projected
					writeNS = reuse.SharedNamespace(policyDoc)
				}
			}
		}

		// A failed write-back must NOT fail the request. The generation already succeeded, and it
		// is the most expensive resource in the system -- discarding it because a cache write
		// failed spends it for nothing, which is backwards on this thesis's own premise. It also
		// produces a served-request outcome that is none of TIER1_HIT | TIER2_HIT | MISS
		// | 503-shed, the only categories the evaluation's goodput/shed split accounts
		// for, so a nonzero rate of it would leak out of both the goodput numerator and the shed
		// denominator. Serve the answer, count it as the MISS it was, and surface the failure on
		// its own channel.
		if err := h.Cache.Put(ctx, req.Question, req.ProductID, cache.Entry{
			Answer:         result.Text,
			SourceChunkIDs: result.SourceChunkIDs,
			ModelUsed:      result.ModelUsed,
			EntryID:        entryID,
		}); err != nil {
			log.Printf("gateway: tier-1 write-back failed for request_id=%s: %v", requestID, err)
		}

		if vec != nil {
			if err := h.Cache.PutTier2(ctx, cache.Tier2Entry{
				EntryID:        entryID,
				QueryText:      req.Question,
				Answer:         result.Text,
				SourceChunkIDs: result.SourceChunkIDs,
				T1Key:          t1Key,
				Namespace:      writeNS,
				Lane:           string(writeLane),
				ProductID:      req.ProductID, // configuration 3's search key (item 6.0)
				Scope:          string(writeScope),
				// Stored with the entry. The guard above compares it at write-back; the field cannot
				// be reconstructed after the fact (interfaces.md E).
				DatasetEpoch: result.DatasetEpoch,
			}, tier2Key); err != nil {
				log.Printf("gateway: tier-2 write-back failed for request_id=%s: %v", requestID, err)
			}
		}

		// Register the entry's dependencies, WHATEVER the two writes above returned: a failed Tier-2 write
		// can leave the Tier-1 copy in Redis, and an entry with no dependency record survives every purge
		// (interfaces.md §E). Register takes no context, on purpose: this closure runs in the coalesced
		// generation, and a client that left cancels ctx. A registration that gave up on a cancelled
		// context would leave the entry unpurgeable, with no error (design.md §3, failure mode 1).
		if h.Deps != nil {
			h.Deps.Register(deps.Registration{
				EntryID:      entryID,
				Sources:      result.SourceChunkIDs,
				T1Key:        t1Key,
				DatasetEpoch: result.DatasetEpoch,
			})
		}

		// Record the access and enforce capacity. Both are off the answer's critical path in the
		// sense that matters -- a failure costs hit rate or a slightly oversized cache, never a
		// served request, for the same reason the write-back itself does not fail one.
		h.touch(ctx, entryID)
		if evicted, err := h.Cache.TrimToCapacity(ctx, h.Capacity); err != nil {
			log.Printf("gateway: eviction failed for request_id=%s: %v", requestID, err)
		} else if len(evicted) > 0 {
			log.Printf("gateway: request_id=%s evicted %d entr(y|ies) to hold capacity=%d",
				requestID, len(evicted), h.Capacity)
		}

		return &generation{
			Text:           result.Text,
			SourceChunkIDs: result.SourceChunkIDs,
			ModelUsed:      result.ModelUsed,
			EntryID:        entryID,
			Lane:           writeLane,
			Namespace:      writeNS,
			WriteScope:     string(writeScope),
		}, nil
	}

	// The same words share one run, but only with a run that read text at least as new as this request's
	// retrieval (DoAt). When the leader's client left, its error carries errLeaderLeft; a request whose
	// own client is still there then calls DoAt again, and the first caller of the next round leads while
	// the others share (finding F-D). Every round removes one client that left, so the loop ends. A shed,
	// an LLM failure and a time limit carry no such mark and are shared, as before.
	var (
		gen    *generation
		err    error
		shared bool
	)
	for {
		gen, err, shared = h.Generations.DoAt(coalesceKey, epochOf(retrieved), generate)
		if !(shared && errors.Is(err, errLeaderLeft) && ctx.Err() == nil) {
			break
		}
	}

	// The list is left HERE, after the write-back inside the generation: a follower that wakes must find the
	// saved answer (done condition 6). answered is whether the leader left one.
	h.Similar.End(mine, err == nil)
	if errors.Is(err, errAnswerLimit) {
		rec.AddTimeout("answer")
	}

	// t_generate_ms (interfaces.md §H v0.12, ADR-006): non-null iff THIS request's own Answer call was
	// attempted, successful or not. It is copied here, BEFORE the outcome switch, so that every outcome
	// inherits it and a case added later cannot forget it. generateMS is set only by this request's own
	// closure after Answer returns, so it stays nil, with no special case, for a SHED, for a client that
	// left while queued (both return from Acquire before genStart), and for every coalesced follower
	// (its closure never runs). It is deliberately NOT written inside the closure: that would change what
	// a leader that panics is logged with.
	rec.GenerateMS = generateMS

	switch {
	case errors.Is(err, admission.ErrShed):
		// The frozen shed contract (interfaces.md A). Counted by the scalability eval as a
		// graceful-degradation event, NEVER as an error.
		w.Header().Set("Retry-After", strconv.Itoa(retryAfterSeconds))
		w.Header().Set("Content-Type", "application/json")
		w.WriteHeader(http.StatusServiceUnavailable)
		_ = json.NewEncoder(w).Encode(shedResponse{
			Error:     "busy",
			Reason:    "generation_pool_saturated",
			RequestID: requestID,
		})
		rec.Shed, rec.Cache = true, cacheShed
		rec.PermitQueue = h.Admission.Queued()
		log.Printf("gateway: request_id=%s cache=SHED in_flight=%d queued=%d",
			requestID, h.Admission.InFlight(), h.Admission.Queued())
		return
	case errors.Is(err, context.Canceled), errors.Is(err, context.DeadlineExceeded),
		err != nil && ctx.Err() != nil:
		// The client left. Under a load generator that is a timeout, and it counts against S2: it
		// is not client behaviour to exclude. Nothing is written, because a body to a dead
		// connection would only muddy the counts. A shed is above this case and an upstream error
		// with a live client is below it.
		//
		// The last condition is why a client that left while Answer was in flight lands here:
		// grpc-go reports a cancelled call as a *status.Error, which errors.Is does not match.
		// ctx is THIS request's own context (r.Context(), set at the top of Ask). It is read here,
		// after Do returns, and never inside the Do closure: the closure runs under the leader's
		// context, and reading that would hand a coalesced follower the leader's cancellation
		// (F-D). It is also never replaced by the status code, because rag.server can raise
		// CANCELED and DEADLINE_EXCEEDED itself with the client still connected.
		//
		// This relies on the request context being cancelled only by the client. main.go sets no
		// server timeout and no BaseContext. A future server-side deadline would be filed here as a
		// client leaving; context.Cause is the tool if that ever stops holding.
		rec.Cache = cacheAbandoned
		log.Printf("gateway: request_id=%s abandoned while generating: %v", requestID, err)
		return
	case err != nil:
		rec.Cache = cacheGenFailed
		http.Error(w, "generation failed: "+err.Error(), http.StatusBadGateway)
		return
	}

	result := gen
	rec.Cache, rec.EntryID = cacheMiss, gen.EntryID
	rec.EntrySources = gen.SourceChunkIDs
	if gen.Discarded || gen.NoAnswer || gen.NoWrite {
		// interfaces.md H: no entry was written, so the record names none -- for the leader and for
		// every follower that shared the discarded (fallback, or write-disabled) generation. The response
		// below still lists the answer's sources; only the record changes.
		rec.EntryID, rec.EntrySources = "", nil
	}
	rec.NoAnswer = gen.NoAnswer
	if gen.EntryID != "" {
		writeScope := gen.WriteScope
		rec.WriteScope = &writeScope
	}
	rec.SetAnswer(gen.Text)
	rec.Coalesced = shared
	_, _ = permitWait, queueDepth

	modelUsed := result.ModelUsed
	writeLane, writeNS := result.Lane, result.Namespace
	log.Printf("gateway: request_id=%s cache=MISS t_tier1=%s t_embed=%s t_search=%s t_overlap=%s",
		requestID, timings.Tier1, timings.Embed, timings.Search, timings.Overlap)
	writeJSON(w, askResponse{
		Answer:          result.Text,
		Cache:           cacheMiss,
		LatencyMs:       time.Since(start).Milliseconds(),
		Similarity:      view.Similarity,
		SourceOverlap:   view.SourceOverlap,
		Sources:         result.SourceChunkIDs,
		ModelUsed:       &modelUsed,
		RequestID:       requestID,
		Lane:            string(writeLane),
		Namespace:       writeNS,
		OverlapDecision: view.OverlapDecision,
	})
}

// embedQuestion embeds the question under its time limit. A failure, a limit that ran out included, returns
// nil: the request degrades to a MISS and retrieves by text. The time is ADDED to the stage timing, so a
// second call would not overwrite the first.
func (h *Handler) embedQuestion(ctx context.Context, req askRequest, rec *telemetry.Record, t *stageTimings) []float32 {
	start := time.Now()
	limited, cancel := withLimit(ctx, h.Limits.Embed)
	v, err := h.Embed.Query(limited, req.Question)
	cancel()
	t.Embed += time.Since(start)
	if err != nil {
		if limitRanOut(ctx, limited, h.Limits.Embed, err) {
			rec.AddTimeout("embed")
		}
		// Degrade to MISS rather than fail. A Tier-2 outage should cost hit rate, not
		// availability, and a 500 here is an outcome that fits none of the categories
		// the evaluation counts. vec stays nil, so Retrieve below goes by text.
		log.Printf("gateway: request_id=%s embed failed, degrading to MISS; retrieving by text: %v", rec.RequestID, err)
		return nil
	}
	return v
}

// retrieve runs the retrieval under its time limit. A failure, a limit that ran out included, returns nil:
// the request degrades to a MISS. The time is added to the stage timing.
func (h *Handler) retrieve(ctx context.Context, req askRequest, vec []float32, rec *telemetry.Record, t *stageTimings) *ragclient.RetrieveResult {
	start := time.Now()
	limited, cancel := withLimit(ctx, h.Limits.Retrieve)
	got, err := h.RAG.RetrieveWithVector(limited, req.Question, vec, topKServerDefault, req.ProductID)
	cancel()
	t.Overlap += time.Since(start)
	if err != nil {
		if limitRanOut(ctx, limited, h.Limits.Retrieve, err) {
			rec.AddTimeout("retrieve")
		}
		log.Printf("gateway: request_id=%s retrieve failed, degrading to MISS: %v", rec.RequestID, err)
		return nil
	}
	return got
}

// errLeaderLeft marks an error that exists because the LEADER's client left (its request context had
// ended). A follower whose own client is still there must not take it as its own failure: it calls DoAt
// again (finding F-D).
var errLeaderLeft = errors.New("generation: the leader's client left")

// markLeft wraps err with errLeaderLeft when ctx, the request's own context, has ended. It leaves an
// error alone while ctx is alive, so a real failure with a live client is still shared as a failure, and
// it never wraps a shed: a shed is decided before the context is read and every sharer gets it.
func markLeft(ctx context.Context, err error) error {
	if err == nil || ctx.Err() == nil || errors.Is(err, admission.ErrShed) {
		return err
	}
	return fmt.Errorf("%w: %w", errLeaderLeft, err)
}

// epochOf is the dataset epoch a retrieval read, 0 when there is no retrieval (it failed). Zero is
// "unknown" to the coalescing group.
func epochOf(r *ragclient.RetrieveResult) uint64 {
	if r == nil {
		return 0
	}
	return r.DatasetEpoch
}

// recordCause copies item 2.3's fields into the evaluation record. It runs BEFORE the miss path, so a
// request that is then shed, abandoned or fails to generate keeps the Tier-2 cause it earned: those
// records would otherwise read as "no candidate was judged".
//
//   - refusal_cause: set whenever a candidate was judged, null otherwise (Cause == "").
//   - support_lex and support_numeric_ok: set only when the gate SCORED. A stale server leaves them
//     null and the cause (NOT_SCORED) says why, so it is never mistaken for the gate-off arm. That arm
//     is named by the record's support_gate key (item 2.4), and its support fields are null by
//     construction: the gate did not run.
//   - candidate_entry_id and candidate_sources: the entry that was judged. On a refusal the record's
//     entry_id and entry_sources are the entry the miss then wrote, not this one (interfaces.md §H).
//
// Every value is copied into its own variable, so no pointer in the record aliases a reused one.
func (h *Handler) recordCause(rec *telemetry.Record, t2 tier2Outcome, requestID string) {
	if t2.Found {
		rec.CandidateEntryID = t2.Candidate.Entry.EntryID
		rec.CandidateSources = t2.Candidate.Entry.SourceChunkIDs
	}
	if t2.Cause == "" {
		return
	}
	cause := t2.Cause
	rec.RefusalCause = &cause
	if s := t2.Support; s != nil && s.Scored() {
		lex, numericOK := s.Lex.Score, s.Numeric.Admits()
		rec.SupportLex, rec.SupportNumericOK = &lex, &numericOK
	}
	if cause == reuse.CauseNotScored && h.notScoredLogged.CompareAndSwap(false, true) {
		log.Printf("gateway: ERROR request_id=%s refusal_cause=NOT_SCORED: the RAG service sent chunk IDs with no "+
			"evidence text (a pre-1.4 server?). Every Tier-2 candidate that clears tau will be refused and a run "+
			"taken now is NOT admissible (interfaces.md §H rule 10). Logged once per process.", requestID)
	}
}

// touch records an LRU access. Deliberately swallows its error: an access this drops only makes
// an entry look staler than it is, costing a little hit rate, whereas failing a request that was
// already answered correctly would cost availability to protect a heuristic.
func (h *Handler) touch(ctx context.Context, entryID string) {
	if h.Capacity <= 0 {
		return
	}
	if err := h.Cache.Touch(ctx, entryID, time.Now().UnixNano()); err != nil {
		log.Printf("gateway: lru touch failed for %s: %v", entryID, err)
	}
}

// scopeArm is the record's scope_arm: "on" or "off", from the one field that also steers the behaviour.
func (h *Handler) scopeArm() string {
	if h.ScopeOn {
		return "on"
	}
	return "off"
}

// durMS and msPtr keep interfaces.md H's millisecond fields in one place. msPtr returns nil for a
// zero duration: the schema says "null where the stage did not run", and a stage that ran cannot
// take exactly zero, so zero is an unambiguous "absent".
func durMS(d time.Duration) float64 { return float64(d.Microseconds()) / 1000 }

func msPtr(d time.Duration) *float64 {
	if d == 0 {
		return nil
	}
	v := durMS(d)
	return &v
}

// stratumHeader reads the workload's stratum label if the harness sent one.
//
// ⚠️ A HEADER, not a body field: interfaces.md A is frozen at v0.5 and does not carry a stratum,
// and this is a measurement-harness affordance rather than part of the client contract. If it is
// absent the field is null and the analysis joins the label offline on query_normalized, which is
// exact -- the Tier-1 collision invariant guarantees one stratum per normalised form.
func stratumHeader(r *http.Request) *string {
	if v := r.Header.Get("X-Thesis-Stratum"); v != "" {
		return &v
	}
	return nil
}

func writeJSON(w http.ResponseWriter, v any) {
	w.Header().Set("Content-Type", "application/json")
	_ = json.NewEncoder(w).Encode(v)
}
