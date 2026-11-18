# Configuration selection

Status: opened 2026-11-17 · spec approved 2026-11-17 · design approved 2026-11-18 · plan approved 2026-11-18
§3 changed §1–§2 (2026-11-17): condition 2 checks configuration 2's capacity; condition 10 adds a live static-arm
digest check; new condition 12 (`point_metrics.py` labels 3′ as `3p`, pinned by a new Entry 20); §2 names that pin.
Super-plan item: 6.0 — Configuration selection (ADR-019, ADR-033, ADR-034)

## 1. Spec

**The change.** `CONFIG_ID` chooses the served path, not only the record's label. Each configuration and arm that
item 6.2 runs gets its own path, the gateway gets a write-disabled mode for the static-cache arm, and M15's
3 ⋈ 4 join becomes a script.

The paths, as ADR-019, ADR-033 and ADR-034 define them:

- **1, no cache.** Every request generates. Nothing is read from or written to the cache.
- **2, Tier 1 only.** An exact-match lookup. A miss generates and writes Tier 1 only: no embedding, no Tier-2
  search, no Tier-2 write.
- **3, similarity alone.** The nearest Tier-2 entry over the whole cache (k = 1, `cache.Store.NearestTier2`) and τ.
  No namespace, no support gate.
- **3′, similarity within the product.** The nearest Tier-2 entry with the same `product_id`, and τ. No
  policy-document partition, no gate.
- **4, the served rule,** in ADR-016's three arms. Its behaviour does not change.
- **5, the full system:** configuration 4's chosen arm plus invalidation. Configurations 1 to 4 register no
  dependencies and purge nothing.

**Done conditions.**

1. `make verify`: no FAIL; any SKIPPED target listed by name. Every test that exists today passes unedited.
2. **Each path is pinned.** A table-driven test in `httpapi/` sends the same request sequence through every
   configuration and arm, against fakes, and checks the `cache` value of each request and the fake's call counts.
   - Configuration 1: no cache read or write, no embedding; every request generates.
   - Configuration 2: an exact repeat is `TIER1_HIT`, a paraphrase is `MISS`; no embedding, no Tier-2 call; with
     a capacity set, a miss calls `Touch` and `TrimToCapacity`, so its cache is bounded like the others.
   - Configuration 3: serves a candidate from another product's namespace when its similarity is ≥ τ; the gate does not run.
   - Configuration 3′: serves a same-product candidate from another policy namespace; refuses another product's
     candidate at any similarity.
   - Configuration 4: today's tests are the pin, unchanged.
3. **4 and 5 at `mutation: off`.** One test runs the same sequence through 4 and 5 in each of the three arms and
   compares the records field by field, `config_id` and `request_id` excepted. The result goes in §4. It answers
   ADR-033's open point: if a field differs, configuration 5 is its own cell and a new pre-registration entry says so.
4. **Label equals behaviour.** One field on the handler chooses the path and fills the record's configuration keys.
   A test sets each path and reads the record. A test that reads `main.go` checks that nothing else fills the label.
5. **Start-time refusal.** A pure parse function, tested in `cmd/gateway`, stops the gateway on: an unknown
   `CONFIG_ID`; an unset `CONFIG_ID` when `RUN_ID` is set; and an arm setting that the configuration cannot have
   (I12, and the arms of 1 to 3, as §3 fixes them). The error names the variable and the value.
6. **Invalidation in configuration 5 only.** With a fake dependency map, configurations 1 to 4 make zero `Register`
   calls and skip the hit-path tombstone check and the epoch guard; configuration 5 does all three.
7. **3′'s index.** Every `t2:` record carries `product_id`, and `idx:cache` indexes it as a TAG. A gateway that finds
   `idx:cache` without that field stops at start (a live index made before this task would answer every 3′ search
   with nothing, and no error). Tested on the throwaway Redis by `make test-go`.
