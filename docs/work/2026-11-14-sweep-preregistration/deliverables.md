# Deliverables — Pre-register the sweep

Closed 2026-11-15 · super-plan item 6.1

## What shipped

- **Three decisions:**
  - ADR-032 makes the headline false-hit rate form a′, the error the cache adds; absolute M08 is printed beside it.
  - ADR-033 makes the support gate an arm that validation chooses by the H1 rule.
  - ADR-034 adds baseline 3′ (τ within `product_id`), read against 4 by slice.
- **`metrics.md`:** `counting-v2` (M08 → a′), then `counting-v3` (adds M22, the judge-free reuse oracle).
- **`preregistration.md`:**
  - Entries 9–14, hashed at 01:08 +0700 before any look: the metric, the τ grid and cells, the objective with the H1 and slice rules, the MIXED band, θ, and the reading rules.
  - Entries 15–17: the three looks.
  - Entry 18: M22.
- **Code** (`experiments/` only): `point_metrics.py`, `select_point.py`, `reuse_oracle.py`, their tests, and the Make targets `point-metrics`, `select-point` and `reuse-oracle`.
- **One exploratory run:** `2026-11-15T01-25-39_cfg4_gate-on-explore`. The objective refuses it by its `-explore` name.

## Files changed

- **Changed:** `docs/decisions.md`, `docs/contracts/metrics.md`, `docs/preregistration.md`, `docs/super-plan.md`, `Makefile`.
- **New:** `experiments/scripts/{point_metrics,select_point,reuse_oracle}.py`, `experiments/tests/test_{point_metrics,select_point,reuse_oracle}.py`.
- **New run folder:** `experiments/results/2026-11-15T01-25-39_cfg4_gate-on-explore/`. Its `raw/` and `judge/` are gitignored.
- **Trail:** this folder; `evidence/` holds the outputs and `evidence/private/` (gitignored) the logs.
- **Not touched:** any existing test, Go, `rag/`, `interfaces.md`, the corpus, the workload, and every frozen value outside §2.

## How it was verified (main session's own re-run, 2026-11-15)

1. `make verify` → exit 0; 109 rag and 1,485 experiments tests pass; no FAIL, no SKIPPED target.
2. ADR-032/033/034 each carry an `Invalidates:` line; M08 holds a′'s formula, filter, denominator, interval and correction, and keeps absolute M08.
3. Entries 9–14 were written at 01:08 +0700, before the first look's output (01:09:37) and before the gate-on `RUN_ID` (01:25:39).
4. `test_select_point.py` → 38 passed.
5. `test_point_metrics.py` → 24 passed; `point` on the cost run gives 22 / 80 / 94 → 0.1971.
6. `point_metrics` equals `judge/summary.json` and `scope-trial` on both trial runs (18 counts each), and the outputs reproduce byte for byte.
7. C0 = 94 of 94.
8. T1 holds and T2 is 622 of 622 on the cost run. The arm-off run gave only 462 of 606, so the fallback was used, as Entry 16 says.
9. `run-manifest-check: ok`; 9 of 9 settings equal; pressure 1 throughout; the log ends `run ended cleanly`; gate-on C0 = 96 of 96.
10. The Entries 9–14 hash `5e6dc968…` and the §1 hash `42d86a1f…` are both unchanged after Phase 8.
11. 606 of 606 records joined; slices 431 / 142 / 33 / 52.

- **Phase 8:** both oracle outputs equal goldens counted by separate code, and the Entry 9, 11 and 18 sha256 values equal their files.
- **Newcombe method 10:** equals StatsDirect's worked example (0.0562 to 0.3292).

## Numbers (all `citable: no`; corpus `v1`, validation, 606 sent, configuration 4, MIXED off, τ 0.85)

- **a′ golden values:** 0.1507 on 18 / 74 / 88, and 0.1971 on the cost run, 22 / 80 / 94.
- **Gate off → gate on** (pressure 1):
  - hits 180 → 96;
  - judged a′ 0.122 → 0.177, corrected 0.0597 → 0.1302;
  - absolute M08 judged 0.394 → 0.417.
- **2b, the gate's refusals re-judged:**
  - on the cost run (pressure 1–2, partly yellow): judged +6.5 points, a′ −5.2 points → not decided (Entry 15);
  - on the gate-on run (pressure 1): −2.2 and −6.4 points → the gate does not filter (Entry 17).
- **2c, simulated, no model, on the cost run's retrieval:** the gap condition holds at 2 of 7 τ values → a null is expected (Entry 16).
- **M22, no model:**
  - gate off: ρ 0.383 [0.345, 0.422], recall 0.634, precision 0.817; gate on: recall 0.328, precision 0.792;
  - all label false hits are same product, another cluster (33 and 20).

## Deferred and follow-ups

- **Item 6.0** builds 3′'s served path and its record label. Until then `select_point` reads 3′ as `"3p"`.
- **The author closed the task with the readings in §4 as written:** 8 for H1 and 4 for M22. A change now needs a new dated entry.
- **`replay_sim.py` (12 Nov) predates ADR-024.** Rewrite it before any further 2c use.
- **The gate-on run has no `archive.sha256`.** `make raw-archive` was not in the plan, so it was not run.
- **Before item 6.2, if wanted:** the results by origin (PQA against Claude-written), which need a dated entry. Also, with no entry needed: the author's own blind read of a workload sample, and an offline catalog-size simulation.
- **Report drafts:** the "To update when item 6.1 closes" notes in `drafts/00-abstract.md` and `drafts/01-introduction.md` are now due.
