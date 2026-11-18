# Deliverables — Configuration selection

Closed 2026-11-18 · super-plan item 6.0

## What shipped

- `CONFIG_ID` chooses the served path, not only the label: `1` no cache, `2` Tier 1 only, `3` similarity over the whole
  cache, `3p` (3′) similarity within the product, `4` the served rule in its three arms, `5` 4's arm plus invalidation.
  Unset means 5, and only without `RUN_ID`. Any other value, and an arm a configuration cannot have, stops the gateway
  before Redis or the log is opened (ADR-036).
- Invalidation (dependency map, epoch guard, `/invalidate`) is wired for configuration 5 only.
- The static-cache arm's switch, `CACHE_WRITES=off`: no write on any exit path. `make cache-digest` hashes the five
  cache prefixes so a run can show the cache did not move.
- M15's join, `make provenance-join` (`provenance_join.py`), with its refusals.
- Two record keys on every record: `search_scope` (`none`, `cache`, `product`, `namespace`) and `cache_writes`.
  `t2:` and `idx:cache` carry `product_id`; a gateway on an old index stops at start with the fix in the message.
- `point_metrics.py` labels 3′ runs `"3p"`, so 3 and 3′ are never pooled (Entry 20).

## Files changed

- Go: `httpapi/config.go` (new), `httpapi/handler.go`, `httpapi/cascade.go`, `reuse/lane.go`, `cache/tier2.go`,
  `telemetry/evallog.go`, `cmd/gateway/main.go`; the harness seam in `httpapi/harness_test.go` (+26, −0).
- New Go tests: `config_paths_test.go`, `config45_test.go`, `writes_off_test.go`, `similarity_test.go`,
  `tier2_product_test.go`, `config_env_test.go`, `config_wiring_test.go`.
- Python: `cache_digest.py`, `provenance_join.py` (new); `run_manifest.py`, `point_metrics.py`; four new tests in
  `experiments/tests/`. `Makefile`: `cache-digest`, `provenance-join`.
- Records: `interfaces.md` v0.39, `metrics.md` M15, `decisions.md` ADR-036, `preregistration.md` Entry 20.

## How it was verified

Re-run by the main session on 2026-11-18, after the executor.

1. `make verify` → exit 0; `make test-go GO_TEST_FLAGS="-count=1 -v"` → 719 passed, 0 failed, 4 skipped (`TestSeam`,
   `TestSupportLive`, `TestSupportSample`, `TestMeasureWriterDrain`: live tests, skipped without their service). Only
   test-file edit: the harness seam.
2. `TestConfigurationPaths` → 10 rows pass (1, 2, 3, 3′, 4 × 3 arms, 5 × 3 arms).
3. `TestConfigurations4And5ServeTheSamePathAtMutationOff` → equal records in all three arms (design §4). Configuration 5
   is not its own cell in 6.2.
4. `TestConfigurationPaths` labels, `TestConfigHelpersMapEachPath`, `TestMainFillsTheLabelFromTheParseOnly` → pass.
5. `TestConfigRefusals` (16 rows), `TestConfigAcceptances` (18 rows) → pass.
6. `TestMainSetsInvalidationForConfigurationFiveOnly` and the `Register` counts in `TestConfigurationPaths` → pass.
7. `TestNearestTier2ForProductReturnsOnlyThatProduct`, `TestCheckCacheIndexPassesOnTheNewIndexAndFailsOnAnOldOne` →
   pass on the throwaway Redis; live `3p` start clean after the index rebuild.
8. `TestWritesOffMakesNoWriteOnAnyExit` (configs 3 and 5) and `test_cache_digest.py` → pass.
9. `test_provenance_join.py` → pass.
10. `evidence/smoke.md` → six clean runs, equal digests (below).
11. `interfaces.md` "Current version: v0.39", M15's "Data:" line, ADR-036 and its summary row → present.
12. `test_run_manifest_config.py`, `test_point_metrics_3p.py` → pass; `shasum -a 256 point_metrics.py` = Entry 20's
    `dc63268f…`; the other files that entries pin still match.

## Numbers

All functional, `citable: no`: corpus `v2`, validation split, 25 requests a run (20 seeded queries, 5 exact repeats),
`REUSE_TAU=0.85`, memory pressure 1 before the first run and 2 (yellow) for the rest.
- `smoke-1`: MISS 25. `smoke-2`: MISS 21, TIER1_HIT 4. `smoke-3`, `smoke-3p`, `smoke-5`: MISS 20, TIER1_HIT 5.
  `smoke-4` (gate off): MISS 21, TIER1_HIT 4. One repeat in 2 and 4 was a MISS because its first answer was the
  never-stored fallback. No TIER2_HIT in any run (unrelated queries).
- Static arm (`CONFIG_ID=3 CACHE_WRITES=off`, on `smoke-5`'s cache): digest `82e93d54…` before and after; TIER1_HIT 24,
  MISS 1.

## Deferred and follow-ups

- **6.3:** the live static check exercised Tier-1 hits and one fallback miss only. Re-check the digest on the real
  static run, which will serve Tier-2 hits.
- **6.5:** configurations 1–4 answer `/invalidate` with 503; how `(3, on)` receives its edits is 6.5's design.
- `main.go`'s start-line comment says `run_manifest.py` compares `config_id`; it compares only `search_scope` and
  `cache_writes`. Fix the comment or add the check.
- `make dev SUPPORT_GATE=off` with no `RUN_ID` now stops (I12), because demo runs turn MIXED on; add `LANE_SIGMA_HI=0.20`.
- A stale comment in `cascade_test.go` (a global search "cannot come back through `cacheStore`") is left, unedited.