8. **Write-disabled mode.** With writes off, a test drives every exit path (hit, miss, shed, abandoned, failed
   generation, promotion) and the fake store records zero writes: no `Put`, `PutTier2`, `touch`, `TrimToCapacity`,
   `BumpHitCount` or `Register`. Every record says the mode. A digest target prints one hash over the `t1:`, `t2:`,
   `lru:`, `dep:` and `entry:` keys; its test shows the hash changes when one key changes.
9. **The M15 join.** `experiments/scripts/provenance_join.py`, with pytest on fixture records. It counts changed
   decisions as `metrics.md` M15 says, with a Wilson interval. It refuses a run that is not write-disabled, a run
   pair that does not name both arms, and two runs whose cache digests at start differ.
10. **A live smoke run, `citable: no`.** Green pressure checked first. On `v2`, `make dev` with each configuration
    and arm, and 20 validation queries plus 5 exact repeats sent. Every record has the expected `config_id` and label,
    and no record contradicts its path (no `TIER2_HIT` in 1 or 2; no hit at all in 1). Then one write-disabled
    run on the cache the last run left: `make cache-digest` before and after it prints the same hash. Output in
    `evidence/`.
11. **Records.** `interfaces.md` is bumped to v0.39 (§D, §H and the invariants that change) and `metrics.md` M15's
    "Data:" line names the script. An ADR in `decisions.md` holds the choices §3 makes, with its `Invalidates:` line.
12. **3 and 3′ are never pooled.** `run_manifest.py` puts `search_scope` and `cache_writes` in `arms`, and
    `point_metrics.py` labels a run with `config_id` 3 and `search_scope` `product` as `"3p"`, the label
    `select_point.py` already reads. A pytest shows both. `preregistration.md` Entry 20 records the new sha256 of
    `point_metrics.py` and says counting is unchanged.

**Out of scope.**

- Running the sweep (6.2), choosing and filling the static cache's contents (6.3), the `mutation: on` harness and the
  TTL baseline (6.5), and embedding once per miss (7.0).
- Any change to configuration 4's served rule, `τ_s`, the MIXED band, the τ grid or the scope arm (`KEEP OFF`).
- Editing `CLAUDE.md` or `Final_Proposal.md`. The stale text found here is listed for the author.

## 2. Impact

**Files and packages.**

- `gateway/cmd/gateway/main.go`: parse `CONFIG_ID` and the arm rules, set one handler field, check the index field
  at start. Wiring only, as `architecture.md` asks.
- `gateway/internal/httpapi/` (`handler.go`, `cascade.go`): choose the path per configuration. New tests.
- `gateway/internal/reuse/`: configuration 3's and 3′'s decision (similarity ≥ τ), so that every reuse decision
  stays in `reuse/`. Pure, no Redis.
- `gateway/internal/cache/tier2.go`: `product_id` on `t2:` and in `idx:cache`; a search filtered by product. No
  decision logic, as `architecture.md` asks.
- `gateway/internal/telemetry/evallog.go`: the 3′ label and the write mode in the record.
- `experiments/scripts/`: `provenance_join.py` and its test, the digest script; `run_manifest.py` reads the new
  record keys into its arms; `point_metrics.py` gets the `3p` label. `Makefile`: two targets.

All edges stay as `architecture.md` draws them: `httpapi` imports its siblings, and the leaves import nothing new.

**Frozen values touched.**

- **The five configurations and their arms** are frozen by ADR-019, ADR-033 and ADR-034. This task builds them as
  written and changes none. Configuration 4's path is unchanged, and done condition 1 holds it.
- **I8 and I11** (`config_id == 5` ⇒ gate on, MIXED on) have been stale since ADR-033 (configuration 5 takes 4's
  chosen arm). The contract text is brought into line here; the decision itself is ADR-033's.
- **`idx:cache`'s schema** gains one TAG field. FLAT, COSINE and 768 do not change.
- **What an unset `CONFIG_ID` means.** Today the label is `0`. §3 fixes the new meaning (a functional run only).
- **`point_metrics.py`'s sha256**, pinned by Entry 19 (`16830081…`). It changes by the `3p` label only, and a new
  Entry 20 records it before 6.2 (condition 12). Counting does not change.
