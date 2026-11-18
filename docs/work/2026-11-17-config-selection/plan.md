# Plan — Configuration selection

Design: design.md (approved 2026-11-18)

Rules for every step: `.claude/rules/execution.md`. No existing test is edited (design §3.1: the zero value is
today's path). On a failed check: one quick fix, then stop and report. Never commit.

## Phase 1 — Implement (Go)

- [x] 1.1 Add `RuleSimilarity = "similarity"` and `func (t Thresholds) DecideSimilarity(similarity float64)
  NamespaceDecision` (reuse is `similarity >= t.Tau`, positive form so NaN refuses; `Match` true; `Tau` = `t.Tau`;
  `Rule` = `RuleSimilarity`). Design §3.5.
  - Files: `gateway/internal/reuse/lane.go`
  - Run: `cd gateway && go build ./... && go vet ./internal/reuse/`
  - Pass: builds, vet clean
  - Result: added `RuleSimilarity` and `Thresholds.DecideSimilarity` to reuse/lane.go; build and vet clean

- [x] 1.2 Tier-2 `product_id`: field `Tier2Entry.ProductID`; `PutTier2` writes `product_id`; `EnsureCacheIndex` adds
  a `product_id` TAG; `nearest` returns `product_id` and fills the field; new `NearestTier2ForProduct(ctx, vec,
  productID, k)` with filter `(@product_id:{escapeTag(productID)})`, empty `productID` returning nil, nil; new
  `CheckCacheIndex(ctx) error` that reads `FT.INFO idx:cache` and errors when no attribute is named `product_id`,
  the message naming the fix (`redis-cli FT.DROPINDEX idx:cache`, without `DD`, then restart). Design §3.5.
  - Files: `gateway/internal/cache/tier2.go`
  - Run: `cd gateway && go build ./... && go vet ./internal/cache/`
  - Pass: builds, vet clean
  - Result: tier2.go: ProductID field, product_id written, TAG in idx:cache, NearestTier2ForProduct, CheckCacheIndex; build and vet clean

- [x] 1.3 Record keys: `SearchScope string` with JSON key `search_scope` and `CacheWrites string` with JSON key
  `cache_writes`, no `omitempty`, each with a comment in the style of `SupportGate`. Design §3.4.
  - Files: `gateway/internal/telemetry/evallog.go`
  - Run: `cd gateway && go build ./...`
  - Pass: builds
  - Result: evallog.go: Record gains SearchScope (search_scope) and CacheWrites (cache_writes), no omitempty; build OK

- [x] 1.4 New `config.go`: `type SearchScope string` and its four constants (`none`, `cache`, `product`,
  `namespace`); `func (h *Handler) searchScope() SearchScope` (1, 2 → none; 3 → cache, or product when
  `ProductBaseline`; anything else → namespace); `readsTier1() bool` (false only for 1); `embeds() bool` (false
  for 1 and 2); `writes() bool` (false for 1 or when `WritesOff`); `cacheWrites() string` (`"off"` when
  `!writes()`). Add `ProductBaseline bool` and `WritesOff bool` to `Handler`, each with a comment saying its zero
  value is today's path. Add `NearestTier2` and `NearestTier2ForProduct` to the `cacheStore` interface.
  - Files: `gateway/internal/httpapi/config.go`, `gateway/internal/httpapi/handler.go`
  - Run: `cd gateway && go build ./internal/httpapi/`
  - Pass: builds (tests do not compile yet; step 1.5 fixes that)
  - Result: added httpapi/config.go (SearchScope + 5 helpers), Handler.ProductBaseline/WritesOff, cacheStore gains NearestTier2 and NearestTier2ForProduct; httpapi builds, tests do not compile yet (leavingStore lacks NearestTier2, as planned)

- [x] 1.5 Harness seam (its header allows it, with a note): `fakeStore` gains `NearestTier2` and
  `NearestTier2ForProduct`, both counting calls through `enter` and using `nearest` with a keep function (all
  entries; same `ProductID`). Add a comment naming this task as the one that added them. No other harness edit.
  - Files: `gateway/internal/httpapi/harness_test.go`
  - Run: `cd gateway && go vet ./internal/httpapi/`
  - Pass: the test package compiles
  - Result: harness_test.go: fakeStore gains NearestTier2 and NearestTier2ForProduct (counted via enter, noted); go vet compiles the test package

- [x] 1.6 `trySimilarity(ctx, productID, vec, retrieved, t) tier2Outcome`: returns empty when `vec` is nil; searches
  `NearestTier2` (scope cache) or `NearestTier2ForProduct` (scope product), k = 1, timed into `t.Search`; an error
  sets `SearchFailed`; a nil `Deps` skips the tombstone check, a non-nil one runs it as `productCandidate` does;
  decision `DecideSimilarity`; `EnteredBand` and the containment counterfactual only when `retrieved` has chunks;
  cause from `Thresholds.Judge(reuse.GateOff, …)`; `logCascade("similarity", …)`. Design §3.2.
  - Files: `gateway/internal/httpapi/cascade.go`
  - Run: `cd gateway && go build ./...`
  - Pass: builds
  - Result: cascade.go: added trySimilarity (cache/product search, DecideSimilarity, counterfactual only with chunks, Judge with GateOff) and a nil-safe retrievedIDs for the log line; builds

- [x] 1.7 `Ask` follows the helpers: the record literal sets `SearchScope` and `CacheWrites`; the Tier-1 read runs
  only when `readsTier1()`; the embed goroutine only when `embeds()`; Tier-2 dispatch by `searchScope()` (none →
  empty outcome; cache or product → `trySimilarity`; namespace → `tryTier2`); on a Tier-2 hit, `BumpHitCount`,
  `touch` and the promotion only when `writes()`; in the miss closure, right after the `NoAnswer` return, a return
  with no write when `!writes()` (same shape as `NoAnswer`: no entry id); `PutTier2` gets `ProductID:
  req.ProductID`. Nothing else in `Ask` moves. Design §3.2.
  - Files: `gateway/internal/httpapi/handler.go`
  - Run: `make test-go`
  - Pass: every existing test passes, unedited
  - Result: handler.go: Ask follows the helpers (labels, Tier-1 read, embed, Tier-2 dispatch, hit-side writes incl. the Tier-1 hit touch, NoWrite return after NoAnswer, PutTier2 ProductID); make test-go: all packages ok, no test edited

- [x] 1.8 `main.go`: `configFromEnv`, `checkConfigArms`, `writesFromEnv` as design §3.3 and §3.5 say, called right
  after `scopeFromEnv` and before Redis is opened; `store.CheckCacheIndex` right after `EnsureCacheIndex`;
  `handler.ConfigID`, `ProductBaseline`, `WritesOff` and `SupportGate` set from them (configs 1–3 get `GateOff` and
  the closed band); `handler.Deps = depMap`, `handler.Epoch = epochFile` and `handler.Invalidator = depMap` inside
  one `if configID == 5` block, with their "always set" comments corrected; one start line
  `config_id=%d search_scope=%s cache_writes=%s`, printed after the assignments and read back from the handler;
  `retiredEnv`'s message no longer says configuration 3 has no path. Delete `getenvInt("CONFIG_ID", 0)`.
  - Files: `gateway/cmd/gateway/main.go`
  - Run: `make test-go`
  - Pass: every existing test passes, unedited (`TestMainWiresDeps` and `TestMainWiresEpoch` included)
  - Result: main.go: configFromEnv, checkConfigArms, writesFromEnv, CheckCacheIndex, one start line, Deps/Epoch/Invalidator inside if configID == 5, getenvInt("CONFIG_ID") gone; added exported SearchScopeName/CacheWritesName on Handler for the start line; make test-go ok (TestMainWiresDeps/Epoch unedited)

## Phase 2 — Unit tests (Go)

- [x] 2.1 `DecideSimilarity`: reuse at τ, refuse just below τ, refuse NaN, `Match` true, `Rule` `"similarity"`.
  - Files: `gateway/internal/reuse/similarity_test.go`
  - Run: `make test-go`
  - Pass: new tests pass
  - Result: reuse/similarity_test.go: 5 new tests (at tau, just below, NaN, no namespace term, Judge NONE/SIMILARITY only); pass

- [x] 2.2 Done conditions 2, 4 and 6: one table over (1, 2, 3, 3′, 4 in its three arms, 5), one handler per row
  built with the harness. Same sequence per row: a fresh question (miss), its exact repeat, a paraphrase of it, a
  kettle question whose nearest seeded entry is a headphones entry at `hitCos`, and a kettle question whose nearest
  entry is a kettle entry in another namespace at `hitCos`. Check per row: each `cache` value; the fake's call counts
  for `Get`, `Put`, `PutTier2`, `NearestTier2`, `NearestTier2ForProduct`, `NearestTier2InNamespace`, the embedder
  and `Answer`; every record's `config_id`, `search_scope`, `cache_writes`, `support_gate` and `mixed_lane`
  (`"off"`, `"off"` for 1–3); for 2 with `Capacity` 1, `Touch` and `TrimToCapacity` called on a miss; with a fake
  dependency map, zero `Register` / `Invalidated` calls for 1–4 and both for 5.
  - Files: `gateway/internal/httpapi/config_paths_test.go`
  - Run: `make test-go`
  - Pass: 1 never reads or writes the cache and never hits; 2 hits only the exact repeat and makes no embed or
    Tier-2 call; 3 serves the headphones entry; 3′ refuses it and serves the other-namespace kettle entry; 4 and 5
    refuse both; labels match each row
  - Result: httpapi/config_paths_test.go: 10 rows (1, 2, 3, 3p, 4 and 5 in 3 arms) x 5 requests, cache values, fake call counts, labels, Register/epoch/tombstone counts for 5 only, plus helper-map test; make test-go ok; a mutation (config 1 reads Tier 1) made it fail, then restored

- [x] 2.3 Done condition 3: configurations 4 and 5, each of the three arms, `mutation: off`, the 2.2 sequence plus
  one coalesced pair; records compared field by field leaving out `request_id`, `ts`, `config_id` and every `t_*`
  field, with `entry_id` and `candidate_entry_id` renamed by order of first appearance.
  - Files: `gateway/internal/httpapi/config45_test.go`
  - Run: `make test-go`
  - Pass: equal records in all three arms. If not equal, the test fails and the executor stops and reports: the
    main session writes the result in design §4 and a pre-registration entry follows (ADR-033)
  - Result: httpapi/config45_test.go: configs 4 and 5 at mutation off, 3 arms, 5 requests + 1 coalesced pair (7 records each): records EQUAL in all three arms (request_id, ts, config_id, t_* left out; entry ids renamed); a mutation made it report the differing field; make test-go ok

- [x] 2.4 Done condition 8 (Go side): `WritesOff` true, configuration 5 and configuration 3, driving a Tier-1 hit, a
  Tier-2 hit, a miss, a shed (permits 1, queue 0, a held answer), an abandoned request and a failed generation;
  check the fake records zero `Put`, `PutTier2`, `Touch`, `TrimToCapacity`, `BumpHitCount` and `Register`
  calls (after `waitDeadline` for the detached goroutines), every record has `cache_writes` `"off"`, and the miss
  record has `entry_id` "".
  - Files: `gateway/internal/httpapi/writes_off_test.go`
  - Run: `make test-go`
  - Pass: all zero; labels right
  - Result: httpapi/writes_off_test.go: configs 5 and 3 with WritesOff over 7 exits (T1 hit, T2 hit, miss, shed, abandoned, held-answer miss, failed generation): 0 Put/PutTier2/Touch/Trim/Bump/Register, cache_writes off, miss entry_id ""; a writes-on control shows all six non-zero; a mutation (ungated Tier-1 touch) was caught; make test-go ok

- [x] 2.5 Done condition 5: a table over environments. Refused, each with the variable and value in the error:
  `CONFIG_ID` `0`, `6`, `3P`, `3'`, ` 3`, set-but-empty; unset with `RUN_ID` set; `3` with `SUPPORT_GATE=on`;
  `2` with `LANE_SIGMA_HI=0.60`; `1` with `SCOPE_ARM=on`; `4` and `5` with `SUPPORT_GATE=off` and
  `LANE_SIGMA_HI=0.60`; `1` with `CACHE_WRITES=on`; `CACHE_WRITES=OFF`. Accepted: each of the six values; unset
  without `RUN_ID` (→ 5); `3p` (→ 3, product baseline); `3` with `SUPPORT_GATE=off` (→ `GateOff`); `1` with
  writes unset (→ off).
  - Files: `gateway/cmd/gateway/config_env_test.go`
  - Run: `make test-go`
  - Pass: every row as listed
  - Result: cmd/gateway/config_env_test.go: 16 refusals (each names variable and value) and 18 acceptances plus a safe-values test; make test-go ok

- [x] 2.6 Done conditions 4 and 6 (main side), reading `main.go` with comments dropped, as `TestMainWiresDeps` does:
  the three invalidation assignments sit inside the one `if configID == 5` block; `handler.ConfigID =` appears once
  and is fed by `configFromEnv`'s result; `getenvInt("CONFIG_ID"` is gone; the start line is printed after the
  assignments.
  - Files: `gateway/cmd/gateway/config_wiring_test.go`
  - Run: `make test-go`
  - Pass: new tests pass
  - Result: cmd/gateway/config_wiring_test.go: 3 tests read main.go (comments dropped): the 3 invalidation assignments only in the one if configID == 5, one ConfigID assignment fed by configFromEnv, no getenvInt("CONFIG_ID", parses before Redis/RAG/log, start line after the assignments and read back from the handler; make test-go ok

## Phase 3 — Integration test (Redis)

- [x] 3.1 Done condition 7, on the throwaway Redis: `PutTier2` stores `product_id`; `NearestTier2ForProduct` returns
  only that product's entries, including a product id with `-`; empty id returns nothing; `CheckCacheIndex` passes on
  the new index and fails on an index created without the field (create it by hand in the test, under a test-only
  name or after dropping, as `tier2_index_ready_test.go` does).
  - Files: `gateway/internal/cache/tier2_product_test.go`
  - Run: `make test-go`, then `make test-isolation-check`
  - Pass: new tests pass; the live server keeps its indexes
  - Result: cache/tier2_product_test.go: product_id stored, NearestTier2ForProduct exact and escaped (hyphen id, prefix id, unknown, empty), CheckCacheIndex fails on an old index (message names product_id and the fix) and passes on the new; make test-go and make test-isolation-check ok, live idx:corpus and idx:cache still listed

## Phase 4 — Python and Make

- [x] 4.1 `cache_digest.py`: `digest(client) -> dict` as design §3.5; CLI `--out FILE` (refuses an existing file),
  writes `{"sha256", "counts", "written_at"}`. `make cache-digest OUT=<file>` (refuses without `OUT`).
  - Files: `experiments/scripts/cache_digest.py`, `Makefile`
  - Run: `make lint`
  - Pass: clean
  - Result: added experiments/scripts/cache_digest.py (digest(client), CLI --out refuses an existing file) and make cache-digest OUT= (refuses without OUT); make lint clean

- [x] 4.2 Test it with a fake client: equal states give equal hashes in any key order; changing one field of a
  hash, one member of a set, one score of a sorted set, one string and one list item each changes the hash; keys
  outside the five prefixes are ignored.
  - Files: `experiments/tests/test_cache_digest.py`
  - Run: `make test`
  - Pass: new tests pass
  - Result: experiments/tests/test_cache_digest.py: 17 tests (order-independent; one field/member/score/string/list item/list order each change the hash; outside-prefix keys ignored; unknown type raises; CLI refuses an existing file); make test: go ok, rag 109 passed, experiments 1684 passed

- [x] 4.3 `provenance_join.py`: `join(a, b) -> dict` and `main()` as design §3.5, M15 exactly; Wilson from
  `scope_trial.wilson`; every refusal of §3.5 raises with a message naming the run and the reason. `make
  provenance-join RUNS="<a> <b>" DIGESTS="<files>"`.
  - Files: `experiments/scripts/provenance_join.py`, `Makefile`
  - Run: `make lint`
  - Pass: clean
  - Result: added experiments/scripts/provenance_join.py (join, check_digests, main; every refusal raises JoinRefused naming the run) and make provenance-join; make lint clean

- [x] 4.4 Done condition 9: fixtures of two runs; a known count of changed decisions gives that rate and its Wilson
  interval; each refusal case raises (writes on, mutation on, mixed arms in one run, side A not 3 or 3′, side B not
  4, a repeated identity, one digest file, two different digests).
  - Files: `experiments/tests/test_provenance_join.py`
  - Run: `make test`
  - Pass: new tests pass
  - Result: experiments/tests/test_provenance_join.py: 29 tests (3 of 10 changed -> 0.3, Wilson [0.1078, 0.6032]; both arms named; refusals: writes on or absent, mutation, mixed arms, no arm name, side A not 3/3p, side B not 4, repeated identity, empty side, 0/1 digest, two different digests, CLI); make test: experiments 1713 passed

- [x] 4.5 `run_manifest.py`: `search_scope` and `cache_writes` join `ARM_KEYS` and `OPTIONAL_ARM_KEYS`, and
  `parse_gateway_log` reads them from the new start line (optional, as `scope_arm`). `point_metrics.py`: `config` is
  `"3p"` when `config_id` is 3 and `arms.search_scope` is `"product"`; nothing else changes.
  - Files: `experiments/scripts/run_manifest.py`, `experiments/scripts/point_metrics.py`
  - Run: `make lint`
  - Pass: clean
  - Result: run_manifest.py: search_scope and cache_writes join ARM_KEYS/OPTIONAL_ARM_KEYS, parse_gateway_log reads them from the new start line, log-vs-record check loops LOG_ARM_KEYS; point_metrics.py: config_label gives "3p" for config 3 + search_scope product; make lint clean; point_metrics.py sha256 now dc63268f... (was 16830081...)

- [x] 4.6 Done condition 12: a run_manifest case (records and log with the two keys give them in `arms`; a log
  without them still works) and a point_metrics case (config 3 + product → `"3p"`, config 3 + cache → `"3"`,
  config 4 → `"4"`, an old manifest without `search_scope` → `"3"` or `"4"` as before).
  - Files: `experiments/tests/test_run_manifest_config.py`, `experiments/tests/test_point_metrics_3p.py`
  - Run: `make test`
  - Pass: new tests pass, and every existing Python test still passes
  - Result: test_run_manifest_config.py (14 cases) and test_point_metrics_3p.py (14 cases): keys in arms, old log still works, log/record mismatch refused, 3+product -> "3p", 3+cache -> "3", 4 -> "4", old manifest unchanged, select_point keeps 3 and 3p apart; make test: experiments 1741 passed, lint clean

## Phase 5 — Records

- [x] 5.1 `interfaces.md` v0.39 as design §3.4: §D (`product_id`, the TAG), §H (the two keys, their reading rule for
  old logs, `reuse_rule` `similarity`, I8 and I11 restated, I12 extended, new I14, the start checks), the versioning
  row. `metrics.md` M15: "Data:" names `provenance_join.py` and `make provenance-join`.
  - Files: `docs/contracts/interfaces.md`, `docs/contracts/metrics.md`
  - Run: `grep -n "v0.39" docs/contracts/interfaces.md`
  - Pass: the version line and the row are there
  - Result: interfaces.md v0.39 (status line, §A note, §D product_id + index check, §H keys/rows/reuse_rule/support_gate, I8+I11 restated, I12 extended, new I16 because I14 was already the scope arm, Configuration selection section, join note, §I arms, versioning row); metrics.md M15 Data: line names provenance_join.py and make provenance-join; grep finds the version line and the row

- [x] 5.2 ADR-036 in `decisions.md`, in the log's format, holding design §3.2–§3.4's choices (the `CONFIG_ID`
  values and unset rule; the arms of 1–3; invalidation in 5 only; coalescing and retrieval in every configuration;
  the two record keys; `CACHE_WRITES`), with `Invalidates:` "none — no run selected a path; the seven runs labelled
  4 read as `search_scope: namespace`, `cache_writes: on`". Add it to the summary table.
  - Files: `docs/decisions.md`
  - Run: `grep -n "ADR-036" docs/decisions.md`
  - Pass: the entry and its summary row
  - Result: decisions.md: ADR-036 added (the six values, unset rule, paths, arms of 1-3, invalidation in 5 only, retrieval/coalescing everywhere, two keys, CACHE_WRITES, index check, 3p label) with its Invalidates line, and a summary-table row; grep finds both

- [x] 5.3 `preregistration.md` Entry 20, dated with `date '+%F %H:%M %z'`: `point_metrics.py`'s new sha256
  (`shasum -a 256 experiments/scripts/point_metrics.py`), Entry 19's old one, the one change (the `3p` label) and
  that counting is unchanged; the other pinned files still equal their pins (check each as Entry 19 lists them).
  - Files: `docs/preregistration.md`
  - Run: `shasum -a 256 experiments/scripts/point_metrics.py`
  - Pass: the hash in Entry 20 equals the printed one
  - Result: preregistration.md Entry 20 (2026-11-18 00:53 +0700): point_metrics.py sha256 dc63268f... (Entry 19 pinned 16830081...), one change = the 3p label, counting unchanged; the 11 other pinned files each equal their pin and Entries 9-14 still hash to 5e6dc968...; printed hash equals Entry 20 hash

## Phase 6 — Live smoke (`citable: no`)

Before each command that loads a model: `sysctl kern.memorystatus_vm_pressure_level`. Every step here is `citable:
no`, so 2 (yellow) may run and is written next to its result (`execution.md`); 4 (red) stops and reports. Records go under `evidence/private/` (gitignored: they hold PQA text); only counts go in `evidence/`.

- [x] 6.1 Rebuild the index once: no gateway running; `make cache-reset`; `redis-cli FT.DROPINDEX idx:cache` (no
  `DD`); `make corpus-index-check` (`v2`).
  - Run: as listed
  - Pass: reset passes its own checks; `FT._LIST` no longer has `idx:cache`; the corpus check passes
  - Result: no gateway running; make cache-reset passed its own checks (deleted t1 732, t2 346, lru 347, dep 591, entry 733; corpus: 997; indexes unchanged); redis-cli FT.DROPINDEX idx:cache (no DD) -> OK, FT._LIST now only idx:corpus; make corpus-index-check (v2): PASS, 997 chunks. Pressure level 1 (green), no model loaded in this step

- [x] 6.2 Write the probe `evidence/smoke.py`: 20 validation queries of `v2` (`judge_references.load_split`), drawn
  with seed 20261118, then 5 of them again word for word; posts each to `:8080/ask`; then reads the run's
  `raw/requests.jsonl` and prints counts by `cache` and the set of `config_id`, `search_scope`, `cache_writes`,
  `support_gate`, `mixed_lane`; exits 1 on a record that contradicts its path (any hit in 1; a `TIER2_HIT` in 1 or 2;
  a label not as design §3.3).
  - Files: `docs/work/2026-11-17-config-selection/evidence/smoke.py`
  - Run: `python3 -m py_compile docs/work/2026-11-17-config-selection/evidence/smoke.py`
  - Pass: compiles
  - Result: wrote evidence/smoke.py (20 v2 validation queries, seed 20261118, 5 repeated; posts to :8080; reads raw/requests.jsonl; prints counts and label sets; exits 1 on a contradiction, 2 at pressure 4); py_compile OK, ruff clean

- [x] 6.3 For each of `1`, `2`, `3`, `3p`, `4` (gate off, MIXED off), `5` (gate on, MIXED off), in that order:
  `make cache-reset`; start `make dev` with `CONFIG_ID=<c> RUN_ID=smoke-<c> RESULTS_DIR=<trail>/evidence/private/runs`
  (and `SUPPORT_GATE=off` for 4), `REUSE_TAU=0.85`, in the background with its log in `evidence/private/`; run the
  probe; stop the gateway with SIGINT and wait for `gateway: run ended cleanly`. citable: no.
  - Run: as listed
  - Pass: each start log has its `config_id=… search_scope=… cache_writes=…` line; the probe exits 0 six times;
    counts copied to `evidence/smoke.md`
  - Result: six runs (1, 2, 3, 3p, 4 gate off, 5 gate on): each start log has its config_id=... search_scope=... cache_writes=... line, probe exit 0 six times (25 records each, no contradiction), every gateway ended cleanly; counts in evidence/smoke.md; pressure 1 before run 1, 2 (yellow, allowed: citable no) before the others

- [x] 6.4 The static arm on what run `5` left: `make cache-digest OUT=<trail>/evidence/digest-before.json`; start
  `make dev` with `CONFIG_ID=3 CACHE_WRITES=off RUN_ID=smoke-static`; run the probe; stop; `make cache-digest
  OUT=<trail>/evidence/digest-after.json`. citable: no.
  - Run: as listed
  - Pass: the two `sha256` values are equal; every record has `cache_writes` `"off"`; result in `evidence/smoke.md`
  - Result: digest-before and digest-after sha256 EQUAL (82e93d54...; counts t1 19, t2 19, lru 19, dep 66, entry 19); static run smoke-static (CONFIG_ID=3 CACHE_WRITES=off): start line config_id=3 search_scope=cache cache_writes=off, 25 records all cache_writes off, TIER1_HIT 24 + MISS 1 (entry_id empty), probe exit 0, clean end; weak: only Tier-1 hits and one generating miss, no TIER2_HIT; pressure 2 (yellow, allowed: citable no); result in evidence/smoke.md

- [x] 6.5 Leave Redis clean: `make cache-reset`.
  - Run: `make cache-reset`
  - Pass: passes its own checks
  - Result: make cache-reset passed its own checks (deleted t1 19, t2 19, lru 19, dep 66, entry 19; corpus: 997 keys; FT._LIST idx:cache and idx:corpus); no gateway running, ports 8080 and 50051 free

## Phase 7 — Run and verify

- [x] 7.1 `make verify`
  - Pass: no FAIL; any SKIPPED target listed by name
  - Result: make verify exit 0: lint clean, go build ok, go tests ok, rag 109 passed, experiments 1741 passed; no FAIL; no SKIPPED target
- [x] 7.2 Done condition 1 — `make verify` and `make test-go`: no FAIL; `git diff --stat -- '*_test.go'` shows only
  new test files and the one harness seam of 1.5
  - Result: make verify exit 0 (no FAIL, no SKIPPED) and make test-go -count=1 all ok; git diff --stat -- "*_test.go" shows only harness_test.go, 26 insertions and 0 deletions (the 1.5 seam); the other 11 test files are new (untracked); no tracked Python test changed
- [x] 7.3 Done condition 2 — `make test-go`: the tests of `config_paths_test.go` pass
  - Result: TestConfigurationPaths (10 rows) and TestConfigHelpersMapEachPath pass under make test-go -count=1
- [x] 7.4 Done condition 3 — `config45_test.go` passes; its result written in design §4
  - Result: TestConfigurations4And5ServeTheSamePathAtMutationOff passes: records EQUAL in all three arms; result written in design.md section 4
- [x] 7.5 Done condition 4 — `config_paths_test.go` labels and `config_wiring_test.go` pass
  - Result: config_paths_test.go labels (config_id, search_scope, cache_writes, support_gate, mixed_lane on every record of 10 rows) and config_wiring_test.go (3 tests) pass
- [x] 7.6 Done condition 5 — `config_env_test.go` passes
  - Result: config_env_test.go passes (TestConfigRefusals 16 rows, TestConfigAcceptances 18 rows, TestConfigErrorsReturnSafeValues)
- [x] 7.7 Done condition 6 — the `Register` counts in `config_paths_test.go` and the wiring test pass
  - Result: config_paths_test.go: configuration 5 made 3 Register calls (one per write-back), ran the tombstone check and read the epoch 3 times; configurations 1-4 are built without Deps/Epoch as main wires them; TestMainSetsInvalidationForConfigurationFiveOnly passes
- [x] 7.8 Done condition 7 — `tier2_product_test.go` passes under `make test-go`; step 6.3 saw a clean `3p` start
  - Result: tier2_product_test.go (3 tests) passes under make test-go on the throwaway Redis; step 6.3 saw a clean 3p start (config_id=3 search_scope=product, index check passed)
- [x] 7.9 Done condition 8 — `writes_off_test.go` and `test_cache_digest.py` pass
  - Result: writes_off_test.go (4 rows incl. writes-on control) and test_cache_digest.py (17 tests) pass
- [x] 7.10 Done condition 9 — `test_provenance_join.py` passes
  - Result: test_provenance_join.py passes (29 tests); with the other three new Python test files: 74 passed
- [x] 7.11 Done condition 10 — `evidence/smoke.md` shows six clean probe runs and equal digests (citable: no)
  - Result: evidence/smoke.md: six clean probe runs (exit 0, clean end, labels right) and equal digests (82e93d54... before and after); pressure 1 for the first run, 2 (yellow, allowed: citable no) for the rest
- [x] 7.12 Done condition 11 — `interfaces.md` v0.39, M15's "Data:" line and ADR-036 are present
  - Result: interfaces.md "Current version: v0.39" and its versioning row, metrics.md M15 Data: names provenance_join.py, decisions.md ADR-036 entry and summary row are present
- [x] 7.13 Done condition 12 — `test_run_manifest_config.py` and `test_point_metrics_3p.py` pass; Entry 20's hash
  equals `shasum -a 256 experiments/scripts/point_metrics.py`
  - Result: test_run_manifest_config.py (14) and test_point_metrics_3p.py (14) pass; Entry 20 hash dc63268ffb291293342acd0943c8c7d7e14b0814af6d8ad6e4afbe59c61c52eb equals shasum -a 256 experiments/scripts/point_metrics.py
