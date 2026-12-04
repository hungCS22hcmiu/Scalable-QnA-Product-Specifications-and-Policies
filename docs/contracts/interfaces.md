# Interface & Data Contracts

**Status:** Draft v0.44 · **Owner:** thesis author · **Created:** 2026-07-23 · **Revised:** 2026-12-04
**Companion to:** `Final_Proposal.md` (§6 architecture, §7 stack), `decisions.md` (frozen choices).

**Purpose.** Pin the *seams* the pillars share — the HTTP API, the Go↔Python gRPC boundary, the chunk-ID scheme, the Redis cache/dependency schemas, and the invalidation event — **before** build work starts (timeline W5–W7 wires the gateway↔RAG seam; W9–W11 the invalidation map). These contracts are the single reuse-critical decision set: get the chunk-ID and provenance shape right once, or re-plumb them twice. Contracts here are **frozen**; any change requires a new entry in `decisions.md`.

> **v0.2 changes.** `reuse_confidence` → **`source_overlap`** (the deterministic rule's overlap score, not a predictor output); SSE demoted to optional/future; `question_type` / `answer_type` dropped from the Tier-2 schema; purge policy is **blind only**. The `Retrieve` RPC and the whole cascade are **unchanged** — the rule needs retrieval exactly as the predictor would have.
>
> **v0.3 changes — three correctness fixes found in advisor review.** Each closes a path by which C2's completeness guarantee would fail *silently*:
> 1. **Eviction policy (§D).** `allkeys-lru` can evict `dep:{chunk_id}` sets, orphaning the entries they point to. Dependency state now lives under **`noeviction`**, separate from the LRU-managed cache.
> 2. **`t1_key` (§D).** The dependency map stored only `entry_id`, from which the Tier-1 hash key is *not computable* — so Tier-1 entries survived purges. The Tier-2 record now carries `t1_key`.
> 3. **`dataset_epoch` (§B, §E).** A generation in flight during an edit wrote back *after* the purge, resurrecting stale data. Retrieval now stamps an epoch; write-back discards if it has advanced.

> **v0.6 changes.** Three seam changes the two-lane reuse rule forced,
> each with a measured failure behind it rather than a preference:
> 1. **`product_id` on `/ask` (§A).** Optional. A spec-lane namespace derived from the *rank-1 product
>    document* is unstable: measured 2026-09-06, one run produced **one false hit and one false miss**
>    from that instability alone, both corrected by sending `product_id`. It is a **stabiliser, not a
>    cache key** — the rejection of `product_id` as a cache key stands untouched. *(Reversed for
>    Tier 1 since 2026-09-09 and recorded by **ADR-018**, v0.23: the Tier-1 key includes `product_id`.)*
> 2. **Doc-id kind prefix is now required (§C).** `reuse.Classify` reads the document kind from the
>    `policy-` / `product-` prefix. It was enforced only in the ingester, so a corpus built without it
>    would classify every question `SPEC` **silently**, with the lane machinery reporting plausible
>    values throughout.
> 3. **Eviction moves into the gateway (§D).** `maxmemory-policy` is server-global rather than
>    per-logical-DB, so v0.3's two-region split was not achievable on one server; and the capacity ratio
>    capacity is a **count** of entries, which a byte budget cannot express.

> **v0.7 changes.** `AnswerRequest` gains `retrieved_chunk_ids` (§B). Every Tier-1 miss
> already retrieved once before reaching `Answer`, which then retrieved again; the duplicated work
> is the **query embedding**, not the vector search. Additive — an empty field preserves the old
> behaviour exactly.

> **v0.9 changes.** The reuse rule gains a fourth and final test — an
> **answer–evidence support gate** adopted from GroundedCache at its published threshold, in a
> lexical arm and a numeric arm — and two things follow at this seam. **§B `RetrieveResponse` gains
> `texts`**, positionally aligned with `chunk_ids`: the gateway has only ever held chunk
> *identifiers*, and the gate compares a cached answer against chunk *text*, so it cannot run at all
> without this field. **§H gains `refusal_cause`, `support_lex` and `support_numeric_ok`**, without
> which a support refusal is indistinguishable from a namespace refusal and the adopted gate's
> contribution cannot be attributed. In the same revision **§H's `similarity_only_decision` is
> retired** together with the unfiltered similarity-only cascade phase and the `tau_high`
> short-circuit that produced it; the counterfactual becomes a cross-configuration join
> on the static-cache arm. Additive at §B — an absent `texts` is today's behaviour exactly — but
> **removing** at §H, which is why retiring the unfiltered phase carries the reasoning rather than this note.

> **v0.10 changes.** The retirement v0.9 described is now **executed in code** and ratified
> (**ADR-004**, `super-plan.md` item 1.3). Configuration 4's cascade issues **at most one
> namespace-scoped search**; there is no global search and no `τ_high`. No field is added or removed
> here — `similarity_only_decision` left the schema at v0.9 and leaves the code now — but four keep
> their names and **change meaning**: `similarity` (§A, §H) is the nearest entry *within the query's
> namespace*, `source_overlap` is null unless that entry cleared τ, `entered_band` equals the
> TIER2_HIT indicator while θ is outside the served decision, and `t_search_ms` is one span. The
> extension field `reuse_rule` is now named in §H, because *% reaching the provenance check* is
> computed from it. **Never mix logs from either side of the 1.3 commit in one figure.**

> **v0.11 changes.** §H gains the **answer store**: the text behind every non-empty `answer_sha256`
> is written to `raw/answers/{answer_sha256}.txt` (**ADR-005**, `super-plan.md` item 1.5). Before this
> the log held a hash and the text lived only in the bounded LRU cache, so by the time the judge ran
> offline most `answer_sha256` values named nothing. **No JSON field is added, removed or renamed, and
> no wire shape changes**: §A–§G and the `.proto` are untouched. Two things change meaning without
> changing shape. **(1) A run can now be INCOMPLETE for a new reason** (a hash a record names has no
> file, a line failed to encode or write, the log failed to close, or an answer and its hash disagreed), on top
> of dropped records. **(2) `answer_sha256` is no longer described as "the judge dedupe key"**: a
> Tier-2 hit serves another query's answer byte for byte, so a bare answer hash would merge a true hit
> and a false hit on the same answer into one verdict (see the §H warning). **A log written before the
> 1.5 commit has no answer store and cannot be judged.**

> **v0.12 changes.** **Doc-only** (**ADR-006**, `super-plan.md` finding F-H): §H's `t_generate_ms` is now
> stated precisely, and the gateway now matches it. **No field, key, wire shape or frozen value
> changes.** `t_generate_ms` is non-null **iff this request's own `Answer` call was attempted**,
> successful or not (for a record with a non-empty `cache`; see the field note). Until the F-H commit the gateway carried it only on a MISS, so it was null on an
> `ABANDONED` or `GENERATION_FAILED` request whose `Answer` had run, which left a stage that ran with no span,
> against the intent of §H's note that a `t_*_ms` is *"null where the stage did not run"*. **Consequence for analysis: the field's
> presence no longer identifies a MISS**, so a statistic that selected MISS records by *"the field is
> present"* must select on `cache` instead (see the field note). **A log written before the F-H commit has
> null on those `ABANDONED` and `GENERATION_FAILED` records, and their `t_generate_ms` is not comparable
> across it.**

> **v0.15 changes.** **One sentence in §D: what `K` means** (**ADR-013**, super-plan item 3.4). `K` was
> "the frozen workload's distinct-query count". It is now **the distinct-query count of the workload
> file the run draws from**: one of its two split files (validation, test). The whole file is the
> gate's input, not a run file: its popularity ranks restart at the split boundary, so a run on it
> would put most of its traffic on validation records. Each run file has its own `K` and its own
> capacity `round(0.25 × K)`, derived at the corpus freeze (item 3.6): the gate prints the capacity
> as an integer (Python `round`, halves to even) and the run copies that integer. Both are recorded
> in `data-card.md` §7 and in every run manifest. (Narrowed at the `/ai-review` of item 3.4,
> 2026-10-22: the approved wording also allowed the whole file.) **The ratio `C / K = 0.25` is unchanged**,
> so the frozen list below still reads true. **No wire shape, §A, §B, §H or `.proto` change, and no Go
> change:** the gateway never computes `K`. It reads an absolute count, `CACHE_CAPACITY`, and trims to
> it, so the run that starts the gateway must take `CACHE_CAPACITY` from its own run file's `K`.
> **Invalidates: none.** No run exists yet.

> **v0.14 changes.** **The support gate has an on/off switch** (**ADR-010**, super-plan item 2.4).
> Configuration 4 is two ablation arms, the gate **off** and **on**, chosen per gateway process by the
> environment variable `SUPPORT_GATE` (`on` or `off`; unset means `on`; anything else stops the
> process at start). **The served Tier-2 rule is now per arm:** *similarity ∧ namespace ∧ support* with
> the gate on, *similarity ∧ namespace* with it off. **§H gains one required key, `support_gate`**
> (`"on"` or `"off"`, on **every** record, never null, no `omitempty`), the reading table for old logs,
> invariants I7, I8 and I9, the arm filter on the refusal-rate denominator, run rule 11 and a sentence
> that joins name their arm. I5 is restated (the parenthetical "until item 2.4" goes). **No wire shape,
> §A, §B, §D or `.proto` change:** the arm belongs to the process, not to the request, and Python sends
> nothing new. **A configuration-4 run is now identified by `(config_id, mutation, support_gate)`.**
> **How to read an old log, by key presence** (logs carry no gateway SHA until P1): a log with
> **neither** `refusal_cause` **nor** `support_gate` is from before the 2.3 commit `94ed44b`, has no gate
> and is **neither arm**; a log with `refusal_cause` and **no** `support_gate` is from `94ed44b` up to
> the 2.4 commit and is **gate-on**. Do not pool either with an off-arm log.

> **v0.13 changes.** **The support gate is served** (**ADR-009**, super-plan item 2.3). The served Tier-2
> rule was *similarity ∧ namespace*; it is now *similarity ∧ namespace ∧ support*, and every judged
> candidate carries **one** `refusal_cause`. **No wire shape, §B field or `.proto` changes** (`texts`
> already crosses the seam). §H gains **five keys**: `refusal_cause`, `support_lex` and
> `support_numeric_ok` (required keys, null when there is nothing to say) and the extensions
> `candidate_entry_id` and `candidate_sources` (present iff a candidate was judged). It gains one cause
> value, **`NOT_SCORED`**, the null rules, an order of causes, invariants I1–I6 and run rule 10. Four
> things keep their key and **change meaning**: `cache = TIER2_HIT` (now also passed the gate),
> `entered_band` (no longer equal to the hit indicator), `source_overlap` on a MISS (now present on a
> support refusal), and `similarity`, `reuse_rule` and `t_search_ms` on a zero-chunk retrieval (now
> null: no search runs). **On a refused record `entry_id` and `entry_sources` name the entry the miss
> wrote, not the judged candidate** (see the field note). **A log written before the 2.3 commit carries
> the old meanings and none of the five keys; do not mix the two in one figure.** ADR-001's pending
> `latency_ms` wording (§A) is **not** folded in and still waits.

> **v0.8 changes.** `RetrieveRequest` and `AnswerRequest` gain `product_id` (§B). When
> set, retrieval runs its normal unscoped search first, then drops any chunk belonging to a
> *different* product and, if `product_id`'s own chunk did not naturally rank, splices in exactly
> that one chunk — a post-filter on real ranking, never a pre-filter that forces content in.
> Unscoped retrieval over a flat, one-chunk-per-document corpus returns whichever chunk contains
> the query's literal words, regardless of product; reproduced 2026-09-10 by asking a generic
> "power rating" question against three different products and retrieving the same five
> kitchen-appliance chunks for all three. A first implementation pre-filtered candidates to
> `doc_id == product_id OR kind == "policy"` before ranking, which regressed measurably on this
> corpus (only four policy docs, one chunk per product): the eligible pool shrank to near `top_k`,
> so `PolicyFraction` (§B's own reuse machinery, `reuse/lane.go`) saturated toward ~0.8 for almost
> any product-scoped question, collapsing unrelated products into the same policy-dominated
> namespace — confirmed live serving one product's cached answer to a different, unrelated
> product's question. The post-filter design closes that: policy content only ever reaches the
> result when it genuinely ranks, never by construction of a too-small eligible pool. Additive — an
> empty `product_id` preserves the old, unscoped behaviour exactly, and the reuse-decision
> machinery is untouched: this only narrows what retrieval may consider, never
> how a retrieved candidate is judged for reuse.

> Conventions: `snake_case` field names on the wire; timestamps are RFC 3339 UTC; vectors are `float32`. "Entry" = a cached Q&A record; "chunk" = a retrieved source fragment.

---

## Request-flow map

Keyed to proposal §6 (architecture diagram). Each numbered contract is specified below.

```
Client ──(A) HTTP POST /ask──▶ Go Gateway
                                  │
                                  ├─ Tier-1 exact lookup ─────────▶ (D) Redis
                                  ├─ (F) embed query ─────────────▶ Embedding service
                                  ├─ Tier-2 vector search ────────▶ (D) Redis
                                  ├─ C1 cascade: (B) Retrieve ─────▶ Python RAG   (overlap only, no generation)
                                  └─ MISS: (B) Answer (stream) ────▶ Python RAG ──▶ Local LLM
                                                                     │
Corpus edit ──(E) invalidation event──▶ Invalidator ──▶ (D/E) Redis purge

Every request also appends one (H) evaluation-log record to results/{run_id}/raw/, and every answer it serves is stored under results/{run_id}/raw/answers/
```

---

## A. Client ↔ Gateway — HTTP API

### `POST /ask`

Request:

```json
{ "question": "Can I return this laptop after 30 days?",
  "product_id": "product-laptops-01" }
```

| Field | Type | Notes |
| :--- | :--- | :--- |
| `question` | string | Required. |
| `product_id` | string | **Required (v0.30, ADR-025).** An absent, empty or blank `product_id` is refused with `400`, on the malformed-request path and before any record exists, so no new outcome enters §H. The id is not checked against the corpus. *Optional from v0.6 to v0.29; the sentences below date from then, and the "absent" case they describe no longer reaches the gateway.* The product the question was asked about — the page a production assistant is embedded in already knows it. Read by the spec lane, to pin which product that lane's namespace names, and **since v0.32 by the policy lane too** (ADR-024): a POLICY namespace is `{policy_doc}@{product_id}`, so a policy answer is reused only for the product it was written for, at the cost of one entry per product. Absent, the namespace falls back to the rank-1 product document, which is correct but less stable. It is **not** otherwise part of the reuse decision. It also scopes retrieval (§B, v0.8), and since v0.26 it decides which category's policy chunks retrieval returns (§B, ADR-020). **It is part of the Tier-1 key** (§D, **ADR-018**, v0.23), for every request that carries it, in either lane. |

**Body size (v0.36).** `/ask` reads at most **8,192 bytes** (8 KiB) of request body. A larger body is refused with **`413 Request Entity Too Large`** and the text `request too large: the body is over 8192 bytes`, on the same early path as a malformed request and before any record exists, so no new outcome enters §H (as for the `400` above). The limit counts the bytes of the whole body, not the characters of `question`. It holds for a declared `Content-Length` over the limit (refused before any byte is read), for a body sent chunked, and for a small valid object followed by padding (the gateway reads on to the end of the body, up to the limit). Data after the JSON object that fits under the limit is still ignored, as before.

Why: before v0.36 the body had no limit, so one very large request could take a lot of gateway memory. 8 KiB is about 34 times the longest body the frozen `v1` workload sends (242 bytes), so no request of that workload reaches it. `413` and not `400`, so a client can tell "too large" from "malformed": `replay.py` counts it as `http_413` and k6 as a non-200 error, with no change to either. Invalid JSON, an empty `question` and a missing `product_id` stay `400`. A body that is both malformed and over the limit may get `400` or `413`, whichever the gateway finds first; both are refused before any record. For a much larger body the server closes the connection after the `413`, and a client that is still sending may see a reset instead of the reply. `/invalidate` has its own, separate cap (1 MiB).

> ⚠️ **`stratum` is deliberately not a request field.** The evaluation log (§H) carries it, but it is a
> property of the *workload*, not of a client request. The measurement harness may send it as an
> optional `X-Thesis-Stratum` header; absent that, the label joins offline on `query_normalized`,
> which the Tier-1 collision invariant makes exact.

Success response (`200 application/json`) — the six fields the debug UI needs are required, the rest optional:

```json
{
  "answer": "Returns are accepted within 30 days of delivery...",
  "cache": "TIER2_HIT",                    // TIER1_HIT | TIER2_HIT | MISS
  "latency_ms": 48,
  "similarity": 0.93,                       // nearest Tier-2 entry in the query's namespace; null when none was judged (v0.10)
  "source_overlap": 0.80,                   // containment of that entry, a logged counterfactual (ADR-019); null unless it cleared τ (v0.10)
  "sources": ["policy-returns#chunk-2"],    // provenance tags (Contribution 2)
  "model_used": "qwen3.5-2b",                // constant for now (routing rejected)
  "request_id": "01J..."                    // extension: correlation id for tracing/eval
}
```

| Field | Type | Notes |
| :--- | :--- | :--- |
| `answer` | string | Final answer text. |
| `cache` | enum | `TIER1_HIT` \| `TIER2_HIT` \| `MISS`. Drives the debug-UI badge colors (debug UI §3). `BYPASS` was removed in v0.25: no bypass classifier exists (§G), and the gateway never sent it. A shed request gets the `503` body below, not this response; SHED, ABANDONED and GENERATION_FAILED exist only in the evaluation log (§H). |
| `latency_ms` | int | Gateway-internal wall time; the eval also records off-box end-to-end separately (an evaluation rule, not an error path). |
| `similarity` | float\|null | Cosine similarity of the nearest Tier-2 entry **within the query's namespace** (v0.10, ADR-004). `null` on TIER1_HIT, when the embedding or retrieval failed, when the retrieval returned **no chunks** (v0.13: no search is run), and on a MISS whose namespace holds no entry — a lookalike in another namespace is never searched, so it reports no similarity. |
| `source_overlap` | float\|null | Fraction of the candidate entry's `source_chunk_ids` also returned by retrieval on the incoming query — the containment **counterfactual**: θ is not served and not swept (**ADR-019**, v0.24), so no decision reads it. `null` unless retrieval succeeded and a same-namespace candidate cleared τ (v0.10). While θ is outside the served decision, a candidate that cleared τ is served **unless the support gate refuses it** (v0.13; with the gate on, v0.14: with the gate off it is served), so a MISS can carry an overlap: the cause is `SUPPORT` or `NOT_SCORED` in the evaluation log (§H). A candidate below τ never carries one. |
| `sources` | string[] | Chunk IDs (§C) that grounded the answer. On a MISS that followed a support refusal these are the **new** entry's, never the refused candidate's (v0.13). |
| `model_used` | string\|null | Constant (`qwen3.5-2b`) — retained for forward compatibility with routing (future work). |
| `request_id` | string | Optional; ULID for joining logs to eval records. |

Showing `similarity` and `source_overlap` **side by side** is what makes the contribution observable: a high-similarity, low-overlap miss is the lookalike trap the rule exists to catch (debug UI §4 step 4).

> ⚠️ **v0.10.** With the unfiltered phase retired (ADR-004), a lookalike from **another namespace** is a MISS with `similarity: null`: the scoped search never returns it, so no high similarity appears beside the refusal. Inside a namespace, while θ is outside the served decision, there are two pairings: a **TIER2_HIT whose `source_overlap` is below θ** — a reuse the containment conjunct would have refused — and (v0.13) a **MISS with a high `similarity` and a `source_overlap`**, a candidate the support gate refused. The response carries no reason for the second; the evaluation log's `refusal_cause` does.

> **v0.39 (item 6.0).** In configuration 1 (no cache) and configuration 2 (Tier 1 only) no Tier-2 search runs, so `similarity`, `source_overlap` and `overlap_decision` are `null`, as on a Tier-1 hit. Configuration 1 never answers `TIER1_HIT` or `TIER2_HIT`; configurations 1 and 2 never answer `TIER2_HIT`. On a configuration 3 or 3′ hit, `lane` and `namespace` are absent and `reuse_rule` is `similarity`. No field is added.

### Streaming variant (MISS path — SSE) — *optional, not in scope*

**Dropped from the thesis scope** (miss responses return complete). The shape is retained here so that adding it later is a pure extension, not a contract change. If implemented, a client sending `Accept: text/event-stream` receives a token stream whose terminal `done` event carries the metadata block:

```
event: token
data: {"text": "Returns are "}

event: token
data: {"text": "accepted within 30 days..."}

event: done
data: {"answer": "...", "cache": "MISS", "latency_ms": 4120, "sources": ["policy-returns#chunk-2"], "model_used": "qwen3.5-2b", "request_id": "01J..."}
```

### Backpressure / admission-control response

When the bounded generation-concurrency pool is exhausted and the queue budget is spent (proposal §6.1/§6.2 admission control), the gateway **sheds** rather than admitting a generation that would only queue invisibly inside the model server, which serves one slot (ADR-003):

```
HTTP/1.1 503 Service Unavailable
Retry-After: 2
{ "error": "busy", "reason": "generation_pool_saturated", "request_id": "01J..." }
```

Shed responses are counted by the scalability eval as graceful-degradation events, not errors (an evaluation rule, not an error path).

---

## B. Gateway ↔ RAG Service — gRPC

Two RPCs. The separation is deliberate: the **C1 cascade** must run retrieval on the incoming query to compute source overlap **without** paying for generation (proposal §5 C1 — "the retriever doubles as a reuse-safety oracle").

```proto
syntax = "proto3";
package rag.v1;

service RagService {
  // Full miss path: retrieve + generate. Streaming is optional (see §A).
  rpc Answer(AnswerRequest) returns (stream AnswerChunk);
  // Retrieval only — supplies the chunk IDs the source-overlap rule compares against.
  rpc Retrieve(RetrieveRequest) returns (RetrieveResponse);
}

message RetrieveRequest {
  string query = 1;
  uint32 top_k = 2;          // default 5; pinned per run and reported
  string product_id = 3;     // optional; scopes the search (v0.8) — see below
  repeated float query_embedding = 4;  // v0.41 — see below
}

message RetrieveResponse {
  repeated string chunk_ids     = 1;   // stable chunk IDs, ranked (see §C)
  repeated float  scores        = 2;   // aligned with chunk_ids; retriever similarity
  uint64          dataset_epoch = 3;   // corpus version these chunks came from (§E)
  repeated string texts         = 4;   // v0.9 — chunk text, POSITIONALLY
                                       // ALIGNED with chunk_ids; see below
}

message AnswerRequest {
  string query = 1;
  uint32 top_k = 2;
  bool   stream = 3;         // defaults FALSE in scope (SSE dropped):
                             // a single terminal AnswerChunk is returned
  repeated string retrieved_chunk_ids = 4;  // v0.7 — see below
  string product_id = 5;                    // optional; scopes Answer's OWN fallback
                                             // retrieval when retrieved_chunk_ids is
                                             // empty (v0.8) — see below
  repeated float query_embedding = 6;       // v0.41 — see below
}

// **`texts` (v0.9).** `texts[i]` is the text of `chunk_ids[i]`, or the field is absent
// entirely -- there is no partial population. The support gate compares a cached
// answer against this text; the gateway has never held chunk text and the gate cannot run at
// all without it. `text` is a field `store.build_schema()` declares, so this reads a schema
// field, not a storage-layout detail (the distinction single-retrieval settled).
//
// ⚠️ **Alignment is an invariant, not a convention.** A `texts` array shifted by one scores a
// cached answer against the WRONG chunk's text and returns a support verdict that is wrong with
// no error raised anywhere -- the same silent-failure class as the three invariants of v0.3.
// It joins the single-retrieval three obligations on this RPC: return the ids you were given, preserve
// rank order, drop a missing id rather than substitute one, and keep `texts` aligned.
//
// **`product_id` (v0.8).** Optional, on both `RetrieveRequest` and `AnswerRequest`. When
// non-empty, the service runs its normal unscoped top_k search FIRST -- ranking is untouched --
// then POST-filters: drops any chunk belonging to a different product, and if product_id's own
// chunk did not naturally rank, fetches it with one small product-scoped search and splices it
// in (dropping the lowest-ranked survivor to stay within top_k). Empty/absent is bit-for-bit
// today's unscoped search.
//
// Why it exists: unscoped retrieval over a flat, one-chunk-per-document corpus has almost no
// signal to prefer the asked-about product for a generic question — a literal word shared with an
// unrelated product's chunk can win outright. Reproduced 2026-09-10: the same generic "power
// rating" question retrieved identical unrelated chunks across three different products.
//
// ⚠️ Post-filter, not pre-filter -- the first implementation regressed. Pre-filtering candidates
// to `doc_id == product_id OR kind == "policy"` before ranking shrank the eligible pool to near
// top_k on this corpus (four policy docs, one chunk per product), so nearly every candidate
// came back regardless of relevance: PolicyFraction (reuse/lane.go) saturated toward ~0.8 for
// almost any product-scoped question, collapsing unrelated products into the same
// policy-dominated namespace. Confirmed live: product-kitchen-05 (a genuine 1800W power spec)
// was served product-laptops-02's cached "no power info" answer this way. Filtering AFTER
// ranking means policy content only ever appears because it genuinely ranked -- the MIXED lane's
// reason to exist is unaffected, but it can no longer be forced in by construction of
// a too-small eligible pool.
//
// This does not touch the reuse decision. `product_id` here decides what a single retrieval call
// may search over, never whether a retrieved candidate should be reused — `reuse/lane.go`,
// `reuse/rule.go`, and the cache-key functions are unaffected and still derive their partition
// from post-retrieval evidence (that boundary, unchanged).
//
// **Category of policy (v0.26, ADR-020).** After the splice, each policy chunk whose `category`
// differs from the asked product's category (read from the product's own chunk) is REPLACED by
// the best unused policy chunk of the product's category, from one more search filtered on
// `kind = policy AND category`. The policy slots are refilled in score order, so rank-1 policy is
// the best one of the right category. The NUMBER of policy chunks is the natural ranking's, so
// PolicyFraction and the lane cannot move; a slot is dropped only if the category runs out of
// policy chunks. A policy chunk with no category is never replaced. An unknown product_id (no own
// chunk) and an empty product_id are unchanged. Why: rank-1 policy is the POLICY lane's namespace,
// and before this a question that does not name its category ranked one category's policy first
// for every product.
//
// **Own-product refill (v0.27, ADR-021).** Before the splice: when the natural top k holds NO
// policy chunk, each slot that held another product's chunk is refilled with this product's best
// unused chunk, from one more search filtered on its doc_id, and the product slots are put in score
// order; a slot is dropped only if the product runs out of chunks. When the natural top k holds any
// policy chunk, other products' chunks are only dropped, as in v0.8, so PolicyFraction and the lane
// cannot move. The order is: natural search, refill or drop, splice, category swap. Why: dropping
// alone left 231 of 431 v1 validation spec questions with one chunk of their own product, and the
// answer was often in another one.

// **`query_embedding` (v0.41, ADR-037).** The query's embedding from the frozen model, made with
// the `search_query: ` prefix: 768 `float` values, the gateway's own `embed.Client` vector. **Empty
// means the text path, exactly as before:** the service embeds the query itself, once. When given,
// **every search of the RPC uses it** (the natural search, the refill or the splice, and the category
// swap), so the service embeds nothing. On `AnswerRequest` it is used **only by the fallback
// retrieval**, when `retrieved_chunk_ids` is empty; with ids the service searches nothing. A vector
// that is not 768 long is refused with `INVALID_ARGUMENT`; it is never searched. Configurations 1 and 2
// never send it (I16: they embed nothing in the gateway). A failed gateway embedding sends none.
//
// **`retrieved_chunk_ids` (v0.7).** Chunk IDs the caller already retrieved for this
// query. When non-empty the service **skips its own retrieval** and grounds generation on exactly
// these chunks; when empty it retrieves as before, so the field is additive.
//
// Why it exists: every Tier-1 miss retrieves at least once — above τ in the cascade, below it
// inside `Answer` — and since the gateway retrieves before it generates (concurrently with its
// embedding until v0.41, after it from v0.41),
// every miss reached `Answer` having already retrieved, whereupon `Answer` retrieved again. The
// duplicated work is the **query embedding**, not the vector search.
//
// Three obligations on the service, each closing a silent failure:
//
// 1. **Return the ids it was given** in `source_chunk_ids`. Provenance is C1's input and C2's
//    dependency key, so an entry written under a set that differs from the one its answer was
//    generated over corrupts both contributions with no error (rules.md #6).
// 2. **Preserve rank order.** Generation is order-sensitive, and the reuse rule's namespace comes
//    from the rank-1 document *of each kind* — reordering would repartition the cache.
// 3. **Drop a missing id, never substitute.** A fabricated chunk puts text into an answer that no
//    provenance record accounts for; a short context is visible in the answer, an invented one is
//    not.

message AnswerChunk {
  string text = 1;                 // token / span for streaming
  bool   done = 2;                 // true on the terminal chunk
  repeated string source_chunk_ids = 3;  // populated on the terminal chunk
  string model_used    = 4;              // populated on the terminal chunk
  uint64 dataset_epoch = 5;              // epoch at retrieval time; gates write-back (§E)
  bool   no_answer     = 6;              // v0.37: true when the model wrote NO_ANSWER and `text` is the fixed fallback sentence
}
```

Transport: gRPC over a pooled channel (proposal §6.1). Proto lives at `contracts/rag/v1/rag.proto` once code is scaffolded (**W6**); this sketch is the frozen shape.

**`no_answer` and the fallback sentence (v0.37, ADR-029).** The generator is told to reply with exactly `NO_ANSWER` when the facts it is given do not answer the question. That word never reaches a client. `Answer` checks the model's text, and if it holds `no answer` or `no_answer` anywhere, in any case, it replaces the whole text with one fixed sentence, *"Sorry, I don't have that detail for this product. Please check the product page or contact our support team."*, and sets `no_answer` on the terminal chunk. It fails closed on purpose: a reply that merely mentions the words is also replaced, because a wrong fallback costs one miss and a leaked sentinel reaches a customer. The field is 6 and defaults to `false`, so an older server never sets it and the wire stays compatible. The gateway serves the text and **never stores it**: no Tier-1 key, no Tier-2 record, no `dep:*` or `entry:*` member, no LRU touch or trim, and the return comes before the epoch check (§E). The record says `no_answer: true` (§H). The reason is the failure it prevents: "no detail" cached for one question would be served to a later question that does have an answer.

⚠️ **v0.42 (ADR-038) amends the check above.** It no longer replaces a whole reply for one stray sentinel. Every clause that refuses is dropped, the sentinel or a refusal in the model's own words ("the facts do not mention …", "is not provided", "no information about …"), and what is left is served. Only when nothing real is left is the fixed sentence served with `no_answer` set; the gateway still never stores it. The sentinel still never reaches a client, and an own-words refusal is no longer cached.

---

## C. Stable chunk-ID scheme  ⚠️ reuse-critical

Both provenance (C1) and source-aware invalidation (C2) key on chunk IDs, so the scheme must be **stable across re-chunking** (timeline **W5** implements it, W9–W11 depend on it). It must survive the `dev-v0` → `v1` corpus change: the chunking config is frozen in W5, so `v1` is a content expansion under a new `dataset_version`, not a re-chunk.

- **Format:** `{doc_id}#chunk-{ordinal}` — e.g. `policy-returns#chunk-2` (this exact example is the one in the demo scripd` §2).
- **`doc_id`:** stable slug of the source document, assigned at ingestion and never reused for a different document. ⚠️ **It MUST begin with `policy-` or `product-` (v0.6)** — e.g. `policy-returns-electronics`, `product-laptops-01`. The prefix is the only place the document *kind* is recorded, and the reuse rule reads the lane from it. A corpus built without it classifies every question into the spec lane **silently**, with the lane machinery reporting plausible values throughout, so `data-card.md` §7 checks the prefix at corpus-freeze time alongside G1–G3. Enforced at ingestion in `rag/src/rag/ingest.py:record_kind()`, which raises on any other prefix.
- **`ordinal`:** 0-based position of the chunk within the document under the **frozen chunking config** (size/overlap recorded in `decisions.md`).
- **Re-chunking rule:** if the chunking config changes, IDs are *not* silently reassigned — a re-chunk is a new dataset version (`data-card.md`) and forces a full cache rebuild, so a given `{doc_id}#chunk-{ordinal}` always denotes the same span within one dataset version. This keeps completeness/precision measurable (proposal §5 C2).
- **Uniqueness:** `(dataset_version, chunk_id)` is unique; `chunk_id` is unique within a dataset version.

**Document metadata — `docmeta:{doc_id}` (v0.37, item 6.0a, ADR-030).** One Redis HASH per corpus document, written by `make docmeta` (the embedding model only) and read once by the gateway at start (`cache.Store.LoadDocMeta`, by `SCAN`, never `KEYS`). It is outside the `corpus:` region and outside the five run-rule-11 prefixes, so `make ingest` and `make cache-reset` leave it alone, and `make docmeta` is idempotent.

```
KEY   docmeta:{doc_id}                    # HASH
      category     <string>               # every document, products and policies (164 in v1)
      title_vec    <float32[DIM] bytes>   # products only (152 in v1): the title embedded with the `search_document:` prefix, float32 little-endian, as `t2:*` embeddings are; DIM is §F's
      bound_words  <json array>           # products only: the words that name this product (below)
```

A **product-bound word** is a token of the product's title and spec *values* that is in no policy document of its category and occurs in at most 10 % of the products (the cut, pinned, never swept). The **tokenizer** is one function in two languages, pinned by `contracts/scope/cases.json` (read by a Go test and a pytest): ASCII letters and digits make tokens, the case of an ASCII letter is folded, every other character separates tokens, and a token under two characters is dropped. With the arm on, the gateway stops at start if a `product-*` document has no `title_vec` or if there is no product metadata at all.

---

## D. Cache-entry schema (Redis)

Bounded, LRU (proposal §6.3). **Capacity is `round(0.25 × K)`**, where `K` is the distinct-query count of the workload file the run draws from (one of the two split files, ADR-013) — the ratio is frozen study-wide, the absolute is derived at corpus freeze for each file, as the integer the gate prints, and recorded per run. An absolute capacity was rejected because at `C ≥ K` nothing is ever evicted and the redundancy sweep collapses to a constant.

> ⚠️ **Eviction policy is a correctness constraint, not a tuning knob.** `allkeys-lru` evicts *any* key under pressure — **including the `dep:{chunk_id}` sets of §E**. An evicted dependency record makes its entries permanently unpurgeable, so invalidation completeness fails silently and non-reproducibly. Therefore:
>
> **v0.6 — the gateway evicts; Redis evicts nothing.** The v0.3 split above prescribed two
> regions with different eviction settings. That is **not achievable on one server**: the eviction
> setting is server-global rather than per logical DB, so any `allkeys-*` value can reach `dep:*`. It
> also cannot express the capacity ratio, which is a **count** of entries while `allkeys-lru` evicts by
> **bytes**. Therefore:
>
> - **Redis is configured to evict nothing at all**, and no byte budget is set. `make redis-check`
>   verifies this and fails the run otherwise.
> - **The gateway enforces the count.** A sorted set `lru:entries` holds `entry_id` scored by last
>   access; after each write-back the gateway trims to `round(0.25 × K)` entries.
> - **Both tiers of a victim are deleted together.** Dropping only `t2:` would leave Tier 1 serving the
>   same answer from a bare hash lookup that runs no reuse rule — so the entry would still be served
>   while absent from the cache the experiment believes it is bounding, and the capacity sweep would
>   measure nothing.
> - **A victim's Tier-1 keys (v0.19) come from two places and nothing else:** the members of its
>   `lru:t1keys:{entry_id}` set (below), and the `t1_key` field of its `t2:` record. In one Lua script the
>   gateway deletes each such key **only if its `entry_id` field still names the victim** (a newer entry
>   that reused the key keeps it), then deletes `t2:{entry_id}`, the set, and the `lru:entries` member. An
>   entry written before the set existed has no set and goes through `t1_key` alone. `dep:*` and `entry:*`
>   are still never touched.
>
> This is **stronger** than the v0.3 split, not a relaxation: the dependency region is now safe by
> construction rather than by a configuration a later `CONFIG SET` could silently undo. The capacity
> in force is recorded per run; a run whose dependency region lost anything remains **invalid** and is
> repeated.

**Tier 1 — exact match.** O(1) hash lookup, no vector:

```
KEY   t1:{sha256(normalized_query)}      # HASH
      answer            <string>
      source_chunk_ids  <json array>
      model_used        <string>
      created_at        <rfc3339>
      entry_id          <ulid>            # links to the Tier-2 record / dependency map
```

Normalization (lowercase, collapse whitespace, strip punctuation) is specified in `decisions.md` and must match the Tier-1 write path exactly.

**Every Tier-1 key of an entry — `lru:t1keys:{entry_id}` (v0.19, item 4.3).**

```
KEY   lru:t1keys:{entry_id}   # SET of Tier-1 keys (full names, "t1:…")
```

- **Content.** Every Tier-1 key ever written for the entry: the key written at the miss, every promoted key (a Tier-2 hit copies the answer into Tier 1 under the key of the query that hit), and the key of a Tier-1-only entry (the embedding failed, so there is no `t2:` record).
- **Rule: every Tier-1 write adds to it, in the same atomic step as the Tier-1 hash.** The miss write-back runs `HSET t1:…` and `SADD lru:t1keys:{entry_id} t1:…` in one `MULTI`. A key written without its set member would be untracked: an orphan after eviction, serving an entry that is outside the cache.
- **Promotion condition.** A promotion is written **only while `t2:{entry_id}` exists**. The existence check, the `HSET` and the `SADD` are one Lua script. The promotion runs in the background after a Tier-2 hit, so the entry can be evicted or purged just before it. If `t2:` is gone, the script writes nothing and the call returns without an error. With two calls, a promotion could land after the removal and leave a Tier-1 pointer at a removed entry.
- **Eviction and purge** read the set, then delete each key that still names the entry (compare, then delete), then the set itself (steps in the capacity text above and in §E). Both run the same script.
- **Why it is in the `lru:` region and not in `entry:{entry_id}` (§E).** Eviction lives in the cache package, and that package never reads the dependency records. `lru:` is the cache's own bookkeeping region: `make demo-reset` and `make footprint` delete it together with `t1:` and `t2:`, and nothing reads it but the cache package. It is not a dependency record, so the rule that `dep:*` and `entry:*` are never evicted (§D warning above) is not touched.
- `t1_key` on the Tier-2 record keeps its meaning ("the Tier-1 key this entry was co-written with"). The set is in addition to it.

> ⚠️ **Tier 1 runs no reuse rule, so its safety is a corpus invariant.** This lookup is a bare hash equality test — no similarity check, no containment check. Two workload queries with different correct answers that normalise to the same string would be served wrongly from first write, permanently, with nothing to detect it. Worse, the resulting false hit has **no bucket** in the evaluation §4's two-cause split and would be charged to the reuse rule, which never ran. The corpus therefore carries the invariant *"no two queries with different `reference_answer` or `doc_ids` share a `normalize(q)`"*, checked before the snapshot is hashed (`data-card.md` §7). Note that stripping punctuation collapses `Model A-1` and `Model A1` — harmless within one product, not harmless across two.

**Tier 2 — semantic.** RediSearch vector index (RedisVL) — **`FLAT` (exact), frozen study-wide**. HNSW is a scaling path for a production deployment but is **never enabled mid-study**: approximate retrieval would make `retrieve(q)` nondeterministic and inject overlap noise indistinguishable from C1's signal (proposal §5 C1, §7).

```
INDEX  idx:cache   ON HASH PREFIX t2:
KEY    t2:{entry_id}                      # HASH
       embedding         <float32[DIM]>   # VECTOR field; DIM = embedding model dim (§F)
       query_text        <string>
       answer            <string>
       source_chunk_ids  <json array>     # provenance (§C) — the set the overlap rule tests against
       t1_key            <string>         # ⚠️ the Tier-1 key this entry was co-written with
       dataset_epoch     <int>            # corpus version at generation time (§E)
       source_overlap    <float>          # last overlap score computed for this entry
       hit_count         <int>            # reuse-value signal (future admission-control idea)
       namespace         <tag>            # reuse partition (reuse.Namespace): SPEC {product_id}; POLICY {policy_doc}@{product_id} (v0.32, ADR-024), or {policy_doc} alone for a shared entry (v0.37, ADR-030); the policy document is the one with the most retrieved chunks, a tie to the better rank (v0.37, ADR-028); MIXED {product_id}|{policy_doc}. Without a product_id, the rank-1 document of the kind
       lane              <string>         # SPEC | POLICY | MIXED, read from the entry's own generation sources
       scope             <string>         # v0.37: product | shared. A plain field, not indexed. A missing field reads as product
       product_id        <tag>            # v0.39: the request's product_id when the miss wrote the entry; "" if it had none. Configuration 3′'s search key
       created_at        <rfc3339>
```

`source_chunk_ids` is the load-bearing field for **both** contributions: C1 intersects it with the incoming query's retrieval, C2 indexes it in reverse to build the dependency map (§E). (`question_type` / `answer_type`, auxiliary features for the learned predictor, were removed in v0.2.)

> ⚠️ **`t1_key` exists so that Tier-1 is purgeable.** Tier 1 is keyed by `sha256(normalized_query "\x00" product_id)` (v0.23, **ADR-018**; an empty `product_id` is its own partition, never a wildcard); the dependency map stores only `entry_id`. Without a stored back-pointer the invalidator **cannot compute the Tier-1 key** from a dependency record, so Tier-1 copies of an invalidated answer would survive the purge and continue serving stale content — a completeness hole that no test of the Tier-2 path would reveal. Both tiers are written together on a miss, so `t1_key` is written at the same moment and never diverges.

**`product_id` and configuration 3′ (v0.39, ADR-034, ADR-036).** `t2:` gains `product_id`, written by the miss path from the request, and `idx:cache` indexes it as a TAG. FLAT, COSINE and the dimension do not change. The reader is configuration 3′'s search (`NearestTier2ForProduct`): the nearest entry with the same `product_id`, k = 1, and an empty `product_id` matches nothing, as an empty namespace does. The Python side does not read `t2:`. `FT.CREATE` answers `already exists` for an index made before v0.39 and adds no field, so such an index would answer every 3′ search with nothing and no error, and 3′ would read as "product scoping refuses everything". So the gateway reads `FT.INFO idx:cache` right after `EnsureCacheIndex` and **stops** when no attribute is named `product_id`. The message gives the fix: `make cache-reset`, then `redis-cli FT.DROPINDEX idx:cache` (without `DD`), then start the gateway again, which creates the index. An entry written before v0.39 has no `product_id`, and a measured run starts on an empty cache (run rule 11), so none is in one.

**The policy document is a vote (v0.37, ADR-028).** For a POLICY request, and for the policy part of a MIXED one, the document is the policy document with the **most** retrieved chunks; on a tie, the one whose first chunk ranks higher. ADR-024 took the document of the first policy chunk. With one chunk per document the two give the same answer, so only a retrieval with several chunks of one document can differ. The read and the write path call the same function, so a request and the entry it would reuse derive the same namespace.

**The scope arm (v0.37, ADR-030; `SCOPE_ARM=off|on`, default `off`).** With the arm **off** nothing in this section changes: a POLICY request makes one search in `{policy_doc}@{product_id}` and every entry is written there, with `scope: product`. With the arm **on**:

- **Write.** After a miss, a POLICY answer is stored **once for every product of its category** when it names nothing of its product: the lane is POLICY, the product has a title vector, the product and the policy document have the same non-empty category, and no token of the *answer* is one of the product's bound words (§C). The entry has `scope: shared`, the namespace `{policy_doc}` (no product), and as its key vector the **projected** question vector `v′ = normalise(v − (v·t̂)t̂)`, where `v` is the question vector and `t̂` the unit title vector of the request's product. Any other answer is written as the arm-off form. The test reads the answer, never the question, and no model runs on the hit path.
- **Read.** A POLICY request first searches the product namespace with the raw vector and judges the candidate against τ, as before; **the product-scope match is served first**. Only if that does not serve, and the category guard holds, does it search `{policy_doc}` with `v′` and judge that candidate against **τ_P** (calibrated by the rule in the task's design, never swept; `REUSE_TAU_P`, required with the arm on). A candidate in the shared namespace whose `scope` is not `shared` (written before the arm) is ignored. SPEC and MIXED requests, and every request with the arm off, take the single search.
- **Dependencies and Tier 1.** A shared entry depends on every chunk it was generated over (§E), so an edit to the writer product's own chunk also purges it: over-invalidation, counted by item 6.5. Each shared hit is promoted into Tier 1 under the requesting product's own key, and every such key is in `lru:t1keys:{entry_id}`, so one purge removes them all (a `make test-go` test shows it). `source_chunk_ids`, `t1_key` and `dataset_epoch` keep their meaning.
- **Start.** The gateway reads `SCOPE_ARM` and `REUSE_TAU_P` before it opens Redis. Any value other than `off` or `on`, or a missing `REUSE_TAU_P` with the arm on, stops it. Its start-up line shows `scope_arm=… tau_p=…` next to `mixed_lane=`, and `run_manifest.py` compares that arm with the records (§I).

Vector field: distance metric **COSINE**, `DIM` equals the embedding dimension in §F (they must not drift). Write-back on a full miss populates **both** tiers, tagged with `source_chunk_ids` (proposal §6.3).

**The gateway serves only a complete index (v0.20).** At start it creates `idx:cache` if it is missing and then waits until `FT.INFO` shows `indexing` 0 and `percent_indexed` 1 (`EnsureCacheIndex`; a wait of more than 10 s stops the gateway), because `FT.CREATE` indexes the existing `t2:*` hashes in the background and a search during that scan returns nothing, or another entry, with no error.

---

## E. Dependency map + invalidation event

**Authoritative map (Redis):** reverse index from source chunk to dependent entries.

```
KEY   dep:{chunk_id}   # SET of entry_id
KEY   entry:{entry_id} # HASH  (v0.17; built in item 4.1)
      t1_key            <string>       # the Tier-1 key this entry was written under
      source_chunk_ids  <json array>   # the chunks it was registered under
```

**Why `entry:{entry_id}` exists (v0.17).** The purge used to read `t1_key` from `t2:{entry_id}`. A write-back with no vector (the embedding failed) writes Tier 1 only, so that entry has no `t2:` record and its Tier-1 copy could not be purged. `entry:{entry_id}` is written at registration for every entry, with or without a Tier-2 record. Promoted Tier-1 keys are tracked in §D's `lru:t1keys:{entry_id}` instead (v0.19), because eviction must find them and `cache/` never reads `entry:*`. Like `dep:*`, it is never evicted: only the purge deletes it.

**Registration (v0.17).** After a write-back, whatever its two writes returned, the gateway calls `Register(entry_id, source_chunk_ids, t1_key, dataset_epoch)`. Before it writes, the writer applies the late rule (below, v0.18). Then it runs one transaction: `SADD dep:{c} entry_id` for each source chunk `c`, then `HSET entry:{entry_id} t1_key … source_chunk_ids …`. An entry with no sources writes `entry:{entry_id}` only. `Register` takes no context and waits while the queue is full: a registration that gave up on a cancelled client would leave an entry with no dependency record, and no purge could reach it. After shutdown, or when its Redis write fails, a registration is counted and logged, never dropped with no trace.

**Fast-path index (in-process, Go), as built in item 4.1 (v0.17).** One goroutine writes `dep:*` and `entry:*`; it takes registrations and invalidations from one buffered channel and handles them in arrival order. The in-process copy is an `atomic.Pointer` copy-on-write snapshot of the **invalidated `entry_id`s**, not a mirror of `dep:*`: Redis `dep:{chunk_id}` stays the authority for who depends on a chunk, so entries written by an earlier gateway process are purged too. The writer builds a new set and stores it **before** it deletes anything in Redis. **Hit path:** the gateway reads Redis first, then asks `Invalidated(entry_id)` (one atomic load and one map lookup). An entry that is invalidated is not served: on Tier 1 the request goes on to Tier 2; on Tier 2 the candidate is dropped before it is judged (§H, `invalidated_entry_id`). So a hit that could still see a purged entry also sees its tombstone. A tombstone lives as long as the process: entry IDs are never reused.

**Invalidation event (channel payload):**

```json
{
  "chunk_id": "policy-returns#chunk-2",
  "doc_id": "policy-returns",
  "change_type": "substantive",          // substantive (answer-changing) | cosmetic (answer-preserving)
  "new_text": "Returns are accepted within 14 days...",
  "dataset_version": "v3",
  "ts": "2026-07-23T10:00:00Z"
}
```

**Dataset epoch (⚠️ concurrency-critical, v0.18; built in item 4.2).** One integer in a **file**, never a Redis key. ADR-008: an epoch inside the keyspace rolls back with the data it guards, so it cannot see the rollback. The `dataset:epoch` key that earlier versions showed here is gone.

- **The file.** Its path is `DATASET_EPOCH_FILE`, and the path must be **absolute**: the gateway and `rag.server` run from different directories and must read one file. It holds one decimal integer **≥ 1** (a trailing newline is fine). **0 means "not read"** and is never a real epoch.
- **Who reads it.** `rag.server` reads it as the **first** step of every `Retrieve` and `Answer`, and stamps that value on the response (`dataset_epoch`, §B). The gateway reads it again at write-back. The dependency map's writer reads it once more when it handles a registration. Every read goes to the file; nothing is cached. A failed read gives 0 in Python and an error in Go.
- **Who advances it, and how.** Ingest advances it after it has written every chunk. The edit (item 4.4) advances it too. `advance` takes an exclusive lock on `<file>.lock`, writes N+1 to a temp file in the same directory, calls `fsync`, and renames it over the old file. A missing file becomes 1. A file that is not a valid integer ≥ 1 is an error and is never reset: a reset would make a stale stamp equal to the epoch again. Run it with `make epoch-advance` (`python -m rag.epoch advance`).
- **No epoch, no start.** `rag.server` and the gateway both refuse to start when `DATASET_EPOCH_FILE` is unset, empty or relative, names a missing file, or holds a non-integer or a value below 1. The check runs before Redis, the evaluation log or the port is opened. Each start-up line names the path and the value, so a run can show that both read one file.

**The write-back guard.** After `Answer` returns, the gateway reads the epoch and compares it with `Answer`'s `dataset_epoch`. **Any difference discards the write-back** (an older value is a mismatch too, not only an advance), **and so does a failed read** (it fails closed). A discarded write-back makes no `Put`, no `PutTier2` and no `Register`, and the record says `writeback_discarded: true` (§H). The client still gets the answer. Without this, a generation already in flight when its source chunk is edited writes back *after* the purge has run — resurrecting an answer derived from superseded text, with no trace. Completeness is therefore a property of the purge **and** the write path together, not of the purge alone. The guard compares `Answer`'s epoch, because `Answer` read the texts the answer was made from; `dataset_epoch_at_retrieval` in the record stays `Retrieve`'s.

**Two order rules.** A wrong order makes the guard pass on stale text, with no error.

1. `rag.server` reads the epoch **before** it reads the chunk texts. Read after, a retrieval that straddled an edit would carry the new epoch over the old text.
2. An edit writes the new chunk text **first**, then advances the epoch, then calls `Invalidate`. Advanced first, a retrieval between the two would read the old text under the new epoch. Item 4.4 built the edit (`rag/src/rag/edit.py`, the next block); item 4.2 provides the advance step.

**The late rule.** The guard can pass and an edit can still land before the registration. The edit's `Invalidate` then runs before the entry is in `dep:*`, cannot see it, and nothing would ever purge it. So the writer reads the epoch when it handles a registration. If the value differs from the registration's `dataset_epoch`, or the read fails, the writer tombstones the entry, purges it from both tiers, writes no `dep:` or `entry:` record, and counts it in `LateDiscards`. The gateway logs that count at shutdown. A late discard is in no request record. The window between the stale entry's write and the writer's purge is about a millisecond, and a hit on it could be served in that time. This is accepted, and `LateDiscards` measures it.

- `Retrieve` and `Answer` return the epoch **read at the start of the call** (§B).
- **There is no epoch check on the hit path.** The epoch is global, so a check there would refuse every entry after any edit. The purge and the tombstone own the hit path.
- **Under `mutation: on`,** any edit discards every write-back in flight, including generations over chunks the edit did not touch, because the epoch is global. These extra discards are expected and counted. **Under `mutation: off`** the epoch never advances, so a discard is a bug (§H, I13).

**Purge decision:** **`blind` only** — purge every `entry_id` in `dep:{chunk_id}`, dropping both the `t2:` record and its `t1_key` (§D). Guaranteed-complete: no answer over a changed source survives. Predictor-gated purging was removed by the scope reduction (it depended on the dropped learned predictor) and is future work (proposal §14).

**Purge steps (v0.17).** `Invalidate(event)` sends the event to the writer, which does, in order:

1. `SMEMBERS dep:{chunk_id}` — the entries that depend on the chunk.
2. Swap the snapshot to include them. `Invalidate` returns here, with the entry IDs: from this point every hit on them is refused.
3. For each `entry_id`: read `t1_key` from `entry:{entry_id}`, then run one Lua script (the one the trim runs, §D). Its candidate Tier-1 keys are the members of `lru:t1keys:{entry_id}`, the `t2:` record's `t1_key` and `entry:`'s `t1_key` (v0.19). It deletes each candidate **only if its `entry_id` field still names this entry** (a newer entry that reused a Tier-1 key survives), then `t2:{entry_id}`, `lru:t1keys:{entry_id}`, and `ZREM lru:entries entry_id`. Then `DEL entry:{entry_id}`.
4. `SREM dep:{chunk_id}` of the entries that were purged (v0.21; before, `DEL dep:{chunk_id}`). An entry whose purge failed stays in the set, so a second call, or a restarted gateway, finds it again. Redis deletes the set when it is empty.

An entry evicted earlier may still be listed in `dep:{chunk_id}`; purging it is a no-op for the tiers, and step 3 removes its `entry:` record. A Redis error on one entry is counted and logged (`PurgeErrors`), the entry counts as failed (v0.21), the tombstone stays, and the loop goes on. `Invalidate` after shutdown is an error and purges nothing. `Invalidate` returns after step 2. `InvalidateWait` (v0.21) returns after step 4, with a `PurgeResult`; after shutdown it returns the same error. How an edit reaches the gateway is the next block.

- `change_type` is recorded **for evaluation only** — it measures how often blind purge over-invalidates on answer-preserving edits (defined with the evaluation metrics). It is never used as a gate: trusting an edit's self-declared type would make completeness depend on the corpus author's labelling.
- `new_text` is carried on the event so a future gated variant needs no corpus round-trip, and so the writer can log what changed.

**Edit transport (v0.21, built in item 4.4).** An edit reaches the gateway in one call of `rag.edit.apply` (`python -m rag.edit --update-set FILE --edit-id ID --gateway URL`). The order is fixed in that one function, and a unit test pins it:

1. Embed the new text as a document, with the `search_document: ` prefix, the way ingest embeds. No side effect.
2. `HSET corpus::{chunk_id}` with the new `text` and `vector`, in one command. It refuses a missing key, and a stored `text` that is neither the edit's `before` nor its `after`: a re-run is allowed, a foreign change is not.
3. Advance the epoch (above).
4. `POST /invalidate` on the gateway.

**`POST /invalidate`.** The body is the invalidation event above (`chunk_id`, `change_type` and `new_text` matter; `doc_id`, `dataset_version` and `ts` are recorded). The reply comes **after the whole purge has finished**, so the caller learns whether it worked:

```json
{ "chunk_id": "policy-returns#chunk-2", "purged": ["<entry_id>"], "failed": [], "errors": [] }
```

`purged` and `failed` are sorted `entry_id` lists. `errors` holds a failed `SREM`. None of the three is ever `null`.

| Status | When |
| :--- | :--- |
| 200 | every dependent was purged and `errors` is empty |
| 500 | an entry failed, the `SREM` failed, or `dep:{chunk_id}` could not be read (nothing was purged); the body still has the result |
| 400 | the body is over 1 MB, is not one JSON object, has an unknown field, an empty `chunk_id`, or a `change_type` other than `substantive` or `cosmetic`. Nothing is purged |
| 403 | the caller is not on loopback. Nothing is purged |
| 405 | not `POST` |
| 503 | the gateway has no dependency map, or the map is closed |

The endpoint is never refused under `MUTATION=off`: refusing a purge would leave stale entries, and the arm is the operator's choice. `change_type` is checked and recorded, never a gate. The tool exits 0 only on a 200. On anything else it exits non-zero and names the chunk. By then the new text is written and the epoch has advanced; running the same edit again purges again, because a failed entry stayed in `dep:{chunk_id}`.

---

## F. Embedding service

```
POST /embed   { "text": "..." }
200           { "vector": [float32...], "dims": 768, "model": "<frozen-model-id>" }
```

- The embedding model is **frozen** early (proposal §12) — see `decisions.md` the frozen embedding model (**Decided and frozen 2026-08-15**: `nomic-embed-text`, `dims = 768`). It is **served by Ollama**, not by an in-process `sentence-transformers`/PyTorch stack, which would cost ~2 GB resident for a ~400 MB model.
- ⚠️ **This call sits on the hit path.** Every Tier-2 lookup pays an embedding round-trip, so this endpoint's latency directly bounds **μ_hit** — the load-conversion ceiling of proposal §3. Hit-path latency is reported **decomposed** into {Tier-1 lookup, embed, vector search, overlap check} rather than as a single total, so the share attributable to this call is visible.
- `dims` **must equal** the Tier-2 index `DIM` (§D) and be identical across all **five** cache configurations (proposal §9.2 pins one embedding model so comparisons isolate the reuse policy).

---

## G. Bypass classifier — not built, out of scope

**Removed in v0.25.** This section used to describe a demo-only keyword stub that routed a question to a live
source and answered `"cache": "BYPASS"`. **No such classifier was ever built**: the gateway runs none, sends no
`BYPASS`, and every request goes into Tier 1 and Tier 2. The bypass classifier is out of scope (`CLAUDE.md`, "Do not
reintroduce cut scope"): the frozen corpus holds no dynamic content (no price, stock or order status), so there is
nothing to route around the cache. If dynamic content is ever added, the classifier needs its own decision first,
because a classifier error would be a false-hit cause with no bucket in the evaluation. The letter G is kept so the
other section letters do not move.

---

## H. Per-request evaluation log  ⚠️ measurement-critical

**The evaluation log.** One **JSONL record per request**, appended by the gateway to `results/{run_id}/raw/requests.jsonl`. Written off the critical path. `request_id` (§A) is the join key to the `/ask` response and to judge verdicts.

Four evaluation metrics are **not computable without this record**: *decisions changed by provenance*, *% entering the cascade band*, *false hits by cause*, and the hit-path latency decomposition.

> **The answer store (v0.11, ADR-005).** The gateway keeps the **text** of every answer it serves,
> content-addressed, beside the log:
>
> ```
> results/{run_id}/raw/
> ├── requests.jsonl                 one JSONL record per request
> └── answers/
>     └── {answer_sha256}.txt        the answer exactly as served
> ```
>
> 1. **Name and bytes.** `{answer_sha256}` is the record's field, lowercase hex, 64 characters, plus
>    `.txt`. The file holds the **UTF-8 bytes of the served answer exactly**: no newline added, no
>    normalisation. The file's SHA-256 is its name. Readers match `^[0-9a-f]{64}\.txt$`, **verify the
>    hash when they read**, and ignore anything else. A `.answer-*.tmp` file is residue of a crash or of
>    a failed temp-file removal; readers ignore it.
> 2. **One file per distinct hash,** created once and never rewritten.
> 3. **Every path that serves text writes it:** TIER1_HIT, TIER2_HIT, and MISS, including a MISS whose
>    generation completed though the client left, and a coalesced follower. (An ABANDONED request,
>    rule 4, is one whose generation did not complete.) **A hit writes too**: the entry may predate the run, so
>    a hit can be the first time this run sees its text.
> 4. **No text, no file.** A record that served no answer (the log-only `cache` values SHED,
>    ABANDONED and GENERATION_FAILED, which §A's enum does not carry; or a Tier-1 lookup error) has `answer_sha256` equal to `""` and creates no file. `""` is **not** null.
>    An **empty answer is a real answer**: it hashes to
>    `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` and is stored as an empty file.
>    "Has an answer" means `answer_sha256 != ""`.
> 5. **The invariant. In a run that is not INCOMPLETE,** every record whose `answer_sha256` is non-empty
>    names a file in `answers/` whose bytes hash to that name, and **`answers/` holds no
>    `{answer_sha256}.txt` that no record names**. **Order:** the writer publishes the file before it
>    writes the line that names it (one writer, the file and then the line; nothing is fsynced, and on
>    macOS an `fsync` is not durable without `F_FULLFSYNC`). That is a property of the writer, **not
>    something a reader can check from `raw/`**, and it holds for a hash's first successful write: if
>    the first write failed and a later record with the same hash retried successfully, the first
>    record's line precedes its file. Admissibility turns only on the file existing at the end.
> 6. **INCOMPLETE.** A run is INCOMPLETE, and **not admissible**, if any of these holds when it ends:
>    records were dropped by a full buffer; a record's line failed to encode or write; a hash a record names has
>    **no file** at that moment (a write that failed and was not retried successfully); a record's
>    answer text did **not** hash to its `answer_sha256` (a call site set one without the other: a
>    defect, checked at a hash's first sighting and never cleared by a later retry); or the log failed to close cleanly. The gateway reports
>    this by **exit status and log at shutdown**. **Until the run manifest exists (`decisions.md`
>    P1) the verdict is not recorded in `raw/`**, so *the answers are recoverable from `raw/` alone*
>    holds, and *the run's admissibility is decidable from `raw/` alone* does not.
> 7. **What it proves.** That a file with the right hash exists for each named answer. For valid
>    UTF-8 the bytes also equal what the client decoded from the JSON response; invalid UTF-8 cannot
>    occur in a generated answer, because `AnswerChunk.text` is a proto3 `string` and protobuf-go
>    validates it on unmarshal, and a cached answer is a previously generated one.
>    It does **not** prove that the serving path sent the client the bytes it logged beyond the paths
>    the tests drive.
> 8. **Not covered.** The **retrieved chunk text** (the judge's SOURCE input) is not stored: the log
>    carries `retrieved_chunk_ids`, and the text is recoverable from the frozen corpus **only when
>    `mutation: off`**. Under `mutation: on` the text at serve time depends on
>    the ordered update set and the epoch it had reached: `dataset_epoch_at_retrieval` is logged, but
>    nothing in `raw/` yet records the update set with its epochs.
> 9. **Not published.** `experiments/results/*/raw/` is gitignored: it holds Amazon-PQA question text
>    (`query_raw`) and LLM answers grounded on PQA chunks, redistribution is not granted, and the
>    remote is public. `manifest.yaml` stays trackable.
>
> **What cannot be recovered even so:** a record skipped because it was logged after `Close` (F-F) or
> lost to a `Log`/`Close` race leaves neither a line nor a file, and is not counted. F-F is a
> `super-plan.md` finding with its own fix, the race is part of it per that finding's trail
> (`docs/work/2026-10-04-httpapi-tests/review.md`), and neither is widened by this change.

**v0.10 — the two band-shaped metrics, each with the expression that computes it (ADR-004):**
- ***% reaching the provenance check*** (`Final_Proposal.md` §9): among records with `similarity != null`, the share with `reuse_rule` ∈ {`namespace`, `composite`}. It is **1.0 by construction** once the unfiltered phase is retired, and it is kept as an **invariant check**: a gate re-added before the lane rule leaves `reuse_rule` empty on the requests it settles, and drops the share below 1.0. It is *not* `retrieved_chunk_ids != null`, which reads the same before and after the retirement and measures only retrieval availability.
- ***% entering the cascade band***: among records past Tier 1, the share with `entered_band: true`. Since v0.13 it is **the TIER2_HIT share plus the support refusals** (and any `NAMESPACE` alarm that cleared τ): compute it from `entered_band` alone, never by adding causes (see the `entered_band` note).

```json
{
  "request_id": "01J...",              // ULID, joins to /ask (§A)
  "run_id": "2026-11-18T14-03-02_cfg4_zipf1.1",
  "config_id": 4,                       // 1..5 (proposal §9.2)
  "mutation": "off",                    // off|on
  "support_gate": "on",                 // v0.14 — on|off, on EVERY record; the arm this gateway process ran
  "mixed_lane": "off",                   // v0.16 — on|off, on EVERY record; the MIXED arm this gateway process ran (ADR-016)
  "scope_arm": "off",                    // v0.37 — on|off, on EVERY record; the scope arm this gateway process ran (ADR-030)
  "search_scope": "namespace",           // v0.39 — none|cache|product|namespace, on EVERY record; what the Tier-2 search covered (ADR-036)
  "cache_writes": "on",                  // v0.39 — on|off, on EVERY record; off in configuration 1 and in the static-cache arm (ADR-036)
  "ts": "2026-11-18T14:03:02.481Z",

  "query_raw": "How long is the warranty period on the XPS 13?",
  "query_normalized": "how long is the warranty period on the xps 13",
  "t1_key": "t1:9f2c...",               // §D; lets a collision be detected post hoc
  "stratum": "B-within",                // A | B-within | B-cross | C | D

  "cache": "TIER2_HIT",                 // TIER1_HIT | TIER2_HIT | MISS
  "similarity": 0.91,
  "source_overlap": 0.80,               // null unless a same-namespace candidate cleared τ (v0.10)
  "entered_band": true,                 // a same-namespace candidate cleared τ — see the field note, v0.10
  "refusal_cause": "NONE",              // v0.13 — NONE = served; null = no candidate was judged; see below
  "support_lex": 0.94,                  // v0.13 — null unless the gate scored this candidate
  "support_numeric_ok": true,           // v0.13 — null unless the gate scored this candidate

  "retrieved_chunk_ids": ["policy-warranty-electronics#chunk-1"],
  "entry_sources": ["policy-warranty-electronics#chunk-1"],
  "entry_id": "01J...",

  "t_total_ms": 48.2,
  "t_tier1_ms": 0.3,
  "t_embed_ms": 11.4,
  "t_search_ms": 4.1,
  "t_overlap_ms": 0.1,
  "t_permit_wait_ms": null,             // null unless a permit was requested
  "t_generate_ms": null,                // null unless this request's own Answer call was attempted, successful or not (v0.12)

  "shed": false,
  "permit_queue_depth": 0,

  "dataset_epoch_at_retrieval": 7,
  "writeback_discarded": false,         // true iff this request's own write-back was discarded by the epoch guard (§E, v0.18)

  "answer_sha256": "3a71...",           // the answer's address in raw/answers/ (v0.11); "" when no answer was served

  "query_lane": "POLICY",               // v0.37 — SPEC | POLICY | MIXED from this request's own retrieval; null when none was derived (a Tier-1 hit)
  "hit_scope": "product",               // v0.37 — product | shared on a TIER2_HIT; null otherwise
  "write_scope": null,                  // v0.37 — product | shared for the entry a MISS wrote; null when it wrote none
  "no_answer": false,                   // v0.37 — true when the served answer is the fixed fallback sentence (§B)
  "shared_similarity": null,            // v0.37 — similarity of the nearest shared candidate; null when none was found
  "shared_refusal_cause": null          // v0.37 — refusal cause of the shared candidate; null when none was judged
}
```

> **A refused record (v0.13).** The same shape with a support refusal differs in these keys only:
>
> ```json
> { "cache": "MISS", "similarity": 0.91, "source_overlap": 0.80, "entered_band": true,
>   "refusal_cause": "SUPPORT", "support_lex": 0.21, "support_numeric_ok": false,
>   "candidate_entry_id": "01J...", "candidate_sources": ["policy-returns#chunk-1"],
>   "entry_id": "01K...",        // the entry the MISS wrote, NOT the candidate
>   "entry_sources": ["policy-warranty#chunk-1"] }   // = retrieved_chunk_ids, NOT the candidate's
> ```

> **A gate-off record (v0.14).** On the off-arm a candidate that cleared the namespace and τ is served
> without the gate, so the same shape as the served example differs in these keys only:
>
> ```json
> { "support_gate": "off", "cache": "TIER2_HIT", "refusal_cause": "NONE",
>   "support_lex": null, "support_numeric_ok": null }   // the gate did not run: null, not zero
> ```

> ⚠️ **`answer_sha256` is taken when the answer is served and cannot be reconstructed after the fact.**
> It is the `sha256` of the served answer text, and since v0.11 the text itself is kept at
> `raw/answers/{answer_sha256}.txt`, so it can be read back without the cache. The hash must still be
> taken at serve time rather than recomputed from a possibly re-generated answer: the Modelfile sets
> `temperature 1` (U8), so a second generation can be a different answer.
>
> ⚠️ **It is not, by itself, a judge verdict key.** A Tier-2 hit serves a cached answer to a *different*
> query byte for byte, so a true hit `(q1, A)` and a false hit `(q2, A)` share one `answer_sha256`; keyed on
> the answer alone they would collapse into one verdict and the false-hit rate would be biased toward
> whichever came first. **The verdict key (v0.28, item 5.1):**
>
> ```
> verdict_key = sha256( "vk1:" + ns(query_raw) + ns(product_id) + ns(answer_sha256) ), lowercase hex
> ns(s)       = <the byte length of s in UTF-8, in decimal> ":" <the UTF-8 bytes of s> ","   (a netstring)
> ```
>
> - **Inputs, in this order.** `query_raw` is the record's field as logged, never `query_normalized`.
>   `product_id` is the record's field, or `""` when the record has none (the key is `omitempty`). `answer_sha256`
>   is the record's 64-character field. The one question under two `product_id`s gets two keys.
> - **Why a netstring.** It cannot be split two ways, so no question text can fake a field boundary. The length is
>   in bytes, not characters.
> - **Pinned key.** `query_raw` = `Is the café mug 12 oz?` (22 characters, 23 bytes), `product_id` = `product-x`,
>   `answer_sha256` = the empty answer's hash. The hashed bytes are
>   `vk1:23:Is the café mug 12 oz?,9:product-x,64:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855,`
>   and the key is `d2f8597f95e17b78e95c3a62c7f4c2c229e25fe21bb544e5c45647200c5fbb41`. It was computed with
>   `printf`, `wc -c` and `shasum -a 256`, not with the harness, and `test_key_golden_value` in
>   `experiments/tests/test_judge.py` pins the same value.
> - Every input is on disk in `raw/`, so a key needs no cache. The judge's output stores the key (§I).
>
> ⚠️ **`similarity_only_decision` is RETIRED at v0.9.** It recorded what a fixed-threshold baseline *would* have decided, inline, because re-deriving it would have required replaying against cache state that no longer exists. It was produced by the unfiltered similarity-only cascade phase, and it is retired **with** that phase. *Decisions changed by provenance* is now a **cross-configuration join** of configurations 3 and 4 on `request_id`'s query identity — valid only on the **static-cache** arm, where both runs are guaranteed identical cache state, which is why retiring the unfiltered phase moves that arm into the non-negotiable list. A log written before the **1.3 commit** carries the old field — the code emitted it until then (ADR-004), so a log dated after v0.9 can still carry it; do not mix the two derivations in one figure.

Field notes:

| Field | Notes |
| :--- | :--- |
| `stratum` | Carried from the workload record (`data-card.md` §2). Enables the frontier to be reported per sub-stratum, which is what answers the product-ID objection |
| `t1_key` | Recording it lets the Tier-1 collision invariant be re-verified from run output, not only at corpus-freeze time |
| `answer_sha256` | **v0.11.** The SHA-256 of the answer text as served, lowercase hex, and the name of the file that holds that text in `raw/answers/`. `""` (not null) means no answer was served. See "The answer store" for the invariant and for what makes a run INCOMPLETE |
| `entered_band` | ⚠️ **v0.10 (ADR-004) restates it again: a same-namespace candidate cleared τ.** The band is [τ, 1], because `τ_high` is retired, so it no longer separates short-circuit hits from band hits — there is no short-circuit. ⚠️ **v0.13:** it **no longer equals the TIER2_HIT indicator**. The support gate can refuse a banded candidate, so `entered_band` is true on every TIER2_HIT and on every `SUPPORT` and `NOT_SCORED` refusal, and on a `NAMESPACE` record only when its similarity cleared τ. The invariant that used to guard the namespace is restated as I2′ under *Invariants* below. *History:* it first distinguished short-circuit hits from cascade-band hits. ⚠️ **v0.6 restates what this measures.** It was *"paid for retrieval — the rule's cost driver"*. Since the gateway issues retrieval (**concurrently with the embedding before v0.41, after it from v0.41**), every Tier-1 miss pays for retrieval whether or not it enters the band, so this now records **how often the rule consulted provenance** and no longer bounds what the rule costs. Read `t_overlap_ms` for the cost, and note it is wall-clock-concurrent with `t_embed_ms`. ⚠️ **v0.14:** on the gate-off arm the gate cannot refuse a banded candidate, so there `entered_band` again equals the TIER2_HIT indicator, apart from a `NAMESPACE` alarm that cleared τ. Report band share **per arm** |
| `refusal_cause` | **v0.9; the rules are v0.13 (ADR-009).** One value for every **judged** Tier-2 candidate: `NONE` (reuse was **served**) \| `SIMILARITY` \| `NAMESPACE` \| `SUPPORT` \| `NOT_SCORED` \| `CONTAINMENT`. **`null` means no candidate was judged**: a Tier-1 hit or lookup error, an embedding or retrieval failure, a retrieval with **no chunks**, an empty namespace, a search error, or a namespace that holds no entry. **Order, when more than one applies: `NAMESPACE` → `SIMILARITY` → `SUPPORT` / `NOT_SCORED` → `NONE`.** `NAMESPACE` is first because it is an alarm; the order cannot change a false-hit count, since false hits are served records and all carry `NONE`. `SUPPORT` is judged after similarity ∧ namespace and **not after containment**. `NOT_SCORED`: the RAG service sent chunk IDs with no evidence text (a pre-1.4 server), so the gate could not run; the request is **refused** (not served on an unchecked answer) and is **never** counted as `SUPPORT` or as the gate-off arm. **`CONTAINMENT` is never written** while θ is outside the served rule (super-plan F-K): it is **absent, not zero**, and no analysis may print a count of it. Without this field a support refusal is indistinguishable from a namespace refusal and the adopted gate's contribution cannot be attributed — the exact methodological gap this study records against the source paper's conjunctive reporting. ⚠️ **v0.10:** in configuration 4 the namespace is enforced **by the search, not by a refusal** (ADR-004). A request whose namespace holds no candidate is a MISS with no candidate, and **is not a `NAMESPACE` refusal** (it is `null`): coding it as one would turn a cold cache or an empty namespace into namespace refusals in *false hits by cause*. `NAMESPACE` is reachable only if the Redis filter and Go's check disagree, so **any `NAMESPACE` record is an alarm**. The namespace conjunct's effect is counted by the configurations 3 ⋈ 4 join **on the gate-off arm**, not by this field (v0.14: 3 ⋈ 4-off is provenance alone; 3 ⋈ 4-on mixes provenance with the support gate, see *Joins name their arm* below) |
| `reuse_rule` | **Extension field, named here at v0.10** (not in the example above). The rule variant that judged the Tier-2 candidate: `namespace` (SPEC, POLICY), `composite` (MIXED) or, **from v0.39,** `similarity` (configurations 3 and 3′: the nearest entry and τ, with no lane and no namespace, so `query_lane` is null and the cause can only be `NONE` or `SIMILARITY`). **Present iff a candidate was judged, refusals below τ included, so its presence is not a hit.** *% reaching the provenance check* is computed from it (ADR-004), so it must not be dropped as an optional extension |
| `support_lex` / `support_numeric_ok` | **v0.9; the null rules are v0.13.** The two gate arms, **reported separately and never summed**. `support_lex` is the fraction of the cached answer's content tokens present in the fresh evidence (a real `0` is a measurement; `null` is not); `support_numeric_ok` is the fail-closed numeric check. Both are set **only when the gate scored the candidate**, i.e. cause `NONE` or `SUPPORT`. Both are `null` when the candidate was refused before the gate (`SIMILARITY`, `NAMESPACE`), when it could not be scored (`NOT_SCORED`), when no candidate was judged, and **on the gate-off arm** (v0.14: the gate does not run, so there is nothing to score). **Null support fields do not name the arm; the `support_gate` key does** (next row), and the null fields are only a cross-check (invariant I7). On the gate-off arm the gate does not read evidence text, so a stale server (cause `NONE`, null support fields) cannot change what that arm serves, and rule 10 has nothing to check there. The query text is never an input to either arm |
| `support_gate` | **v0.14 (ADR-010).** `"on"` or `"off"`, on **every** record, never null, **no `omitempty`**: the arm of the support gate that this gateway process ran, read once from the environment variable `SUPPORT_GATE` at start (`on`, `off`, or unset meaning `on`; anything else stops the process before it opens Redis or the log). It is the **same field** that decided whether `Judge` ran the gate, so the label and the behaviour cannot differ. It is **constant across a run**. **Any other value, including `""`, is a defect** (invariant I7). It is meaningful for configurations **4 and 5** only, so **every rule that reads it also filters `config_id ∈ {4, 5}`**: configuration 3 will have no gate and will log cause `NONE` with null support fields, and labelling it `on` would break I7's on-clause in a healthy run (what configurations 1–3 write is left to the owner of F-K; recommended: `off`, meaning the gate did not run). Configuration 5 is defined with the gate on (I8). **A configuration-4 run is identified by `(config_id, mutation, support_gate)`.** **Reading an old log, by key presence** (logs carry no gateway SHA until P1): **`refusal_cause` absent and `support_gate` absent** = before the 2.3 commit `94ed44b`: no gate, no zero-chunk guard, the older meanings of ADR-009, and **neither arm** (never read as gate-on, never pooled with an off-arm log); **`refusal_cause` present and `support_gate` absent** = `94ed44b` up to the 2.4 commit: gate on, hard-wired; **`support_gate` present** = read it. An off-arm log is **not** a pre-2.3 log: they differ in the zero-chunk guard, in `similarity`, `reuse_rule` and `t_search_ms` on a zero-chunk retrieval, and in the five 2.3 keys. **v0.39:** configurations 1, 2, 3 and 3′ run with the gate off and the closed MIXED band, and the gateway enforces it at start (see *Configuration selection* below), so their records say `support_gate: "off"` and `mixed_lane: "off"`: the gate did not run and no composite key was used. Every rule that reads the key still filters `config_id ∈ {4, 5}` |
| `mixed_lane` | **v0.16 (ADR-016, item 4.5).** `"on"` or `"off"`, on **every** record, never null, **no `omitempty`**: the MIXED lane's arm that this gateway process ran. It is derived from the same `LaneBand` that the lane rule reads (`Classify`, for the query and for the write-back), so the label and the behaviour cannot differ. `on` is the band [0.20, 0.60) (`LANE_SIGMA_HI=0.60`); `off` is the closed band at 0.20, the default. Any other band, and an empty or unparseable `LANE_SIGMA` or `LANE_SIGMA_HI`, stops the process at start, before it opens Redis or the log. It is **constant across a run**. **A configuration-4 run is identified by `(config_id, mutation, support_gate, mixed_lane)`.** **Reading an old log:** a log with no `mixed_lane` key is from before v0.16 and reads as `off` (ADR-016), and any record with `reuse_rule == "composite"` in it disproves that reading. Hit rate, tier mix, band share and *false hits by cause* are reported **per MIXED arm** (ADR-016) |
| `scope_arm` | **v0.37 (ADR-030, item 6.0a).** `"on"` or `"off"`, on **every** record, never null, **no `omitempty`**: the scope arm this gateway process ran. It comes from the one field that steers the second search and the shared write, so label and behaviour cannot differ. A log from before v0.37 has no key and reads as `off`. `run_manifest.py` reads it from the records and from the start-up line (`scope_arm=` next to `mixed_lane=`) and refuses a pair that disagrees (ADR-010) |
| `search_scope` | **v0.39 (ADR-036, item 6.0).** `"none"`, `"cache"`, `"product"` or `"namespace"`, on **every** record, never null, **no `omitempty`**: what this gateway process's Tier-2 search covered. `none`: no search and no embedding (configurations 1 and 2). `cache`: the nearest entry over the whole cache (configuration 3). `product`: the nearest entry with the request's `product_id` (configuration 3′). `namespace`: the nearest entry in the query's namespace (configurations 4 and 5, and every run before v0.39). It comes from the one handler field that chooses the path, so label and behaviour cannot differ. It is **constant across a run** and agrees with `config_id` (invariant I16). It is what tells 3 from 3′, which are both `config_id` 3. **Reading an old log:** no `search_scope` key reads as `namespace`. All seven runs before v0.39 are of that kind |
| `cache_writes` | **v0.39 (ADR-036, item 6.0).** `"on"` or `"off"`, on **every** record, never null, **no `omitempty`**: `off` when this gateway process wrote nothing to the cache, that is in configuration 1 (no cache) and in the static-cache arm (`CACHE_WRITES=off`, item 6.5). It comes from the same field that skips every write, so a write-disabled record cannot be written by a run that wrote. The M15 join accepts only `off` runs. It is **constant across a run**. **Reading an old log:** no `cache_writes` key reads as `on` |
| `query_lane` | **v0.37.** `SPEC`, `POLICY` or `MIXED`: the lane derived from **this request's own retrieval**. Null when none was derived: a Tier-1 hit (it runs before retrieval), or a retrieval that failed or returned no chunks. An analysis gives a Tier-1 hit the lane of the MISS that wrote its entry (`scope_trial.py` does). **No `omitempty`** |
| `hit_scope` | **v0.37.** `product` or `shared` on a `TIER2_HIT`: which search served it. Null otherwise, a Tier-1 hit included. With the arm off it is always `product` on a hit. **No `omitempty`** |
| `write_scope` | **v0.37.** `product` or `shared`: the scope of the entry a MISS wrote. Null when the MISS wrote none: the write-back was discarded (`writeback_discarded`), the answer was the fallback (`no_answer`), or the request was shed, abandoned or failed. A coalesced follower carries its leader's value. **No `omitempty`** |
| `no_answer` | **v0.37 (ADR-029).** `true` iff the served answer is the fixed fallback sentence (§B). It is a MISS with `entry_id` `""`, `entry_sources` null and `write_scope` null, and **never a hit**. The answer text is in `raw/answers/` as for any answer, and the judge judges it. **No `omitempty`** |
| `shared_similarity`, `shared_refusal_cause` | **v0.37.** What the shared search found: the cosine similarity of the nearest shared candidate, and its one refusal cause (the same values as `refusal_cause`). Null when no shared search found or judged one: the arm is off, the request is not POLICY, the product search served, the category guard refused, the namespace was empty, or the entry was invalidated. **When the shared candidate is served, `similarity`, `refusal_cause`, `candidate_*` and `entry_*` describe it too**, so I3 and I4 hold; when it is not served they still describe the product-scope candidate. **No `omitempty`** |
| `t_*_ms` | Null where the stage did not run. ⚠️ **v0.41 (ADR-037):** in configurations 3, 3′, 4 and 5 `t_embed_ms` and `t_overlap_ms` are **serial**: the gateway embeds, then calls `Retrieve` with the vector, so `t_overlap_ms` holds **no embedding**. In configurations 1 and 2 the gateway embeds nothing, so `t_overlap_ms` holds the RAG service's one embedding. `t_overlap_ms` therefore means different things across configurations, and a log from before v0.41 (where the two ran concurrently and the service embedded once per search) must not share a latency figure with one after. Sum need not equal `t_total_ms` — the difference is reported as gateway overhead **only with the caveats in the `t_generate_ms` row, item (v)** (it is not a clean overhead). ⚠️ **v0.10:** `t_search_ms` is **one** namespace-scoped search, no longer the sum of a global and a scoped one. It is null **exactly when no search ran**: the embedding or retrieval failed, **the retrieval returned no chunks (v0.13)**, or the query's namespace resolved to the empty string. A search that ran and found nothing (a cold cache) or errored still carries its span, so a MISS can show `similarity: null` beside a non-null `t_search_ms`. It is not comparable across the 1.3 commit |
| `t_generate_ms` | **v0.12.** Non-null **iff this request's own `Answer` call was attempted**, whether it succeeded or not, for a record with a non-empty `cache`. **Null:** TIER1_HIT, TIER2_HIT, SHED, a request that left or failed **before it held a permit**, and **every coalesced follower** of any outcome (its closure never ran). **Non-null:** a MISS leader (the time `Answer` took, before write-back), a **GENERATION_FAILED leader** (the time until `Answer` returned its error), and an **ABANDONED** request that held a permit. On ABANDONED it is **censored**: at most the generation's true duration, because the gateway stops waiting first. Since v0.31 `rag.server` closes its Ollama request within about 50 ms of the cancel, but Ollama frees its one slot only after it has read the whole prompt, so after a cancel during the prefill the slot stays busy for the rest of that prefill (a whole prefill took 1.94 s for a 987-token prompt; trail `docs/work/2026-11-10-fl-cancel-and-rag-shutdown/`, design.md §4). In a log from before v0.31, `rag.server` kept generating after the cancel (F-L), and the value can be far below the slot's real hold. A few microseconds **indicates** the RPC never left (the client had already gone and `Acquire` took its fast path, or a queued request whose client left as a permit freed won the random `select` and was admitted with a dead context); a larger value **indicates** it reached `rag.server`, and **any threshold between the two is fixed by the analysis before it looks at the distribution** (never tuned after), **with the count of ABANDONED values between 1 ms and 100 ms reported beside any split and the split called unresolved if that count is not negligible (ADR-006)**. A cancel during a lazy connect can land between the two. **Reading it:** (i) **service-time and μ_gen statistics select `cache == "MISS" ∧ t_generate_ms != null`, never "the field is present" alone**: a MISS follower's value is always null and a MISS leader's is not, so this selects exactly the leaders that the field's presence selected before v0.12. (`coalesced` is a gateway extension field that §H does not define, and it is **absent**, never `false`, on a leader, so do not test `coalesced == false`.) That is necessary but not sufficient: a MISS that follows an ABANDONED request can absorb the rest of the orphan's prefill (since v0.31), or the rest of the whole orphaned generation (in a log from before v0.31, F-L open); (ii) **permit-occupancy statistics may select on presence**, since every attempt held the permit, **but `t_generate_ms` is a lower bound on a MISS's hold** (the permit is held through write-back, which the value excludes) **and no permit exists when admission is disabled**; (iii) filter on `!= null`, never `> 0`, because a duration under 1 µs is written as `0`; (iv) **a null on a GENERATION_FAILED record means a follower**, and **a null on an ABANDONED record is ambiguous** (left while queued, or a follower), because the extension field `coalesced` is set only on a served MISS; (v) the difference `t_total − Σ t_*` is **not a clean "gateway overhead"**: it no longer counts a failed generation's time (it did before v0.12), it is **understated** because `t_embed_ms` and `t_overlap_ms` run concurrently (**true before v0.41 only**; from v0.41 they are serial in configurations 3–5), and a MISS's write-back and a follower's wait on the leader land in it; (vi) **non-null no longer implies an answer was served** (ABANDONED and GENERATION_FAILED carry it with `answer_sha256 == ""`), and ⚠️ **`t_permit_wait_ms` is null on a fast-path request, after a request that queued and then left, and when admission is disabled**, so `t_permit_wait_ms != null` is **not** "a permit was held" and a mean over it is biased (ADR-006). **Not comparable across the F-H commit** for ABANDONED and GENERATION_FAILED records; logs carry no gateway SHA until P1, so take any run recorded after that commit |
| `similarity`, `reuse_rule` | **v0.13.** Also null / absent when the retrieval returned **no chunks**: a retrieval with no evidence cannot ground a hit, so the cascade stops before it derives a namespace, whatever `product_id` the request carries. Offline, a zero-chunk request reads as `retrieved_chunk_ids` null with `dataset_epoch_at_retrieval` non-null; a retrieval failure has both null |
| `candidate_entry_id`, `candidate_sources` | **Extension fields, v0.13** (not in the example). The Tier-2 entry that was **judged**, **present iff a candidate was judged** (so exactly when `refusal_cause` is non-null), refusals included. **`candidate_entry_id` is the presence marker.** `candidate_sources` is `omitempty`, so it is also absent when the judged candidate has no recorded sources (an entry written by a zero-chunk miss has none): test for `candidate_entry_id`, never for `candidate_sources`, to count judged candidates. They exist because of the next row |
| `invalidated_entry_id` | **Extension field, v0.17** (item 4.1; `omitempty`, so present only when set). Present **iff the request met an entry the dependency map had invalidated and did not serve it.** On Tier 1 the request goes on to Tier 2. On Tier 2 the candidate is **dropped before it is judged**, so `refusal_cause` is null, `candidate_entry_id` and `similarity` are absent for it, and I3 still holds. It names the **first** such entry the request met (Tier 1's, if both tiers met one). It is **never present under `mutation: off`**, because no event fires then and so no hit is refused. Under `mutation: on` a hit on an invalidated entry becomes a miss, and this key is how the analysis tells that miss from an ordinary one |
| `tier2_search_failed` | **Extension field, v0.20** (run rule 12; `omitempty`, so present only when set). Present **iff this request's Tier-2 search returned an error.** The request still degrades to a MISS, so every other field reads as an ordinary cold-cache miss (`cache` MISS, `refusal_cause` null, `entered_band` false) and this key is the only trace. The usual cause is `idx:cache` vanishing during the run: on this server any `FLUSHDB` or `FLUSHALL`, from any process, drops every search index. The gateway counts these records and reports the run INCOMPLETE (rule 12) |
| `sic` | **v0.43 (ADR-040, item 7.0a).** `"on"` or `"off"`, on **every** record, never null, **no `omitempty`**: the SIC arm this gateway process ran, from the one field that also decides whether a request waits for a similar running question. `SIC=on` is accepted only with `CONFIG_ID=5`, cache writes on and the scope arm off, so a configuration 1 to 4 record always says `off`. A log from before v0.43 has no key and reads as `off`. `run_manifest.py` reads it from the records and from the start line (`sic=`), and refuses a run whose two disagree, as for `scope_arm` |
| `sic_outcome` | **v0.43.** `omitempty`: present **only** when the request waited for a similar running question. `reused`: a `TIER2_HIT` after waiting for a leader. `alone`: the leader ended and left nothing this request could reuse, and it generated. `timeout`: the SIC wait (20 s in total) ran out, and the request went on as a normal miss. `left`: the client left while it waited (`cache` is `ABANDONED`). **A `TIER2_HIT` with `sic_outcome` `reused` holds waiting time in `t_total_ms`, so a hit-latency or μ_hit figure keeps only the records with no `sic_outcome`.** `coalesced` is false on them |
| `sic_wait_ms` | **v0.43.** `omitempty`: present only when the request waited for a leader. All its waits added together, in milliseconds. A request that waited again after a failed leader or an edit has one number for all of them |
| `timeouts` | **v0.43 (run rule 13).** `omitempty`: present only when a time limit ran out for this request. A list of `embed`, `retrieve` and `answer`. The request went on as a normal miss (`embed` and `retrieve`) or got the `502` of a failed generation (`answer`: `cache` is `GENERATION_FAILED`, never `ABANDONED`, and every request that shared the run carries the same mark). **A SIC wait that runs out is not here**: it is only `sic_outcome` `timeout` |
| `cache` `ABANDONED` | **v0.43 (finding F-D is fixed).** `ABANDONED` means **only** that this request's own client left: while it waited for a permit, while its generation ran, or while it waited for a similar running question. A live request is no longer filed as `ABANDONED`, or answered with an empty `200`, because the leader of its run left; it generates, or shares the new leader's run. A shed, a real LLM failure and a time limit are still shared by every request of the run |
| `t_search_ms` | **v0.43.** The **sum** of every Tier-2 search the request made. It is one search unless the request looked again (after waiting for a similar question), then the sum of the two. `t_overlap_ms` is also the sum when the request retrieved twice: the second retrieval, after an edit, reuses the first vector, so `t_embed_ms` stays one embedding |
| `entry_id`, `entry_sources` | ⚠️ **v0.13.** They name the entry that was **served or written**, **never the judged candidate on a refusal**. On a refused record they describe the new MISS entry (and when that request was then shed, abandoned, or failed to generate, or its write-back was discarded (`writeback_discarded`, v0.18), no entry was written, so `entry_id` is `""` and `entry_sources` is null), whose sources equal `retrieved_chunk_ids`, so a Jaccard or containment taken from `entry_sources` reads **1.0 on every support refusal** while `source_overlap` belongs to the candidate. **Any offline overlap or Jaccard must take the entry's sources from `candidate_sources`, or from `entry_sources` only where `cache == TIER2_HIT`** |
| `writeback_discarded` | **v0.18 (item 4.2).** `true` **iff this request's own write-back was discarded by the epoch guard** (§E): the epoch read at write-back differed from `Answer`'s `dataset_epoch`, or the read failed. **Leader only:** the write-back runs once, in the leader's closure, so a coalesced follower of a discarded generation reads `false` and the discard is counted once. The record is a `MISS` and then has **`entry_id` `""` and `entry_sources` null**, for the leader and for every follower that shared the generation, because no entry was written. The client still got the answer, and the HTTP response still lists its sources. A *late* discard (the epoch advanced after the guard passed, §E) is in no record: the dependency map counts it in `LateDiscards` and the gateway logs the count at shutdown. Under `mutation: on` a nonzero count is expected after an edit (the epoch is global), so count it and do not read it as a defect; the analysis decides how to count such a request (item 4.4) |

**Invariants (v0.14)** — each is a check on a finished log, and a run that breaks one is wrong:

- **I1** unchanged: `reuse_rule` is present on every judged candidate.
- **I2′** (replaces ADR-004's I2): `refusal_cause == "NAMESPACE"` never occurs in a healthy run. And `entered_band ∧ cache ≠ TIER2_HIT` implies `refusal_cause ∈ {SUPPORT, NOT_SCORED, NAMESPACE}`.
- **I3** `refusal_cause ≠ null` ⇔ `similarity ≠ null` ⇔ `reuse_rule` present ⇔ `candidate_entry_id` present.
- **I4** `refusal_cause == "NONE"` ⇔ `cache == "TIER2_HIT"`.
- **I5** `support_lex` and `support_numeric_ok` are both null or both non-null; non-null implies cause ∈ {`NONE`, `SUPPORT`}; cause `SUPPORT` implies non-null. *(v0.14: the v0.13 parenthetical "until item 2.4's gate-off arm" is removed. The gate-off arm never writes `SUPPORT`, so nothing relaxes: it writes cause `NONE` with both fields null.)*
- **I6** `refusal_cause == "CONTAINMENT"` never occurs.
- **I7 (v0.14), the arm.** `support_gate ∈ {"on", "off"}` on every record, and constant across the run. `support_gate == "off"` ⇒ both support fields are null **and** the cause is neither `SUPPORT` nor `NOT_SCORED`. `support_gate == "on" ∧ config_id ∈ {4, 5} ∧ refusal_cause == "NONE"` ⇒ both support fields are non-null. It catches a run labelled with the wrong arm, whenever the run has at least one Tier-2 hit or `SUPPORT` / `NOT_SCORED` record. The configuration filter is not optional: a configuration with no gate logs `NONE` with null support fields (see the `support_gate` row).
- **I8 (v0.14, restated v0.39).** `config_id == 5` ⇒ `(support_gate, mixed_lane)` is one of ADR-016's three arms: (off, off), (on, off) or (on, on). ADR-033 made configuration 5 take configuration 4's chosen arm, so the v0.14 text, "`config_id == 5` ⇒ `support_gate == "on"`", has been stale since then and is withdrawn. A record that says otherwise is a mislabelled run and an analysis rejects it. I8 and I11 are one rule from v0.39.
- **I9 (v0.14), the cold start (rule 11).** In a run that started on a cache it wrote itself, every `entry_id` on a `TIER1_HIT` or `TIER2_HIT` record, and every `candidate_entry_id`, equals the `entry_id` of some `MISS` record in the same `requests.jsonl`. Compare as **sets**, not in order: a hit can be logged before the MISS that wrote its entry. A run that violates I9 met an entry it did not write. It rests on how an `entry_id` flows: minted once on a miss, kept by both tiers and by the Tier-1 promotion, logged on the MISS record (a coalesced follower included) and on hit records, and as `candidate_entry_id`. **Two limits:** it cannot see old entries that are never touched, which matters only once capacity is bounded; and a MISS record that never reached the log (super-plan F-F: a request still in flight at SIGTERM can vanish with `Dropped()` at 0) can leave an entry that no record names, so a hit on it near the end of a run is a false alarm: read the offending id before concluding. **A MISS leader whose client left is not such a case:** its record is still a MISS and still names the entry (the write-back closure logs its errors and always returns the generation), so I9 holds for it, and a violation must not be put down to F-J.
- **I10 (v0.16), the MIXED arm.** `mixed_lane ∈ {"on", "off"}` on every record, and constant across the run. `mixed_lane == "off"` ⇒ no record has `reuse_rule == "composite"`. It catches a run labelled with the wrong arm, whenever the run has at least one judged candidate in the MIXED lane. The label and the lane rule read the same `LaneBand`, so a healthy gateway cannot break it.
- **I11 (v0.16, restated v0.39).** Folded into I8. It said `config_id == 5` ⇒ `mixed_lane == "on"`, which ADR-033 withdrew with the gate's half; the arm of configuration 5 is I8's.
- **I12 (v0.16, extended v0.39).** `config_id ∈ {4, 5} ∧ support_gate == "off"` ⇒ `mixed_lane == "off"`. This is ADR-016's three arms: gate off and MIXED off, gate on and MIXED off, gate on and MIXED on. A record that says otherwise is a mislabelled run and an analysis rejects it. **Since v0.39 the gateway also checks I12 at start** for configurations 4 and 5 and stops on a violation, because `CONFIG_ID` now chooses the path (*Configuration selection* below). It is still a check on a finished log as well.
- **I13 (v0.18), the epoch guard.** `mutation == "off"` ⇒ `writeback_discarded` is never `true`. Under `off` no edit runs, so the epoch never advances and no write-back can be stale. A `true` here means the two services read different files, or the epoch file could not be read (Python then stamps 0), or the epoch was advanced by hand. The run is wrong, and an analysis rejects it. Also, `writeback_discarded == true` ⇒ `entry_id == ""` and `entry_sources` is null.
- **I14 (v0.37), the scope arm.** `scope_arm ∈ {"on", "off"}` on every record, and constant across the run. `scope_arm == "off"` ⇒ no record has `hit_scope == "shared"` or `write_scope == "shared"`, and `shared_similarity` and `shared_refusal_cause` are null. It catches a run labelled with the wrong arm, whenever the run has a shared hit or write.
- **I16 (v0.39), the search scope and the write mode.** `search_scope ∈ {"none", "cache", "product", "namespace"}` and `cache_writes ∈ {"on", "off"}` on every record, and both constant across the run. `search_scope` agrees with `config_id`: 1 and 2 ⇒ `none`, 3 ⇒ `cache` or `product`, 4 and 5 ⇒ `namespace`. `search_scope == "none"` ⇒ no record is a `TIER2_HIT` and every `similarity`, `refusal_cause` and `t_embed_ms` is null; `config_id == 1` ⇒ no record is a `TIER1_HIT` either, and `cache_writes == "off"`. `cache_writes == "off"` ⇒ every `MISS` has `entry_id` `""`, `entry_sources` null and `write_scope` null. It catches a run whose label and path came apart, whenever the run has at least one request of the kind it names. (The number I14 was taken by the scope arm at v0.37.)
- **I15 (v0.37), the fallback.** `no_answer == true` ⇒ `cache == "MISS"`, `entry_id == ""`, `entry_sources` null and `write_scope` null. And `no_answer == true` ⇒ no later record has that `answer_sha256` on a hit, because nothing was stored under it.

**Configuration selection (v0.39, ADR-019, ADR-033, ADR-034, ADR-036; item 6.0).** `CONFIG_ID` chooses the served path as well as the label. The paths:

| `CONFIG_ID` | Path | `search_scope` | Tier-1 read | Embedding | Writes on a miss | Invalidation |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `1` | no cache: every request generates | `none` | no | no | none | no |
| `2` | Tier 1 only | `none` | yes | no | Tier 1, LRU touch, trim | no |
| `3` | similarity alone: the nearest entry of the whole cache, and τ | `cache` | yes | yes | both tiers | no |
| `3p` (3′) | similarity within the product: the nearest entry with the same `product_id`, and τ | `product` | yes | yes | both tiers | no |
| `4` | the served rule, in ADR-016's three arms | `namespace` | yes | yes | both tiers | no |
| `5` | configuration 4's chosen arm, plus invalidation | `namespace` | yes | yes | both tiers, and `Register` | yes |

`3p` gives `config_id` 3, so a record of 3′ says `config_id: 3, search_scope: "product"`. Every configuration retrieves, and generates through coalescing and admission with the retrieved chunk IDs, so answers differ between configurations only by a cache decision. In configurations 3 and 3′ a candidate is judged by `similarity ≥ τ` alone and the gate does not run; the containment counterfactual (`source_overlap`) is still computed when retrieval returned chunks. Configurations 1 to 4 have no dependency map, no hit-path tombstone check, no epoch guard, and `/invalidate` answers `503` for them; configuration 5 has all four. How `(3, on)` gets its edits is item 6.5's design.

The gateway stops at start, before it opens Redis, the RAG connection or the log, and names the variable and the value, when:

- `CONFIG_ID` is not exactly `1`, `2`, `3`, `3p`, `4` or `5` (`0`, `6`, `3P`, `3'`, ` 3` and set-but-empty included), or is unset while `RUN_ID` is set. Unset with `RUN_ID` unset or empty is a functional run, as `make dev` is, and means `5`.
- the configuration is 1, 2, 3 or 3′ and `SUPPORT_GATE` is not unset or `off`, or the MIXED band is not the closed one, or `SCOPE_ARM` is not `off`. They run with the gate off and MIXED off.
- the configuration is 4 or 5, `SUPPORT_GATE` is `off` and the MIXED band is open (I12). Configuration 5 takes any of ADR-016's three arms.
- `CACHE_WRITES` is not `on` or `off` (unset means `on`), or is `on` with configuration 1. Configuration 1 always runs with writes off.
- `idx:cache` has no `product_id` attribute (§D).

The start log has one more line, `config_id=<1..5> search_scope=<none|cache|product|namespace> cache_writes=<on|off>`, printed after the handler has been set and read back from it. `run_manifest.py` compares `search_scope` and `cache_writes` from it with the records, as it does for `scope_arm`. **3 and 3′ are never pooled:** `run_manifest.py` puts both keys in `arms`, and `point_metrics.py` labels a run with `config_id` 3 and `search_scope` `product` as `"3p"`, the label `select_point.py` reads.

The start log has one more line since **v0.43**: `gateway: sic=<on|off> time_limits=<on|off>`, printed after the config line and read back from the handler (`SICName()`, `TimeLimitsName()`). `run_manifest.py` reads `sic` from it as an optional value. `time_limits` is `on` when the embedding, retrieval and answer limits are set (the demo, or `TIME_LIMITS=on`) and `off` otherwise (a measured run): a stray `TIME_LIMITS=on` in a measured run shows here, and a limit that then runs out makes the run INCOMPLETE (rule 13).

**Offline reading rules (v0.14).** *% entering the cascade band* is computed from `entered_band` alone, **per arm**. The proposal's refusal rate (`Final_Proposal.md` §9) needs a denominator: records with cause in {`SUPPORT`, `NONE`} and `source_overlap ≥ θ_run`, **`support_gate == "on"` and `config_id ∈ {4, 5}`**, with `NOT_SCORED` excluded. Without the arm filter, off-arm `NONE` rows enter with zero refusals and the rate is diluted with no error. θ_run and τ_run are **not in `raw/`** until the P1 manifest exists. A `NOT_SCORED` count is a count of a broken instrument, not of a gate decision. Hit rate, tier mix, band share and *false hits by cause* are reported **per arm** — per support-gate arm and, since v0.16, per MIXED arm — never pooled.

**Joins name their arm (v0.14).** *Decisions changed by provenance* is a configuration 3 ⋈ 4 join, and configuration 4 is now two arms. **3 ⋈ 4-off is provenance alone; 3 ⋈ 4-on mixes provenance with the support gate.** A join on `config_id` alone pools both and gives a plausible wrong number. A per-request join **between** 4-off and 4-on is valid only on the **static-cache arm** (item 6.3): online, a refusal causes a different write-back, so the two caches drift apart. Online, compare the two arms in aggregate only (hit rate, false-hit rate). Nothing is lost if a join is built later, because every record carries `support_gate`. Since v0.16 configuration 4 has three arms (ADR-016): gate off and MIXED off, gate on and MIXED off, gate on and MIXED on. A join names both arms. **Since v0.39 the 3 ⋈ 4 join is a script:** `make provenance-join RUNS="<a> <b>" DIGESTS="<files>"` (`experiments/scripts/provenance_join.py`, metrics M15). It reads write-disabled runs only (`cache_writes: "off"`, `mutation: "off"`), side A being configuration 3 or 3′ and side B configuration 4, and it refuses a run whose arms change between records, an identity `(query_raw, product_id)` seen twice in a run, and two runs whose cache digests at start (`make cache-digest`) differ or are fewer than two. Its output names both arms.

> **Run rule 10 — Tier-2 evidence (v0.13).** A run with **any** record whose `refusal_cause` is `NOT_SCORED` is **not admissible**: some request reached the gate with chunk IDs and no evidence text (a stale RAG server), so the Tier-2 hit rate describes the server and not the rule. This can be decided from `raw/` alone, which is why it is not folded into rule 6 (a closed list of writer failures, computed at shutdown from the writer's counters). The gateway also writes one ERROR line to its process log at the first `NOT_SCORED`. Two facts belong beside it: misaligned texts never become `NOT_SCORED` (`ragclient` turns them into a retrieve error, so the cause is `null`), and chunks whose texts are empty strings *are* scored, get a low `S_lex`, and read as `SUPPORT`. Only `make seam-check` catches either. **Rule 10 applies to the gate-on arm only (v0.14).** On the gate-off arm `NOT_SCORED` is never written, because the arm does not read evidence text; and since the only reader of `Texts` is the gate, a stale server cannot change what that arm serves, so there is nothing for the rule to guard there. This is a property, not a gap, and `TestSupportGateOffDoesNotReadEvidence` pins it.

> **Run rule 11 — a measured run starts on a cache it wrote itself (v0.14).** The gate-off arm writes Tier-2 entries and Tier-1 promotions that no gate checked, and they stay in Redis after the process ends. A later gate-on process serves them as `TIER1_HIT`, which runs no rule, while its records say `support_gate: "on"`; the reverse direction inflates the hit rate; and an off-then-off warm start has the same fault. **The rule is about the start state, not the arm,** because the arm that wrote a foreign entry can never be known, not even with P1's manifest. So **a measured run starts with `t1:`, `t2:`, `lru:`, `dep:` and `entry:` empty** (never `corpus:`), by `make cache-reset` (`experiments/scripts/cache_reset.py`, v0.21). It deletes those five prefixes by `SCAN` and `UNLINK`, never `FLUSHDB`, and refuses while a gateway port (8080, 18080 or 18081) is listening. After it, it checks that the five prefixes are empty and that the `corpus:` count and `FT._LIST` have not changed. (`loadgen_footprint.py flush-cache` deletes only `t1:`, `t2:` and `lru:` and refuses while `dep:` or `entry:` exist, so it is no longer the tool for a run.) **Not `make demo-reset`:** it runs `FLUSHALL`, restores `data/` from git and re-ingests the corpus, so it is for demos only and would delete `corpus:` (and, after Phase 4, `dep:` and `entry:`). **Exceptions:** the static-cache arm (item 6.3), which fills its cache on purpose and is not decided here, and a warm-up done through the same gateway process inside the run (its MISS records are in the log). **A run that violates invariant I9 is not admissible**, and I9 is the check: it needs only `raw/`. Nothing blocks a start; the gateway prints the rule at start. Deleting `t2:` alone would leave dependency sets pointing at nothing, so the reset takes all five prefixes (item 4.4, v0.21).

> **Run rule 12 — no Tier-2 search error (v0.20).** A run with **any** record that has `tier2_search_failed` is **not admissible**. A failed search degrades to a MISS that looks like a cold-cache miss, so the run would read as a colder cache and a lower `h`, with nothing to say why. This can be decided from `raw/` alone. The gateway also counts the marked records (`Tier2SearchFailures`) and reports the run INCOMPLETE at shutdown, beside the writer failures of rule 6, naming the count. The usual cause is another process's `FLUSHDB` or `FLUSHALL` on the shared Redis: it drops `idx:cache`, and `PutTier2` then writes hashes that nothing indexes until the gateway restarts. The gateway cannot prevent that, so the rule makes it visible. A failed search that is rare and has another cause voids the run in the same way: the run is repeated under a new `run_id`.

> **Run rule 13 — no time limit ran out (v0.43).** A run with **any** record that has `timeouts` is **not admissible**. A request whose embedding or retrieval ran out of time goes on as a normal miss, so it looks like one and lowers the hit rate with no error; a generation that ran out is a `502` that looks like a failed model. This can be decided from `raw/` alone. The gateway also counts the marked records (`TimeLimitRecords`) and reports the run INCOMPLETE at shutdown, beside rule 6's writer failures and rule 12, naming the count. The three limits are **off in a measured run** unless `TIME_LIMITS=on`, because one slow call after the models load (an embedding of 19.9 s was recorded) would otherwise void a run that is still right. Phase 7's overload runs may need another rule, which their own pre-registration entry would set. A SIC wait that runs out is only `sic_outcome` `timeout` and does not void a run.

> `raw/` is write-once, so `requests.jsonl` **and every file under `answers/`** are immutable once a
> run completes. A run id is never reused: the gateway creates `requests.jsonl` exclusively and then
> `answers/` (non-recursively) and **refuses to start** if either already exists.

---

## I. Run manifest, reference set and judge output  ⚠️ measurement-critical

**New at v0.28 (ADR-022, item 5.1).** Three things sit beside the evaluation log and are not part of it: the run's
manifest, the reference set that the judge compares answers with, and the judge's output. The gateway writes §H and
does not change. Everything here is written by scripts under `experiments/`, offline. Nothing in `gateway/` or `rag/`
imports them. The words are defined in `metrics.md`.

```
experiments/
├── judge/                            tracked: the frozen judge (ADR-022)
│   ├── prompt-v1.txt
│   └── judge-v1.json
├── references/{split}/               gitignored: holds question text and PQA-grounded answers
│   ├── index.jsonl
│   ├── answers/{reference_sha256}.txt
│   └── version.json
└── results/{run_id}/
    ├── manifest.yaml                 tracked: no question or answer text
    ├── raw/                          §H: write-once, gitignored
    └── judge/                        gitignored, written once
        ├── verdicts.jsonl
        ├── records.jsonl
        └── summary.json
```

### `manifest.yaml`

Written by `make run-manifest RUN_ID=… GATEWAY_LOG=… SPLIT=…` after the gateway has stopped. It is written once and
never edited: a wrong run gets a new `run_id`. The keys come in this order.

```yaml
manifest_version: 1                      # 2 when the run has pressure samples (v0.40); the keys marked v0.40 below exist only then
run_id: <the run folder's name>
written_at: '<UTC, ISO 8601>'
gateway: {git_sha: <40 hex>, dirty: <bool>}
arms: {config_id: 4, mutation: 'off', support_gate: 'on', mixed_lane: 'off', scope_arm: 'off', search_scope: 'namespace', cache_writes: 'on'}   # scope_arm from v0.37; search_scope and cache_writes from v0.39
envelope: 'ENVELOPE server_pid=… runner_pid=… version=0.40.19 np=1 ctx=8192 total_slots=1 n_ctx_slot=8192 blob=sha256-…'
redis: {redis_version: <string>, rdb_last_save_time: <int>}
corpus: {dataset_version: v1, snapshot_digest: a5708fefa62cec0aef5505e9e5242bc04bf351fd02a2efb5da54a98f211bb2e4}
workload: {file: data/workload-v1-validation.json, sha256: <64 hex>, K: 622, frozen_cache_capacity: 156}
cache: {capacity: 156, tau_run: <float>, theta_run: <float>}
retrieval: {retrieval_version: adr-021, retrieve_py_sha256: <64 hex>, top_k: 5}
generator: {model: qwen3.5:2b-q4_K_M, digest: <64 hex>, num_ctx: 8192, think: false, temperature: <float>, prompt_sha256: <64 hex>}
records: {count: <int>, by_cache: {MISS: <int>, TIER1_HIT: <int>, TIER2_HIT: <int>}}
pressure: {file: pressure.jsonl, samples: <int>, levels: {'1': <int>, '2': <int>, '4': <int>, unread: <int>}, first_at: '<UTC>', last_at: '<UTC>', max_gap_s: <float>, covers_run: <bool>, green: <bool>}   # v0.40, version 2 only
admissibility: {rule_6: <bool>, rule_10: <bool>, rule_12: <bool>, i9: <bool>, green: <bool>, admissible: <bool>}   # green: v0.40, version 2 only
```

| Key | Read from | Rule |
| :--- | :--- | :--- |
| `run_id` | the folder name | Equals the `{run_id}` in the gateway log's `evaluation log -> …/{run_id}/raw/` line. A log of another run stops the write |
| `gateway` | `git` | `git_sha` is HEAD. `dirty` is true when `gateway/` or `rag/src/` differs from HEAD (untracked files count) |
| `arms` | the records | All are read from `raw/requests.jsonl` (ADR-010); a fifth, `scope_arm`, joins from v0.37, and a sixth and seventh, `search_scope` and `cache_writes`, from v0.39. Each is left out when no record carries it (a run from before it), but a run whose records have it must have it in the start-up line too, and the two must agree. Every record must agree, and a record without a key stops the write. The environment is never the source |
| `envelope` | `env_check` | The `ENVELOPE` line of the live runner (ADR-003). Every frozen value is checked first, and a failure writes no manifest |
| `redis` | `INFO` | `redis_version` and `rdb_last_save_time` (ADR-007) |
| `corpus` | `data/{dataset_version}-freeze.json` (v0.38; a `v1` run reads `data/v1-freeze.json`) | `dataset_version` and `snapshot_digest`. `dataset_version` is the `DATASET_VERSION` the run names |
| `workload` | the split file, and `run_files.<split>` of `data/{dataset_version}-freeze.json` | `file` is relative to the repository. `sha256` is the file's. `K` is `k_distinct_queries` and `frozen_cache_capacity` is `cache_capacity` |
| `cache` | the gateway's start log | `capacity` from `cache_capacity=`, `tau_run` and `theta_run` from `tau=… theta=…` |
| `retrieval` | `rag.config`, `retrieve.py` | `retrieval_version` is `RETRIEVAL_VERSION`, which every ADR that changes retrieval bumps (`adr-021` is the first value). `retrieve_py_sha256` is the sha256 of `rag/src/rag/retrieve.py`. `top_k` is `TOP_K` |
| `generator` | `/api/tags`, `/api/show`, `rag.config`, `generate.py` | Six fields: `model`, `digest`, `num_ctx`, `think`, `temperature` (the Modelfile's), `prompt_sha256` (from v0.37 the sha256 of `generate.prompt_sha256()`: the system text, a NUL byte, then the user template. Before it, the template alone). One function builds this block for the manifest and for the reference set's `version.json`, so the two always have the same keys |
| `records` | the records | `count`, and the count of each `cache` value |
| `pressure` | `pressure.jsonl` | **v0.40, version 2 only.** The memory-pressure samples of the gateway's run, one `{"t": <UTC ISO 8601>, "level": 1 \| 2 \| 4 \| null}` line about every 15 s, written beside `raw/` by the sweep driver while the gateway runs. `levels` counts each level (`null`, or any level that is not 1, 2 or 4, is `unread`). `covers_run`: the first sample is at or before the earliest record `ts`, the last is at or after the latest record `ts`, and no two samples are more than 60 s apart (four intervals). The times are compared as UTC times: `ts` is RFC 3339 with nanoseconds. `green`: it covers the run and every level is 1, so an unread level, a gap and a sample of 2 or 4 each make it false. The judge's own readings are **not** here: they stay in `judge/summary.json` (`pressure_readings`) and stop the judge at 4 |
| `admissibility` | the records, the gateway log | Each rule is `true` when it holds. `rule_6`: the log has an end line and none of three bad lines (a killed gateway leaves neither kind, so both are needed). The end line is, from v0.37, `gateway: run ended cleanly`, which the gateway prints **last** and only when the server stopped by `Shutdown`, every request finished, the dependency map closed with nothing dropped or failed, and the log closed complete; a log written before commit `29da622` has `shutting down, flushing the evaluation log` instead. (`29da622` renamed that line to one printed when shutdown *starts*, so rule 6 held for no run until v0.37; a second Ctrl-C after it loses records with no INCOMPLETE line.) The bad lines are `THIS RUN IS INCOMPLETE`, `WARNING requests still in flight` and `the dependency map is INCOMPLETE`. `run_manifest.py` keeps both lists, and a pytest checks the gateway still prints each current one. `rule_10`: no `NOT_SCORED`. `rule_12`: no `tier2_search_failed`. `i9`: every hit's `entry_id` and every `candidate_entry_id` is the `entry_id` of some MISS, compared as sets. **v0.40, version 2 only:** `green` is the `pressure` block's `green`. `admissible`: all four, and from version 2 `green` too, so a run whose gateway ran in yellow or red, or whose samples do not cover it, is not admissible. A version-1 manifest has no `green` and reads as before |

- `mutation`, `support_gate` and `mixed_lane` are strings. YAML 1.1 reads a bare `on` or `off` as a boolean, so the
  writer quotes them. A reader compares strings.
- **Version 2 (v0.40).** `make run-manifest … PRESSURE=<pressure.jsonl>` writes `manifest_version: 2`, with a `pressure`
  block just before `admissibility`. Without `PRESSURE` the manifest is version 1, exactly as before, and a version-1
  manifest is never asked for the new keys. `make run-manifest` always passes `--require-pressure`, so it **refuses** a
  `RUN_ID` that does not end in `-explore` and has no `PRESSURE`: a run that may be cited carries its samples. The check
  requires `pressure.samples`, `pressure.covers_run`, `pressure.green` and `admissibility.green` of a version-2 manifest.
  Readers: `run-manifest-check`, `judge.py`, `point_metrics.py` and `select_point.py` (through `admissible` only), the sweep
  driver and `headline_b.py`.
- `admissible: false` is a fact a manifest can hold. It is not a malformed manifest. `make judge` refuses it.
- `make run-manifest` refuses while `:8080` listens, and when `manifest.yaml` exists. It always compares the log's
  `support_gate`, `mixed_lane`, (from v0.37) `scope_arm` and (from v0.39) `search_scope` and `cache_writes` with the records', because the manifest has no field for them.
- `make run-manifest-check RUN_ID=… [GATEWAY_LOG=…]` fails on any of these:
  - a missing field (null counts as missing; `false`, `0` and `""` are values);
  - a `run_id` that is not the folder's, or an `envelope` that does not start with `ENVELOPE `;
  - records that differ among themselves on an arm, or an arm that differs from the manifest's;
  - a `records.count` that is not the file's;
  - with `GATEWAY_LOG`: a log of another run, or a `support_gate` or `mixed_lane` that differs from the records'.

### The reference set

`make judge-references SPLIT=validation` writes one **reference** per distinct `(question, product_id)` of the split:
the gold evidence and the question, answered by the **reference writer** with the served prompt (ADR-023: `qwen3.5:4b-q4_K_M`
at `temperature 0`, pinned in `experiments/judge/reference-writer-v1.json`; the served generator is not used), generated once and stored. *Gold evidence*
is every chunk of the query's `doc_ids`, in `doc_ids` order and ordinal order, read from frozen `v1`. It is passed as
`retrieved_chunk_ids` (§B), so the answer does not depend on what the system retrieved. One reference set serves every
configuration of its split.

| File | Holds |
| :--- | :--- |
| `answers/{reference_sha256}.txt` | The reference text exactly as returned. The name is the sha256 of its UTF-8 bytes |
| `index.jsonl` | One row per reference, in workload order, keys sorted: `qa_id`, `question`, `product_id` (`""` when none), `stratum`, `answerable`, `gold_doc_ids`, `chunk_ids` (the IDs passed, in order), `reference_sha256` |
| `version.json` | The study state it was made in: `generator` (the same six fields as the manifest's), `reference_writer` (`reference-writer-v1.json`'s fields and the live digest, ADR-023), `corpus` (`dataset_version`, `snapshot_digest`), `retrieval` (`retrieval_version`, `retrieve_py_sha256`, `top_k`), `split`, `references` (the count), `built_at` |

- **The reference set's hash** is the sha256 of `index.jsonl`. A dated entry in `preregistration.md` records it before
  the first verdict.
- **It refuses** when the folder exists (it builds in `{split}.partial` and renames, so the folder exists only for a
  finished set), when the pressure level is 4, unless `make corpus-index-check` passes, when the gold audit finds a
  problem, and on a reply whose `source_chunk_ids` are not exactly the IDs sent, in order. An empty list of IDs stops
  it: `Answer` would retrieve instead.
- **The gold audit** (`make judge-gold-check SPLIT=…`): every `doc_id` exists in `v1`; strata A, B-within, B-cross and
  C have one document, and D has one `product-` and one `policy-`; every `reference_answer` is `""`; no gold set is over
  24,000 characters of context, because Ollama drops prompt text past `num_ctx` with no error.

### The judge and its output

`experiments/judge/judge-v1.json` is the one record of the frozen judge (ADR-022): `version`, `model`, `digest`,
`prompt_file`, `prompt_sha256` and `options` (`temperature`, `seed`, `num_ctx`, `num_predict`). The reply must equal
`CORRECT` or `INCORRECT` once white space is trimmed at both ends. Anything else is `UNPARSED`, and the raw reply is
stored.

`make judge RUN_ID=…` reads only `raw/`, `manifest.yaml`, the reference set, `experiments/judge/` and
`preregistration.md`. **It refuses before the first call** when:
- the manifest check fails, the manifest says `admissible: false`, or the run has `mutation: on`;
- the manifest and the reference set's `version.json` differ on `corpus.snapshot_digest`, on the three `retrieval`
  fields, or on any of the six `generator` fields (the generator's prompt included);
- the reference set's `reference_writer` differs from `experiments/judge/reference-writer-v1.json` (ADR-023);
- the live digest of the judge model, or the prompt file's hash, differs from `judge-v1.json`;
- `preregistration.md` does not contain the sha256 of `judge-v1.json`;
- `/api/ps` lists the generator;
- `judge/` or `judge.partial/` exists.

It also checks the hash of every answer file it reads (§H, answer-store rule 1), and stops on a record that matches no
reference by the exact `(query_raw, product_id or "")`. It writes `judge.partial/` and renames it to `judge/` after the
last step.

| File | Holds |
| :--- | :--- |
| `verdicts.jsonl` | One row per verdict key: `verdict_key`, `verdict`, `reply` (raw), `seconds`, `reference_sha256` |
| `records.jsonl` | One row per record of `raw/requests.jsonl`: `request_id`, `cache`, `qa_id`, `stratum`, `answerable`, `verdict_key`, `verdict`, `layer`, `retrieval_miss`, `gold_doc_ids`, `retrieved_chunk_ids`, `entry_sources`, `candidate_sources`, `entry_miss_request_id`, `reference_sha256`, `reference_version`, `manifest_sha256`, `judge_version`. A record with `answer_sha256 == ""` has `verdict_key`, `verdict` and `layer` null |
| `summary.json` | Counts only: the records by `cache` and how many were judged; the verdict keys and their `CORRECT`, `INCORRECT` and `UNPARSED` counts; `unparsed_share` and `rates_reportable` (false above 2 %); `layers` (`retrieval`, `generation`, `inherited`, `reuse`, `undecided`); seconds per verdict (median, p95, total); wall time; every memory-pressure reading; the 30 re-judged keys and how many flipped |

- `layer` is set only on an `INCORRECT` record, by the rules of `metrics.md` R7. `retrieval_miss` is set on every
  record that has a retrieval, `CORRECT` ones too.
- `reference_version` is the reference set's hash (the sha256 of `index.jsonl`). `judge_version` is the `version` of
  `judge-v1.json`. `manifest_sha256` is the sha256 of the manifest file.
- `judge/` holds question text and PQA-grounded answers, so it is gitignored. The manifest stays tracked.

### The labelling ablation (item 5.2, v0.33)

`experiments/scripts/label_ablation.py` measures how far `judge-v1` can be trusted: about 100 served answers of one
judged run are labelled once by the author, from the question and the gold source documents, without the reference,
and compared with `judge-v1`'s verdicts (`metrics.md` M21). `experiments/judge/` also holds `prompt-rf-v1.txt` and
`judge-rf-v1.json`: `judge-v1` with only its prompt changed, the evidence being the reference index's `chunk_ids` in
place of the reference. It is recorded here because it failed its sanity check (8 of 12 on item 5.1's sanity pairs,
in three runs) and is used for no score (pre-registration Entry 6). The author's labels are the reference-free side.
`judge-v1`, its prompt, the references and the served generator are unchanged. Five targets, in this order; each
writer refuses when its output exists, and every output carries `written_at`:
- `make ablation-draw RUN_ID=…` writes `draw.json` and `sample.jsonl`: every hit of the frame, and 21 MISSes by seed.
  A second run re-draws in memory and prints `identical`, or exits 1. It refuses a run that is not admissible, has
  `mutation: on`, or was not judged by `judge-v1`.
- `make ablation-rf-sanity [FILE=…]` judges item 5.1's 12 sanity pairs through `judge-rf-v1` (loads the judge,
  `citable: no`). It refuses as `make judge` does (digest, prompt hash, the pre-registered record's hash, the generator
  loaded) and when `model`, `digest` or `options` differ from `judge-v1.json`. It exits 1 on a wrong or `UNPARSED`
  verdict.
- `make ablation-sheet RUN_ID=…` writes the blind sheet and `items.jsonl`. It refuses when the sample does not
  recompute from the run's records.
- `make ablation-lock RUN_ID=…` reads the author's labels. It refuses an unmarked item, a word other than `correct`,
  `incorrect` or `unsure`, and a sheet whose items are not those of `items.jsonl`. It writes `labels.jsonl`, then the
  second sheet for the keys where `judge-v1` and the author both decided and disagree.
- `make ablation-score RUN_ID=…` refuses when the first sheet's sha256 is not the lock's, when the second sheet is not
  exactly the decided disagreements or has an item not marked `yes` or `no`, when pre-registration Entry 5 is not
  earlier than the draw, the sheet and the sanity logs, and when Entry 6 is not earlier than the sheet. It reads no
  reference-free file.

The script's `rf` command has no target: it prints `REFUSED: retired by Entry 6` and exits 1 before any Ollama call.

| File | Holds |
| :--- | :--- |
| `results/{run_id}/ablation/draw.json` | `written_at`, the seed, `n_miss`, the frame's key count with the excluded counts by reason, and the frame and sample counts by stratum and bucket; `sample_sha256`. Committed |
| `results/{run_id}/ablation/sample.jsonl` | One row per sampled key, hits first: `verdict_key`, `request_id`, `cache`, `stratum` (`hit` or `MISS`), `bucket`, `source_overlap`, `qa_id`, `answerable`, `workload_stratum`. Byte-identical on a second draw. Committed |
| `results/{run_id}/ablation/items.jsonl` | `item` (the sheet's number, in a seeded random order), `verdict_key`, `written_at`. Committed |
| `results/{run_id}/ablation/labels.jsonl` | One row per key: `item`, `verdict_key`, `label` (`correct`, `incorrect` or `unsure`), `sheet_sha256`, `written_at`. Committed |
| `results/{run_id}/ablation/refcheck.jsonl` | One row per checked key: `item`, `verdict_key`, `reference_right` (`yes` or `no`), `written_at`. Committed |
| `results/{run_id}/ablation/scores.json` | Counts, rates with Wilson intervals, κ, the `layer5` block and `circularity`, per stratum; `judge_rf` (failed, used for no score), `reference_free_side` (`author`), `entry5_first`, `entry6_first`. No question, answer or evidence text. Committed |
| `docs/work/2026-11-11-labelling-ablation/evidence/private/sheet.md`, `refsheet.md` | The blind sheet (question, product, gold evidence, answer; no reference, verdict, cache outcome or overlap) and the second sheet (adds the reference and the author's locked label). Hold question and PQA-grounded text. Gitignored |
| `…/evidence/private/rf-sanity-{1,2,3}.log` | The three sanity runs of `judge-rf-v1`, by `qa_id`. Gitignored |

### The noise floor (item 5.3, v0.34)

`experiments/scripts/noise_floor.py` counts how often `judge-v1` is wrong on a hit, against the author's locked labels
of item 5.2, and turns a judged rate into a corrected one (`metrics.md` M08, ADR-026). It loads no model, and every
number it writes is `citable: no`. One target:
- `make ablation-floor RUN_ID=…` reads the run's `ablation/sample.jsonl`, `labels.jsonl`, `scores.json` and
  `judge/verdicts.jsonl`, and writes `ablation/floor.json`. It counts the hits only (the MISS keys are not pooled), over
  all hits and for the buckets `1.0` and `below 1.0`: false alarms, misses and disagreement, each with its Wilson 95 %
  interval. An author `unsure` and a judge `UNPARSED` leave the denominators and are counted as `undecided`. It
  refuses, and writes nothing, when `floor.json` exists, when a label's `sheet_sha256` is not the one in `scores.json`,
  when the sample and the labels name different keys, when a sample key has no verdict, and when the floor is too
  uncertain to correct (`1 − MI − FA` is not positive at a corner of the box). On a refusal it prints `REFUSED: …` and
  exits 1.
- The same module holds `corrected_rate(k, n, floor)`, which the frontier (item 6.2) imports. Its formula and
  interval are in `metrics.md` M08.

| File | Holds |
| :--- | :--- |
| `results/{run_id}/ablation/floor.json` | `written_at`, `run_id`, `judge` (`judge-v1`), `sheet_sha256`, `labels_sha256` (of the bytes of `labels.jsonl`), `citable` (`false`), `hits` and `by_bucket` (`1.0`, `below 1.0`; each holds `cells` with `tp`, `fa`, `mi`, `tn` and `undecided`, and `false_alarm`, `miss` and `disagreement` as `k`, `n`, `rate` and `wilson95`), and `correction` (`formula`, `z` 2.394, `worked`: the value for 165 of 1000). No verdict key and no text. Committed |

### The raw archive and figures (item 5.4, v0.35)

`experiments/scripts/raw_archive.py` keeps a run's `raw/` and `judge/` outside the repository and proves they are
unchanged (ADR-027). `experiments/scripts/make_figures.py` draws the figures from a run's tracked files, and only after
that proof. Neither loads a model, and every number is `citable: no` unless its source says `citable: true`.

```
experiments/results/{run_id}/
├── manifest.yaml        tracked
├── archive.sha256       tracked: the hash list, written last and once by `make raw-archive`
├── raw/  judge/         gitignored: kept in the archive, put back by `make raw-restore`
├── ablation/            tracked
└── figures/             gitignored: emptied and redrawn by every `make figures`
    ├── {name}.pdf
    └── {name}.json
$RAW_ARCHIVE_DIR/{run_id}.tar     outside the repository, never pushed; default ~/thesis-raw-archive/
```

| File | Holds |
| :--- | :--- |
| `results/{run_id}/archive.sha256` | One `<sha256>  <path>` line (two spaces, the `shasum -a 256` format) per file under `raw/` and `judge/`, sorted by path, paths relative to the run folder in POSIX form. `.DS_Store` is not listed. Paths and hashes only, no text. `shasum -a 256 -c archive.sha256` in the run folder checks it with no code of ours. A run that is never judged has no `judge/`, so its list covers `raw/` only. Tracked |
| `$RAW_ARCHIVE_DIR/{run_id}.tar` | An uncompressed tar of regular files only, members sorted by path and named relative to the run folder (`raw/…`, `judge/…`). It holds PQA text. Never copied into the repository |
| `results/{run_id}/figures/{name}.pdf` | The figure. It holds no date. Its footer reads `run <run_id> · citable: no` (or `yes`). Gitignored |
| `results/{run_id}/figures/{name}.json` | `figure`, `run_id`, `citable` (true only when the source file says `citable: true`; `scores.json` has no such field, so F10 is `false`), `source` (one `{path, sha256}` per input file) and `values` (what the PDF plots, copied from the source and never recomputed, except F16, which calls `noise_floor.corrected_rate`). Sorted keys, indent 2, a final newline, no timestamp. Gitignored |

The registered figures, in `make_figures.FIGURES`: `F10-agreement-by-bucket` from `ablation/scores.json` and
`F16-noise-floor-correction` from `ablation/floor.json`. A later item adds its figures to the same list.

Five targets:
- `make raw-archive RUN_ID=…` refuses, and writes nothing, when `manifest.yaml` or `raw/` is missing, when the list or
  the tar exists, or when the run is not consistent: a `raw/answers/<x>.txt` that does not hash to `x`, a non-null
  `answer_sha256` with no file, or a `requests.jsonl` whose line count is not the manifest's `records.count`. It then
  writes the tar to `<run_id>.tar.partial`, renames it, reads it back against the files, and writes the list last. It
  never overwrites. A refusal prints `REFUSED: …` and exits 2.
- `make raw-check [RUN_ID=…]` exits 0, or 1 and prints each problem: `no hash list`, `no raw/`, `missing: <path>`,
  `changed: <path>`, `added: <path>`. Without `RUN_ID` it checks every folder that has `manifest.yaml`; a run with no
  list is `no hash list`, and no run at all is exit 1.
- `make raw-restore RUN_ID=…` refuses, and extracts nothing, when the list or the tar is missing, when `raw/` or
  `judge/` exists, or when a tar member is not a regular file under `raw/` or `judge/` (a link, a device, an absolute
  path, `..`). It extracts, then runs the check, and a problem is a refusal (exit 2).
- `make figures` runs in this order. The matplotlib version must be the pin in `experiments/requirements.txt`
  (`matplotlib==3.10.8`), else exit 2 before anything is drawn. Then `raw-check` on every run; any problem prints
  each one (with `make raw-restore RUN_ID=<id>` when `raw/` is missing) and exits 1 with nothing drawn. Then each run's
  `figures/` is emptied. Then each figure and run prints `built <name> <run_id>`, or `not applicable <name> <run_id>:
  <input>` naming the first missing input. It exits 1 if a registered figure was built for no run. A folder with no
  `manifest.yaml` is not a run: `skipped <folder>: no manifest.yaml`.
- `make figures-clean-check` copies the repository's tracked and untracked, not-ignored files into a temp folder. It
  checks that `make figures` fails there and names `raw/`, runs `raw-restore` and `raw-check` for each run that has a
  list, and checks that `make figures` then gives the same sha256 as the working tree for every file under
  `figures/`. It prints `IDENTICAL <n> files`.

No wire shape, `.proto`, Redis, gateway or §H change. `source_chunk_ids`, `t1_key` and `dataset_epoch` are untouched.

---

## Versioning

These contracts are frozen for the study. A change to any wire shape, the chunk-ID format, the Redis schema, or the §H run layout under `raw/` is a design decision: add a dated entry to `decisions.md` and bump this file's version. Silent drift here invalidates cross-configuration comparisons (proposal §12).

**Current version: v0.44** (2026-12-04).

| Version | Date | Change |
| :--- | :--- | :--- |
| **v0.28** | 2026-11-01 | **The judge harness's contract** (**ADR-022**, item 5.1, which closes P1). §H gives the verdict key's exact formula (`vk1`: a netstring over `query_raw`, `product_id` and `answer_sha256`) and one pinned key, in place of the open delimiter. New §I gives `manifest.yaml` (with a `generator` block of six fields, the retrieval fields and the admissibility verdict), the reference set's layout and the judge output's layout. No wire shape, `.proto`, §A–§G, Redis schema or Go change; `source_chunk_ids`, `t1_key` and `dataset_epoch` are untouched, and the gateway's record is not changed (the harness only reads it). `rag/src/rag/config.py` gains `RETRIEVAL_VERSION` (`adr-021`), which the manifest records. No run exists, so none is invalidated |
| **v0.29** | 2026-11-01 | **References come from a pinned reference writer** (**ADR-023**). §I: a reference is the gold evidence answered by `qwen3.5:4b-q4_K_M` at `temperature 0` with the served prompt, not by the served generator; `version.json` gains `reference_writer`; `make judge` also refuses a set whose writer differs from `reference-writer-v1.json`. The served generator, the manifest, §A–§H, the `.proto`, Redis and Go are unchanged. No run exists, so none is invalidated |
| **v0.30** | 2026-11-08 | **`product_id` is required on `/ask`** (**ADR-025**). §A: a request with no `product_id`, or an empty or blank one, gets `400` before any record exists. The id is not checked against the corpus. §B–§I, the `.proto`, Redis and the lane code are unchanged: the lane code and the RAG service still accept `""`, but no request reaches them that way. Sixteen `condition-department` queries of `data/workload-v1-validation.json` have no `product_id`; until the workload is fixed (ADR-025), a replay gets `400` for them. No citable run exists, so none is invalidated |
| **v0.31** | 2026-11-10 | **F-L is closed, with a residual** (doc-only; trail `docs/work/2026-11-10-fl-cancel-and-rag-shutdown/`). `rag.server` closes its Ollama request when its `Answer` RPC ends, so a cancelled generation no longer runs on. Ollama frees its one slot only after it has read the whole prompt, so a cancel during the prefill still holds the slot for the rest of that prefill (a whole prefill took 1.94 s for a 987-token prompt, `citable: no`), out of the gateway's sight. §H's `t_generate_ms` note is restated. No wire shape, `.proto`, §A–§G, §I or Redis change; `source_chunk_ids`, `t1_key` and `dataset_epoch` are untouched. A MISS that follows an ABANDONED request now absorbs at most the rest of one prefill, not the rest of the orphan, so such latencies are not comparable across this commit; the one recorded run has no ABANDONED record. No citable run exists, so none is invalidated |
| **v0.32** | 2026-11-10 | **The POLICY namespace names the product** (**ADR-024**, item 5.6; trail `docs/work/2026-11-10-policy-namespace-product/`). With a `product_id` (every `/ask` since v0.30), a POLICY namespace is `{policy_doc}@{product_id}`; without one it stays `{policy_doc}`. §A's `product_id` row is restated, and §D's `t2:` schema now lists `namespace` and `lane`. No wire shape or `.proto` change; `source_chunk_ids`, `t1_key` and `dataset_epoch` are untouched. A cross-product POLICY candidate is now never found (a MISS with `similarity` null), not refused, so POLICY hit rates are not comparable across this commit. `t2:` entries written before it cannot be reached; `make cache-reset` removes them. No citable run exists; the judge cost run `2026-11-01T21-17-56_cfg4_judgecost` is read as before ADR-024 |
| **v0.33** | 2026-11-11 | **The labelling ablation** (item 5.2; trail `docs/work/2026-11-11-labelling-ablation/`). §I gains the `ablation/` files and records `judge-rf-v1` (`judge-v1` with only its prompt changed), which failed its sanity check and is used for no score (Entry 6). No wire, `.proto`, Redis or §H change; `judge-v1`, its prompt, the references and the served generator are unchanged. No citable run exists, so none is invalidated |
| **v0.34** | 2026-11-12 | **The judge's noise floor** (**ADR-026**, item 5.3; trail `docs/work/2026-11-12-delta-noise-floor/`). §I gains `noise_floor.py`, `make ablation-floor` and `ablation/floor.json`. No wire shape, `.proto`, Redis, gateway or §H change; `judge-v1`, its prompt, the references and the served generator are unchanged; `source_chunk_ids`, `t1_key` and `dataset_epoch` are untouched. No M08 rate has been reported against δ, so no run is invalidated |
| **v0.35** | 2026-11-12 | **The raw archive and figures** (**ADR-027**, item 5.4; trail `docs/work/2026-11-12-figure-generators/`). §I gains `raw_archive.py`, `make_figures.py`, `make raw-archive`, `raw-check`, `raw-restore` and `figures-clean-check`, the tracked `archive.sha256` per run, the tar outside the repository, and `figures/{name}.pdf` and `{name}.json`. No wire shape, `.proto`, Redis, gateway or §H change; `source_chunk_ids`, `t1_key` and `dataset_epoch` are untouched. No run is invalidated: the cost run gets one new tracked file |
| **v0.36** | 2026-11-12 | **The request size on `/ask` is capped** (item 5.5; trail `docs/work/2026-11-12-ask-body-limit/`). §A gains "Body size (v0.36)": a body over 8,192 bytes gets `413` before any record exists, whether it declares its length, is sent chunked, or is a small object followed by padding. Additive, one new reply on the server side; `replay.py` and k6 need no change, because the longest body of the frozen `v1` workload is 242 bytes. No `.proto`, Redis, §B–§I or §H change, and no record, counter or field changes; `source_chunk_ids`, `t1_key` and `dataset_epoch` are untouched. No run is invalidated: no request of any past run, and none of a future run on `v1`, reaches the limit |
| **v0.37** | 2026-11-13 | **The Tier-2 trial: scope by evidence** (**ADR-028**, **ADR-029**, **ADR-030**; item 6.0a; trail `docs/work/2026-11-13-tier2-scope-by-evidence/`). §B: `AnswerChunk.no_answer` (field 6) and the fixed fallback sentence; the gateway serves it and never stores it. §C: `docmeta:{doc_id}` (category, title vector, bound words) and the tokenizer in `contracts/scope/cases.json`. §D: the policy document is a **vote** (ADR-028, replaces the first-policy-chunk rule of ADR-024), the Tier-2 `scope` field, the shared namespace `{policy_doc}`, the projected key vector and the two-search read order with `SCOPE_ARM=off|on`. §H: seven keys, `scope_arm`, `query_lane`, `hit_scope`, `write_scope`, `no_answer`, `shared_similarity` and `shared_refusal_cause`, all without `omitempty`; invariants I14 and I15. §I: the manifest's optional `arms.scope_arm`, and `generator.prompt_sha256` is now `generate.prompt_sha256()`; the judge no longer compares the generator prompt and records both hashes. Both sides of the seam change (`.proto` and generated code, `rag.server`, `ragclient`, `cache`, `reuse`, `httpapi`, `telemetry`, `cmd/gateway`); `source_chunk_ids`, `t1_key` and `dataset_epoch` keep their meaning. **No run is invalidated:** none is citable, and the cost run `2026-11-01T21-17-56_cfg4_judgecost` is read as before ADR-028 and ADR-029; it stays the basis of item 5.2's labels. A `t2:` entry written before v0.37 has no `scope` and reads as `product`, but a run still starts on `make cache-reset`. §I `rule_6` (found at the trial's first manifest, 2026-11-14): the end line is now the gateway's last line, `run ended cleanly`, and the two warnings of `29da622` void a run; the two runs written since `29da622` (both 2026-11-14, `citable: no`) stay inadmissible |
| **v0.38** | 2026-11-16 | **The manifest's freeze path follows the dataset version** (item 6.0b; **ADR-035**; trail `docs/work/2026-11-15-corpus-v2/`). §I: the manifest's `corpus` block, and `run_files.<split>` for `workload`, are read from `data/{dataset_version}-freeze.json`, not `data/v1-freeze.json`. `dataset_version` is the `DATASET_VERSION` the run names. `run_manifest.py` writes the block, `run-manifest-check` (with `--repo`, which the Makefile always passes) refuses a manifest whose `corpus.snapshot_digest` is not that version's freeze file's, and the judge takes the version from the manifest. A `v1` run reads `data/v1-freeze.json` as before. No wire shape, `.proto`, Redis, gateway, §A–§H or run-record change; `source_chunk_ids`, `t1_key` and `dataset_epoch` are untouched, and `(dataset_version, chunk_id)` stays unique. **No run is invalidated:** a manifest written before v0.38 names `v1`, and `data/v1-freeze.json` is unchanged |
| **v0.44** | 2026-12-04 | **The frozen Ollama version is 0.40.19** (**ADR-041**; item 6.2, trail `docs/work/2026-11-18-config-sweep/` §3 D4), for Phases 6 and 7. The slot count stays 1. No wire field, key or record changes; a manifest's `envelope` line names the version, as before |
| **v0.43** | 2026-12-04 | **Semantic in-flight coalescing, and four time limits** (**ADR-040**, item 7.0a; trail `docs/work/2026-12-03-semantic-coalescing/`). §H gains four record keys: `sic` (every record, no `omitempty`), `sic_outcome`, `sic_wait_ms` and `timeouts` (each present only when set), the start line `gateway: sic=<on|off> time_limits=<on|off>`, and **run rule 13** (a run with any record that has `timeouts` is not admissible). `t_search_ms` is the sum of a request's searches. A `TIER2_HIT` with `sic_outcome` holds waiting time and is left out of hit latency. `ABANDONED` now means only a client that left: finding F-D is fixed, and a live request no longer gets an error or an empty `200` because another client left. The same-words rule now compares epochs, so a question asked after an edit never joins a run that started before it. No wire shape, §A, §B, §D or `.proto` change: the gateway reads the vector and the evidence, never the query text. The first three limits (embedding 5 s, retrieval 15 s, answer 30 s) are on in the demo and off in a measured run unless `TIME_LIMITS=on`. Records from before v0.43 have none of the four keys and read as `sic` off with no wait and no timeout |
| **v0.42** | 2026-11-29 | **The generator states each case the facts give; a refusal is kept apart from a real answer** (**ADR-038**). §B: the served prompt's hash is `dd51a127…`; the `no_answer` check drops refusing clauses (the sentinel or an own-words refusal) and serves what is left, the fallback only when nothing real is left. No wire field changes. Generated answers from before v0.42 must not pool with answers after it |
| **v0.41** | 2026-11-29 | **The query is embedded once per Tier-1 miss** (**ADR-037**, item 7.0; trail `docs/work/2026-11-29-embed-once/`). §B: `RetrieveRequest.query_embedding` (field 4) and `AnswerRequest.query_embedding` (field 6), 768 floats, empty means the text path exactly; the service builds one query per RPC and embeds at most once; a wrong length is `INVALID_ARGUMENT`. §H: in configurations 3–5 `t_embed_ms` and `t_overlap_ms` are serial and `t_overlap_ms` holds no embedding; in 1 and 2 it holds the service's one embedding. A log from before v0.41 must not share a latency figure with one after. Hits, misses, causes and false hits keep their meaning. |
| **v0.40** | 2026-11-29 | **Green pressure is part of a run's admissibility** (item 6.2; trail `docs/work/2026-11-18-config-sweep/`). §I: manifest version 2 adds a `pressure` block (`file`, `samples`, `levels`, `first_at`, `last_at`, `max_gap_s`, `covers_run`, `green`) and `admissibility.green`; `admissible` needs `green`. The samples are `results/<RUN_ID>/pressure.jsonl`, about one every 15 s from the sweep driver. `make run-manifest` takes `PRESSURE=` and refuses a `RUN_ID` not ending in `-explore` that has none. The judge's readings stay in `judge/summary.json`, and stop it at 4. A manifest without samples is version 1 and reads as before. No wire shape, record key, Redis schema or gateway change. **No run is invalidated:** none of the seven earlier runs is a sweep point, and their manifests are not rewritten. Readers: `run_manifest.py` (writer), `run-manifest-check`, `judge.py`, `point_metrics.py` and `select_point.py` (through `admissible`), `sweep.py`, `headline_b.py` |
| **v0.39** | 2026-11-18 | **`CONFIG_ID` chooses the served path** (**ADR-036**, item 6.0; trail `docs/work/2026-11-17-config-selection/`; builds ADR-019, ADR-033, ADR-034). §D: `t2:` gains `product_id`, written by the miss path, and `idx:cache` gains it as a TAG (FLAT, COSINE and 768 are unchanged); the gateway stops at start on an `idx:cache` without it, because such an index would answer every configuration-3′ search with nothing and no error. §H: two required keys on every record, `search_scope` (`none`, `cache`, `product`, `namespace`) and `cache_writes` (`on`, `off`), with the reading rule for old logs (no key reads as `namespace` and `on`); `reuse_rule` gains the value `similarity` (configurations 3 and 3′); `support_gate` and `mixed_lane` read `off` in configurations 1 to 3; I8 and I11 are one rule (configuration 5 takes any of ADR-016's three arms, as ADR-033 said); I12 extends to configuration 5 and the gateway now checks it at start; new **I16** (the search scope and the write mode; I14 was already the scope arm); the start-time refusals of *Configuration selection*; the start line `config_id=… search_scope=… cache_writes=…`; the M15 join as `provenance_join.py`. §A: in configurations 1 and 2 the Tier-2 fields are null (no field added). §I: `arms` gains `search_scope` and `cache_writes`, optional as `scope_arm` is. The gRPC seam (§B) and the `.proto` do not change, and `source_chunk_ids`, `t1_key` and `dataset_epoch` are untouched. **No run is invalidated:** all seven runs are labelled 4 and served configuration 4's path; they read as `search_scope: namespace`, `cache_writes: on`. Readers: `run_manifest.py`, `point_metrics.py` (the `3p` label, Entry 20 of `preregistration.md`), `run-manifest-check` |
| **v0.27** | 2026-10-31 | **Product-scoped retrieval refills other products' slots with the product's own chunks when no policy chunk ranked** (**ADR-021**). §B: when the natural top k holds no policy chunk, each slot of another product's chunk is refilled with this product's best unused chunk, in score order; with any policy chunk, retrieval is as in v0.8. Lane counts cannot move. No wire shape, `.proto` field, §C–§H or Redis schema change; `source_chunk_ids`, `t1_key` and `dataset_epoch` keep their meaning, but a spec question's retrieval now returns more of its product's chunk IDs. No run exists, so none is invalidated |
| **v0.26** | 2026-10-31 | **Product-scoped retrieval keeps only the asked product's category of policy** (**ADR-020**). §B: after the splice, each policy chunk of another category is replaced by the best unused policy chunk of the product's category, and the policy slots are refilled in score order; the number of policy chunks, so `PolicyFraction` and the lane, is unchanged. §A's `product_id` row says so. No wire shape, `.proto` field, §C–§H or Redis schema change (the `category` and `kind` tags already existed); `source_chunk_ids`, `t1_key` and `dataset_epoch` keep their meaning, but **which** policy chunk IDs a product-scoped retrieval returns changes. No run exists, so none is invalidated |
| **v0.25** | 2026-10-30 | **`BYPASS` is removed** (doc-only). §A's `cache` enum is `TIER1_HIT` \| `TIER2_HIT` \| `MISS`; §G says the bypass classifier was never built and is out of scope; the request-flow map loses its classify step. The gateway never sent `BYPASS`, so no code path, record or run changes. Also, at this version, the gateway refuses a `MUTATION` other than `on` or `off` at start, as it already does for `SUPPORT_GATE` (§H's `mutation` is `off\|on`); unset still means `off`. No wire shape, `.proto`, §B–§F or Redis schema change |
| **v0.24** | 2026-10-30 | **θ is a logged counterfactual, not part of the served rule** (**ADR-019**, settles F-K). §A's `source_overlap` is described as the containment counterfactual; the served Tier-2 rule is similarity ∧ namespace ∧ support. No wire shape, `.proto`, §B–§H or Redis schema change, and no code change; `source_chunk_ids`, `t1_key` and `dataset_epoch` keep their meaning. Configuration 3 is defined as similarity alone; its code path is item 6.0 |
| **v0.23** | 2026-10-29 | **The Tier-1 key includes `product_id`** (**ADR-018**). §D: Tier 1 is keyed by `sha256(normalized_query "\x00" product_id)`; an empty `product_id` is its own partition. §A: `product_id` is part of the Tier-1 key for every request that carries it, in either lane, and still not otherwise part of the reuse decision. The v0.6 note that the rejection of `product_id` as a cache key "stands untouched" is annotated, not deleted. This records a change built on 2026-09-09 without a decision; no code changes here. No wire shape, `.proto`, §B, §C, §E or §H change; `source_chunk_ids`, `t1_key` and `dataset_epoch` keep their meaning. On the frozen `v1` workload no normalized question is shared across products (0 of 622 / 0 of 652), so no hit changes |
| **v0.22** | 2026-10-29 | **The model runner's prompt cache and context checkpoints are frozen off** (**ADR-017**, bugfix `2026-10-29-ollama-prompt-cache`). The frozen study-wide list gains `LLAMA_ARG_CACHE_RAM=0` and `LLAMA_ARG_CTX_CHECKPOINTS=0`, which `make ollama-env` sets in Ollama.app's environment and `make env-check` reads from the live runner. No wire shape, `.proto`, §A–§H or Redis schema change; `source_chunk_ids`, `t1_key` and `dataset_epoch` are untouched. Before this, Ollama 0.33.2 ran the model with llama-server's prompt cache on at 8192 MiB, which kept a copy of every prompt in RAM (the runner's `footprint` grew from 3,066 to 7,088 MB over 50 prompts); any latency or memory reading in item 4.4's live runs is void, and `no-cache` generations now pay full prefill |
| **v0.21** | 2026-10-29 | **An edit reaches the gateway** (item 4.4). §E gains `POST /invalidate` (loopback only; the reply comes after the whole purge, with `purged`, `failed` and `errors`; 200, 400, 403, 405, 500, 503), the edit order as `rag.edit` runs it (embed, write `text` and `vector`, advance the epoch, post), and `InvalidateWait`. Purge step 4 changes from `DEL dep:{chunk_id}` to `SREM` of the purged entries, so an entry whose purge failed stays findable. Run rule 11 names `make cache-reset` for all five prefixes, replacing "until Phase 4". No `.proto`, §A, §B, §C, §D or §H change; `source_chunk_ids`, `t1_key` and `dataset_epoch` are untouched. Before this, `Invalidate` returned before the Redis purge ran, nothing outside the tests called it, and a purge error on one entry still deleted `dep:{chunk_id}` |
| **v0.20** | 2026-10-29 | **A Tier-2 search error voids the run, and the gateway waits for a complete index** (bugfix `2026-10-29-redis-index-lifecycle`). §H gains the extension key `tier2_search_failed` and run rule 12: a run with any such record is not admissible, and the gateway counts them and reports the run INCOMPLETE. §D says the gateway serves only after `idx:cache` is fully built. No wire shape, §A, §B, §E or `.proto` change; `source_chunk_ids`, `t1_key` and `dataset_epoch` are untouched. Before this, an `idx:cache` lost during a run (another process's `FLUSHDB`) looked like a colder cache and a lower `h`. A rule-11 run starts on an empty cache, so the start-up wait changes no number there |
| **v0.19** | 2026-10-28 | **Every Tier-1 key of an entry is tracked** (item 4.3). §D gains the `lru:t1keys:{entry_id}` set and its rules: every Tier-1 write adds to it in the same atomic step as the hash, a promotion is written only while `t2:{entry_id}` exists, and eviction deletes each listed key that still names the victim, then `t2:`, the set and the `lru:entries` member. §E's step 3 reads the set too, and its plan for `entry:` is corrected: promoted keys are tracked in the set, not in `entry:`. No wire shape, §A, §B, §H or `.proto` change; the Python service is not touched. Under bounded capacity an evicted entry can no longer be served through a promoted or an orphaned Tier-1 key, so the Tier-1 hit count can only fall to its true value. Under `mutation: on` a purge also removes promoted keys. Under unbounded capacity with `mutation: off` nothing changes |
| **v0.18** | 2026-10-28 | **The dataset epoch is real, and the write-back guard is built** (item 4.2, ADR-008). §E replaces the `dataset:epoch` Redis key with the file named by `DATASET_EPOCH_FILE`, and adds the guard (any mismatch or a failed read discards), the two order rules, the late rule and `LateDiscards`. §H gives `writeback_discarded` its rules (leader only; `entry_id ""` and `entry_sources` null) and adds invariant I13 (under `mutation: off` it is never true). `dataset_epoch` (§B) keeps its meaning and is now a real value (≥ 1) instead of 0, so `dataset_epoch_at_retrieval` carries information for the first time. `rag.server` and the gateway refuse to start without a valid epoch file. No wire shape, §A, §B, §D or `.proto` change. Under `mutation: off` nothing else changes; under `mutation: on` any edit discards the write-backs in flight. |
| **v0.17** | 2026-10-28 | **C2's dependency map is built** (item 4.1). §E gains the `entry:{entry_id}` record, the registration and purge steps, and the hit-path check, and a note that ADR-008's epoch is not the `dataset:epoch` key. §H gains the extension key `invalidated_entry_id`. No wire shape, §A, §B, §D or `.proto` change. Under `mutation: off` nothing changes; under `mutation: on` a hit on an invalidated entry becomes a miss and the record names it. The Python service is not touched; the epoch guard is item 4.2 |
| **v0.16** | 2026-10-27 | **The MIXED lane is an on/off arm, named in every record** (**ADR-016**, item 4.5). §H gains one required key, **`mixed_lane`** (`"on"` \| `"off"`, on every record, never null, no `omitempty`), invariants I10, I11 and I12, and the sentence that a log without the key reads as off (a `composite` record disproves that). **A configuration-4 run is identified by `(config_id, mutation, support_gate, mixed_lane)`.** A band other than ADR-016's two, `[0.20, 0.20)` and `[0.20, 0.60)`, or an empty or unparseable `LANE_SIGMA` or `LANE_SIGMA_HI`, stops the gateway at start. No wire shape, §A, §B, §D or `.proto` change. |
| **v0.15** | 2026-10-22 | **`K` is per run file** (**ADR-013**, item 3.4). §D's definition of `K` changes from "the frozen workload's distinct-query count" to "the distinct-query count of the workload file the run draws from (one of the two split files; the whole file is the gate's input)", and the absolute capacity is derived at the freeze for each file. The ratio `C / K = 0.25` is unchanged. No wire shape, §A, §B, §H or `.proto` change; no Go change (the gateway reads an absolute `CACHE_CAPACITY`). No earlier run exists to invalidate. |
| **v0.14** | 2026-10-14 | **The support gate has an on/off switch** (**ADR-010**, item 2.4). `SUPPORT_GATE=on\|off` (unset = on; anything else stops the process at start) chooses the arm of configuration 4 for a gateway process. §H gains one required key, **`support_gate`** (`"on"` \| `"off"`, on every record, never null, no `omitempty`), the reading table for old logs, invariants I7, I8 and I9 (I5 restated), the arm filter on the refusal-rate denominator, the sentence *Joins name their arm*, the clause that rule 10 checks the gate-on arm only, and run rule 11 (a measured run starts on a cache it wrote itself). **The served Tier-2 rule is now per arm** (on: similarity ∧ namespace ∧ support; off: similarity ∧ namespace). **A configuration-4 run is identified by `(config_id, mutation, support_gate)`.** No wire shape, §A, §B, §D or `.proto` change. A log with neither `refusal_cause` nor `support_gate` is from before the 2.3 commit and is **neither arm**; a log with `refusal_cause` and no `support_gate` is gate-on; do not pool either with an off-arm log |
| **v0.13** | 2026-10-14 | **The support gate is served** (**ADR-009**, item 2.3). The served Tier-2 rule becomes similarity ∧ namespace ∧ support. §H gains five keys (`refusal_cause`, `support_lex`, `support_numeric_ok`; extensions `candidate_entry_id`, `candidate_sources`), the cause `NOT_SCORED`, null rules, an order of causes, invariants I1–I6 and run rule 10; on a refused record `entry_id` and `entry_sources` name the entry the miss wrote, not the candidate. §A: a MISS can carry an overlap, and `similarity` is null on a zero-chunk retrieval. No wire shape, §B field or `.proto` changes. `cache = TIER2_HIT`, `entered_band`, `source_overlap` on a MISS and `t_search_ms` on a zero-chunk retrieval **change meaning under the same keys**: a log from before the 2.3 commit lacks the five keys and must not share a figure with one from after |
| **v0.12** | 2026-10-06 | **Doc-only.** §H's `t_generate_ms` is stated precisely: non-null iff the request's own `Answer` call was attempted, successful or not (for a record with a non-empty `cache`), so it is now also non-null on ABANDONED and GENERATION_FAILED leaders that reached `Answer` (**ADR-006**, finding F-H). The example comment is rewritten and a field note added with the per-statistic selection rule. No field, key, wire shape, `.proto` or frozen value changes. The field's presence no longer identifies a MISS. ABANDONED and GENERATION_FAILED records' `t_generate_ms` is not comparable across the F-H commit |
| **v0.11** | 2026-10-06 | §H gains the **answer store**: the text behind every non-empty `answer_sha256` is written to `raw/answers/{answer_sha256}.txt`, so a run's answers are recoverable from `raw/` alone with the cache flushed (**ADR-005**, item 1.5). No JSON field changes and no wire shape changes: §A–§G and the `.proto` are unchanged. A run is now also INCOMPLETE when a named hash has no file, a line failed to encode or write, the log failed to close, or an answer and its hash disagreed. `answer_sha256` is no longer called the judge dedupe key (a bare answer hash cannot key Tier-2 verdicts). `raw/` is gitignored. A log written before the 1.5 commit has no store and cannot be judged |
| **v0.10** | 2026-10-05 | The v0.9 retirement is **executed in code** and ratified by **ADR-004**: configuration 4's cascade issues at most one namespace-scoped search, with no global search and no `τ_high`. No wire field is added or removed. `similarity`, `source_overlap`, `entered_band` and `t_search_ms` keep their names and **change meaning** (§A, §H); `refusal_cause`'s `NAMESPACE` is restated; the extension `reuse_rule` is named in §H. §B, §C, §D, §E and the `.proto` are unchanged. Logs from either side of the 1.3 commit must not be mixed |
| **v0.9** | 2026-09-21 | §B `RetrieveResponse` gains **`texts`**, positionally aligned with `chunk_ids` — the support gate compares a cached answer against chunk text the gateway had never held, so without this it cannot run at all. §H gains **`refusal_cause`** and the two support-arm fields, making the gate's contribution attributable rather than inferred from a conjunction. §H's `similarity_only_decision` is **retired** together with the unfiltered cascade phase and the `tau_high` knob that produced it, which moves *decisions changed by provenance* to a cross-configuration join valid only on the static-cache arm |
| v0.8 | 2026-09-10 | §B gains an optional `product_id`, scoping `Retrieve`/`Answer`'s own corpus search to the asked-about product plus all policy content. It closes a cross-product grounding failure that unscoped search could not avoid on a flat corpus, and it is **never a reuse-decision signal**. `Answer` may accept pre-retrieved chunks, so a request retrieves once rather than twice |
| v0.6 | 2026-08-2× | §A gains an optional `product_id`; §C fixes the `policy-` / `product-` doc-id kind prefix; §D moves eviction into the gateway; §H restates what `entered_band` measures |

**Frozen study-wide, from measurement or by policy — changing any of these mid-study invalidates every comparison:** the generation LLM, Qwen 3.5 2B `q4_K_M` with `think: false` · the embedding model and `DIM` · `top_k` · the **FLAT (exact) vector index** — no mid-study HNSW upgrade, since approximate retrieval would inject overlap noise indistinguishable from C1's signal · `num_ctx = 8192` and **one served generation slot**, with the Ollama server version (**0.40.19** since **ADR-041**; 0.33.2 before) and the LLM weights blob pinned beside them (the envelope, **ADR-003**; `make ollama-env` sets the slot count and `make env-check` verifies all of it against the live runner) · llama-server's **prompt cache and context checkpoints off** (`LLAMA_ARG_CACHE_RAM=0`, `LLAMA_ARG_CTX_CHECKPOINTS=0`, **ADR-017**; `make env-check` reads them from the live runner) · the **cache-capacity ratio `C/K = 0.25`** and the rule that **Redis evicts nothing while the gateway enforces the entry count** (§D — this supersedes the two-region split frozen at v0.3) · the **`policy-` / `product-` doc-id kind prefix** (§C), on which the reuse rule's lane selection depends.