- **Runs invalidated: none.** All seven runs in `experiments/results/` are labelled `config_id` 4 and served
  configuration 4's path. Each also registered dependencies, which change nothing served at `mutation: off`. No run
  used another label.

**Contract change.** Yes, `interfaces.md` v0.38 → v0.39.

- §D: `t2:` gains `product_id`; `idx:cache` gains it as a TAG. The writer is the gateway's miss path; the readers
  are the 3′ search and the start check. The Python side does not read `t2:`.
- §H: the 3′ label and the write mode, two new keys; what `support_gate` and `mixed_lane` say in configurations 1 to
  3; a new `reuse_rule` value, `similarity`, for 3 and 3′; I8 and I11 restated; the start-time checks the gateway
  now makes. Readers: `run_manifest.py`,
  `point_metrics.py`, `run-manifest-check`.
- §A: in configurations 1 and 2, the Tier-2 fields of the `/ask` response are null.
- `source_chunk_ids`, `t1_key` and `dataset_epoch` do not change. The gRPC seam (§B) and `.proto` do not change.

**Measurement change.** Yes. `config_id` now names the path that ran, so configurations 1, 2, 3 and 3′ become
measurable for the first time. M15 gets its code. For configuration 4, no metric changes what it counts.

**New dependency.** None.

**Cut scope reinstated.** No.

## 3. Design

### 3.1 Approach

`Handler.ConfigID` stops being only a label and also chooses the path, with two new fields beside it:
`ProductBaseline` (3′) and `WritesOff` (the static arm). Every exit of `Ask` reads its path from these three fields
through small helper methods, and the record's labels come from the same helpers. Invalidation (the dependency map,
the epoch guard, `/invalidate`) is wired in `main` for configuration 5 only.

*Alternative it beat:* five handler types behind an interface, one per configuration. That copies `Ask`'s 400 lines of
exit-path logic (the deferred record, shedding, coalescing, abandonment) five times, and every copy can drift. Here
the shared miss path stays one piece of code, so the generations of every configuration are made the same way.

Two rules hold for every configuration:
- **The miss path is the same.** Every configuration retrieves, then generates through coalescing and admission with
  the retrieved chunk IDs. So answers differ between configurations only because of a cache decision.
- **The zero value is today's path.** A `Handler` built as a struct literal (every test today) has `ProductBaseline`
  and `WritesOff` false, so it runs as before. This is why condition 1 can hold with no test edited.

```mermaid
flowchart TD
  A[POST /ask] --> B{ConfigID 1?}
  B -- yes --> R[Retrieve] --> G[Generate: coalesce + permit] --> W{writes?}
  B -- no --> T1{Tier-1 hit?}
  T1 -- yes --> H1[TIER1_HIT]
  T1 -- no --> C2{ConfigID 2?}
  C2 -- yes --> R
  C2 -- no --> ER[Embed ∥ Retrieve] --> S{search_scope}
  S -- cache: 3 --> N1[NearestTier2, k=1] --> DS[DecideSimilarity τ]
  S -- product: 3′ --> N2[NearestTier2ForProduct, k=1] --> DS
  S -- namespace: 4, 5 --> TT[tryTier2: today's cascade]
  DS -- serve --> H2[TIER2_HIT]
  TT -- serve --> H2
  DS -- refuse --> G
  TT -- refuse --> G
  W -- "1 or WritesOff: none" --> M[MISS]
  W -- "2: Tier 1 · 3–5: both tiers · 5: + Register" --> M
```

### 3.2 The paths, exactly

| | Tier-1 read | Embed | Tier-2 search | Decision | Writes on a miss | Invalidation |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | no | no | none | — | nothing | no |
| 2 | yes | no | none | — | Tier 1, `Touch`, trim | no |
| 3 | yes | yes | whole cache | sim ≥ τ | both tiers, as today | no |
| 3′ | yes | yes | same `product_id` | sim ≥ τ | both tiers, as today | no |
| 4 | yes | yes | namespace | today's rule, its arm | both tiers, as today | no |
| 5 | yes | yes | namespace | today's rule, its arm | both tiers + `Register` | yes |

- **Configurations 3 and 3′ do not need retrieval to decide.** They search whenever the embedding exists, even when
  retrieval failed or returned no chunks. The containment counterfactual (`source_overlap`) is still computed when
  retrieval returned chunks, so 3's records carry the same counterfactual as 4's.
- **Their cause** comes from `Thresholds.Judge` with `GateOff` and a decision whose `Match` is true: only `NONE` or
  `SIMILARITY` can come out. `reuse_rule` is `similarity`; `query_lane` is null.
- **A Tier-2 hit** bumps `hit_count`, touches the LRU and promotes to Tier 1 in 3 to 5, as today. **With
  `WritesOff`** none of the three runs, and neither does any write on a miss: the generation returns like the
  `NoAnswer` case, with `entry_id` "".
- **Coalescing stays in every configuration**, configuration 1 included. It is admission behaviour, not cache: without
  it, configuration 1's number of generations would depend on the load generator's concurrency (`handler.go`'s
  comment). A sequential replay never coalesces, and `coalesced` marks the requests in Phase 7.
- **Configurations 1 to 4 have no `Deps`, `Epoch` or `Invalidator`.** `/invalidate` then answers 503 as it does today
  for a nil invalidator. How `(3, on)` receives its edits is item 6.5's design.

### 3.3 Start-time rules (`main.go`)

Every rule runs before Redis, the RAG connection or the log is opened, and each error names the variable and value.

- **`CONFIG_ID`** is exactly one of `1`, `2`, `3`, `3p`, `4`, `5`. `3p` gives `ConfigID` 3 and
  `ProductBaseline` true. Unset means 5, and only when `RUN_ID` is unset (a functional run, as `make dev` is today);
  unset with `RUN_ID` set stops the gateway. `0`, `6`, `3P`, `3'`, ` 3` and set-but-empty stop it.
- **Configurations 1, 2, 3 and 3′:** `SUPPORT_GATE` must be unset or `off`, the band must be the closed one (MIXED
  off) and `SCOPE_ARM` must be off. The handler gets `GateOff` and the closed band, so the records say
  `support_gate: "off"` and `mixed_lane: "off"`: the gate did not run and no composite key was used.
- **Configurations 4 and 5:** the arm as parsed today, plus I12 at start: gate off needs MIXED off. Configuration 5
  takes any of 4's three arms (ADR-033).
- **`CACHE_WRITES`** is `on` or `off`, unset meaning `on`. Configuration 1 always runs with writes off, and
  `CACHE_WRITES=on` with it stops the gateway.
- **The index field check** runs right after `EnsureCacheIndex`: an `idx:cache` without `product_id` stops the
  gateway, and the message gives the fix (`redis-cli FT.DROPINDEX idx:cache`, without `DD`, then restart).
- The start log gets one line, `config_id=<1..5> search_scope=<…> cache_writes=<on|off>`, which `run_manifest.py`
  compares with the records, as it does for `scope_arm`.

### 3.4 The record and the contract (`interfaces.md` v0.39)

- §H gains two keys, on every record, never null, no `omitempty`:
  - `search_scope`: `none` (1, 2), `cache` (3), `product` (3′), `namespace` (4, 5). It names what the Tier-2 search
    covered, so it tells 3 from 3′ and is also a check on `config_id` (new invariant I14).
  - `cache_writes`: `on` or `off`. It is the static arm's filter for M15.
  - Old logs: no `search_scope` key reads as `namespace`, and no `cache_writes` key reads as `on`. All seven runs
    today are of that kind.
- `reuse_rule` gains the value `similarity`. I8 and I11 become one invariant: `config_id == 5` ⇒ the arm is one of
  ADR-016's three. I12 extends to configuration 5. I7's configuration filter stays as it is.
- §D: `t2:` gains `product_id`, written by the miss path from the request; `idx:cache` gains it as a TAG.
- §A: no new field. In configurations 1 and 2 the Tier-2 fields are null, as on a Tier-1 hit today.

### 3.5 Files

**Go**
- `gateway/internal/httpapi/config.go` (new):
  - `type SearchScope string` with `SearchNone`, `SearchCache`, `SearchProduct`, `SearchNamespace`.
  - `func (h *Handler) searchScope() SearchScope`, `readsTier1() bool`, `embeds() bool`, `writes() bool`,
    `cacheWrites() string`. ConfigID 0, 4 and 5 give today's path.
- `httpapi/handler.go`: two fields, `ProductBaseline bool` and `WritesOff bool`; `Ask` branches on the helpers at
  the Tier-1 read, the embed goroutine, the Tier-2 dispatch, the hit-side writes and the miss closure; the record
  takes `SearchScope` and `CacheWrites`; `PutTier2` gets `ProductID`. The `cacheStore` interface gains
  `NearestTier2` and `NearestTier2ForProduct`.
- `httpapi/cascade.go`: `func (h *Handler) trySimilarity(ctx context.Context, productID string, vec []float32,
  retrieved *ragclient.RetrieveResult, t *stageTimings) tier2Outcome`, with a `logCascade("similarity", …)` line.
- `gateway/internal/reuse/lane.go`: `const RuleSimilarity = "similarity"` and `func (t Thresholds)
  DecideSimilarity(similarity float64) NamespaceDecision` (reuse is `similarity >= t.Tau`, written so NaN refuses;
  `Match` true; `Tau` set). Pure.
- `gateway/internal/cache/tier2.go`: `Tier2Entry.ProductID`; `PutTier2` writes `product_id`; the schema adds the
  TAG; `nearest` returns it; `func (s *Store) NearestTier2ForProduct(ctx context.Context, vec []float32, productID
  string, k int) ([]Candidate, error)` (empty `productID` matches nothing, as an empty namespace does; the value
  goes through `escapeTag`); `func (s *Store) CheckCacheIndex(ctx context.Context) error`.
- `gateway/internal/telemetry/evallog.go`: `SearchScope string` (JSON key `search_scope`) and `CacheWrites string`
  (JSON key `cache_writes`), both without `omitempty`.
- `gateway/cmd/gateway/main.go`: `configFromEnv(lookup func(string) (string, bool)) (id int, productBaseline bool,
  err error)` (it reads `RUN_ID` too); `checkConfigArms(id int, lookup func(string) (string, bool), band
  reuse.LaneBand, scopeOn bool) (reuse.Gate, error)`; `writesFromEnv(lookup func(string) (string, bool), id int)
  (writesOff bool, err error)`. The wiring sets `Deps`, `Epoch` and `Invalidator` inside `if configID == 5`, so
  the text `handler.Deps = depMap` and `handler.Epoch = epochFile` stays and the two wiring tests still pass;
  their comments ("always set") are corrected. `retiredEnv`'s message ("Configuration 3 has no code path yet")
  is corrected.

**Tests (all new; the harness gains seams with a note, as its header allows)**
- `harness_test.go`: `fakeStore` gains `NearestTier2` and `NearestTier2ForProduct` (both count calls).
- `httpapi/config_paths_test.go`: conditions 2, 4 and 6. `httpapi/config45_test.go`: condition 3.
  `httpapi/writes_off_test.go`: condition 8.
- `reuse/similarity_test.go`: `DecideSimilarity` at τ, below τ, NaN.
- `cache/tier2_product_test.go` (throwaway Redis, `make test-go`): the product search; `CheckCacheIndex` on an index
  without the field.
- `cmd/gateway/config_env_test.go`: condition 5. `cmd/gateway/config_wiring_test.go`: reads `main.go` and checks
  the three invalidation assignments sit inside the configuration-5 condition and nothing else sets `ConfigID`.

**Python and Make**
- `experiments/scripts/cache_digest.py`: `digest(client) -> dict` (`sha256`, a count per prefix). It reads every
  key under the five prefixes by type (hash, string, set, sorted set with scores, list), sorts, and hashes key, type
  and value. CLI `--out FILE` refuses an existing file. `make cache-digest OUT=<file>`.
- `experiments/scripts/provenance_join.py`: `join(a: list[dict], b: list[dict]) -> dict` and `main()`. It applies
  M15 exactly: identity `(query_raw, product_id)`, decision `(cache, entry_id)`, rate changed ÷ in both, Wilson 95 %
  from `scope_trial.wilson`. It refuses: any record with `cache_writes` not `off` or `mutation` not `off`; a run whose
  arms differ across its records; side A not configuration 3 or 3′; side B not configuration 4; an identity seen twice
  in one run; fewer than two digest files, or digests that differ. Output names both arms. `make provenance-join
  RUNS="<a> <b>" DIGESTS="<files>"`.
- `run_manifest.py`: `search_scope` and `cache_writes` join `ARM_KEYS` as optional keys, and the log line is parsed.
- `point_metrics.py`: `config` is `"3p"` when `config_id` is 3 and `search_scope` is `product`.
- Tests: `experiments/tests/test_cache_digest.py`, `test_provenance_join.py`, `test_point_metrics_3p.py`, and a
  `run_manifest` case.

**Docs:** `interfaces.md` v0.39; `metrics.md` M15's "Data:" line; ADR-036; `preregistration.md` Entry 20.

### 3.6 Failure modes, silent ones first

1. **3 and 3′ pooled.** `point_metrics.py` labels both `"3"`, and `select_point.py` builds one frontier from 20 runs
   of two baselines. *Symptom: a plausible baseline number.* → condition 12.
2. **3′ on an old index.** `FT.CREATE` answers "already exists" and the old index has no `product_id`, so every 3′
   search returns nothing. *Symptom: 3′ shows 0 Tier-2 hits, read as "product scoping refuses everything".* →
   condition 7.
3. **Label without behaviour.** `ConfigID` set but a branch reads something else, so a "config 3" run serves 4's
   rule. *Symptom: Headline B compares 4 with itself, a gain near 0.* → conditions 2 and 4.
4. **A write in the static arm.** One exit path still writes (the promotion goroutine, `BumpHitCount`, `Touch`), so
   the cache drifts between the 3 and 4 runs. *Symptom: M15 joins two different caches and prints a rate.* →
   conditions 8, 9 and 10.
5. **Configuration 2 unbounded.** A miss writes Tier 1 but never touches the LRU, so trimming never sees it.
   *Symptom: configuration 2's hit rate above what its capacity allows.* → condition 2.
6. **Invalidation in configuration 3.** At `mutation: on`, a purge hides 3's staleness. *Symptom: (3, on) as fresh
   as (5, on).* → condition 6.
7. **Configurations 1 to 3 labelled `support_gate: "on"`** (unset means on). A reader that forgets the
   configuration filter pools them with gate-on runs. → conditions 4 and 5.
8. **An unset `CONFIG_ID` in a measured run.** The run is labelled 5 whatever was meant. → condition 5.
9. **The digest misses a key type**, so a changed `lru:entries` (a sorted set) reads as equal. → condition 8.
10. **4 and 5 differ at `mutation: off`** while 6.2 assumes they are one cell. → condition 3.
11. **Configuration 1 reads Tier 1.** *Symptom: hits in the no-cache baseline.* → conditions 2 and 10.

### 3.7 Edge cases

- Configuration 3 or 3′ with retrieval failed or empty: it still searches and decides; `Answer` retrieves for
  itself on a miss, as today.
- A configuration 3 candidate written with `scope` `shared`: cannot exist, because `SCOPE_ARM` is refused for 1 to 3
  and is off (ADR-031) for the fill.
- In the static arm, configuration 2 serves Tier-1 keys that a fill run promoted. That is what Tier 1 is.
- A coalesced follower with writes off reports `entry_id` "", like the leader.
- `NoAnswer` is never stored, in every configuration (unchanged).

### 3.8 Unknowns

- **Whether 4 and 5 are identical at `mutation: off`.** Reasoned yes: the map is written in the background and its
  tombstones are empty without edits. Settled by condition 3.
- **The cost of configuration 3's search over the whole cache.** FLAT over at most 346 entries; not measured, and
  item 6.2 reads no latency.
- **Whether the live index needs a rebuild.** It does, once: plan step with `FT.DROPINDEX idx:cache` (no `DD`) after
  `make cache-reset`. Condition 7 makes a forgotten rebuild stop the gateway, not mislead it.

### 3.9 Verification

| Condition | How |
| :--- | :--- |
| 1 | `make verify`, then `make test-go` |
| 2, 4, 6 | `httpapi/config_paths_test.go`, against the fakes |
| 3 | `httpapi/config45_test.go`: records compared with `request_id`, `ts`, `config_id` and the `t_*` timings left out; entry IDs renamed by order of first appearance, because they are random |
| 5 | `cmd/gateway/config_env_test.go`, a table of good and bad environments |
| 7 | `cache/tier2_product_test.go` on the throwaway Redis |
| 8 | `httpapi/writes_off_test.go` and `test_cache_digest.py` |
| 9, 12 | pytest |
| 10 | a probe in `evidence/smoke.py`, live, green pressure checked first, `citable: no` |
| 11 | the documents, read |

## 4. Findings

Written by the executor, 2026-11-18, for the main session and the author to review.

**Done condition 3, the result: configurations 4 and 5 are the same path at `mutation: off`.** `config45_test.go`
(`TestConfigurations4And5ServeTheSamePathAtMutationOff`) runs the five requests of `config_paths_test.go` and one coalesced
pair through configuration 4 and through configuration 5, in each of ADR-016's three arms (gate off and MIXED off; gate on
and MIXED off; gate on and MIXED on). The records are **equal field by field** in all three arms (7 records each:
MISS, TIER1_HIT, TIER2_HIT, MISS, MISS and the pair's two MISS), with `request_id`, `ts`, `config_id` and every `t_*`
timing left out and `entry_id` and `candidate_entry_id` renamed by order of first appearance. Configuration 5 is not its own
cell at `mutation: off`, for the requests tested; ADR-033's open point reads yes, and no new pre-registration entry is
needed for it. The test can fail: with a one-line change that made a record differ only when a dependency map was
attached, it reported the field and the request (checked, then reverted). The limits: a fake dependency map, no edits (it
is `mutation: off`), and one process.

**Where the build differs from §3 (each one line, none changes a done condition).**
- The new invariant is **I16**, not I14: I14 (the scope arm) and I15 (the fallback) already exist since v0.37.
- `Handler.SearchScopeName()` and `Handler.CacheWritesName()` are exported wrappers over the unexported helpers, because
  `main` prints the start line "read back from the handler" and is another package.
- A write-disabled miss returns a `generation` with a new `NoWrite` flag, so its record has `entry_id` `""` **and**
  `entry_sources` null (as a discard or a fallback does) while `no_answer` stays false.
- With `WritesOff`, the LRU touch on a **Tier-1 hit** is skipped too (done condition 8 lists `touch` on every exit).
- A configuration 3 or 3′ hit is recorded with `hit_scope` `"product"` (§H says `product` or `shared` on a TIER2_HIT).
- `CONFIG_ID` unset counts as a functional run when `RUN_ID` is **empty** as well as unset, as the gateway and `make dev`
  already read an empty `RUN_ID`.
- `cascade_test.go` has a comment that says a global search "cannot come back through `cacheStore` without failing to
  compile". The interface now has `NearestTier2` (§3.5 says so); the test's assertions (one search, scoped) still pass.
  The comment is stale and the test is not edited.
- `run_manifest.py` compares `search_scope` and `cache_writes` with the log (the plan's two keys). It does not compare the
  log's `config_id`, which the new start line also carries.
- Step 6.4's static run reused the questions that run `smoke-5` had stored, so 24 of its 25 requests were Tier-1 hits and
  none was a Tier-2 hit: the equal digest checks the Tier-1 path and one generating miss, and `writes_off_test.go` covers the
  other exits (`evidence/smoke.md`).
