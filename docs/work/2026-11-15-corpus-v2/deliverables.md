# Deliverables — Corpus and workload `v2`

Closed 2026-11-16 · super-plan item 6.0b · ADR-035 · `interfaces.md` v0.38 · pre-registration Entry 19

## What shipped

- **`v2`, frozen** (`data/v2-freeze.json`, at `8cc631b`): `v1`'s 152 products and 12 policy documents byte for byte,
  plus 5 departments, 125 products and 13 policy documents. 9 departments, 302 documents, 997 chunks. Snapshot
  digest `2d4cfd60…`.
- **The workload**: 2,759 queries (1,274 from `v1`, 16 of them re-targeted by R10; 1,485 new), validation 1,385 and
  test 1,374, split by merged cluster unit. K / capacity: 2,759 / 690, 1,385 / 346, 1,374 / 344.
- **References** from the pinned writer for every query of both splits (606 of validation copied from `v1`).
- **One profile module** (`dataset_profile.py`): every bound tool takes `--dataset v1|v2`. The Makefile default is now
  `v2`; the test recipes pin `v1`, and a `v1` command needs `DATASET_VERSION=v1`.
- **Records**: ADR-035, `data-card.md` §8, `interfaces.md` v0.38 (the manifest's freeze path follows the version),
  pre-registration Entry 19 (`point_metrics.py` re-pinned for the `v2` split names; counting unchanged).

## Files changed

- Code: `experiments/scripts/` — `dataset_profile.py` (new), `build_pqa.py`, `select_pqa.py`, `check_policies.py`,
  `build_workload.py` (the R10–R13 rules, the unit merge, the read drops), `corpus_gate.py`, `freeze_corpus.py`,
  `judge_references.py` (reuse, the test split), `judge.py`, `replay.py`, `run_manifest.py`, `point_metrics.py`;
  `Makefile`. Nothing under `gateway/` or `rag/src`.
- Tests: 6 new files in `experiments/tests/`; no test that existed at `6b452ab` was changed.
- Data: `data/v2-freeze.json`, `data/workload-v2-manifest.json`, `data/pqa-manifest-v2.json` (tracked); the corpus,
  workload and references stay gitignored (Amazon-PQA).
- Docs: `decisions.md`, `data-card.md`, `contracts/interfaces.md`, `preregistration.md`, `super-plan.md`.

## How it was verified

The main session ran every condition itself (Phase 10, `evidence/h/`).
1. `make verify` → exit 0, 109 + 1,667 passed, nothing SKIPPED; the test diff against `6b452ab` is new files only.
2. `corpus-verify` (v1) → PASS; `v1-hashes.txt` → 179 of 179 OK.
3. Containment 164 of 164; 9 departments (38 × 4, 25 × 5); `pqa-verify` → 15 sources match, all parse.
4. `policy-check` → PASS, G5 included; the Claude read's findings fixed or answered.
5. `floors` → fails only on the three accepted shortfalls (below); `workload-verify` → PASS.
6. The read of 60 → 4 breaks; 3 dropped, 1 kept and answered.
7. Two gate runs equal; G1 69 against 50, G2–G5 pass; the freeze holds K and capacity.
8. In green: ingest (997 chunks), docmeta, `corpus-index-check` and `seam-check` → PASS.
9. References equal K on both splits; `judge-gold-check` → ok; `reuse.txt` → exit 0.
10. `run-manifest-check` → ok; judge, `point-v2.json` and `oracle-v2.json` joins complete.
11. `DATASET_VERSION=v1 make point-metrics` on the 2026-11-01 run → 22 / 80 / 94 → 0.1971; Entries 9–14 hash equal.
12. ADR-035, data card §8 and `interfaces.md` v0.38 checked against the evidence; data-card tests pass.

## Numbers

- **Accepted shortfalls** (`v2`, workload counts, no pressure dependence): B-cross 26 (validation) and 29 (test)
  against 50; reachable B-cross 1 per split against 4; real-wording share 87 / 336 = 0.259 against `v1`'s 0.333.
- **Gate** (`v2`, two runs, pressure green, 0 readings not green): G1 69 pairs against 50.
- **Update set** (`v2` validation, pressure yellow, `citable: no`): 20 of 20 edited chunks retrieved by ≥ 5 clusters,
  five at exactly 5.
- **End-to-end run** `2026-11-16T20-16-46_cfg4_v2-smoke-explore` (`v2` validation; configuration 4, mutation off, gate
  off, MIXED off, scope off, τ 0.85, capacity 346; pressure green in 37 of 38 readings, one yellow; **`citable: no`**):
  525 of 1,385 hits; a′ 90 / 525 = 0.171 judged, 0.133 corrected; M22 recall 0.782, precision 0.861.
- References written under yellow pressure (`citable: no`; the text does not depend on pressure; kept by the author).

## Deferred and follow-ups

- Item 6.0 (configuration selection) still blocks 6.2; the sweep now runs on `v2`.
- The noise floor (ADR-026) is assumed, not measured, on `v2`; the report must say so.
- Some Makefile help lines and the `WORKLOAD`/`RUN1`/`RUN2` defaults follow the version silently; a `v1` command must
  name `v1`.
- Open question for 6.2: report the headline also by query origin (real wording against Claude-written), marked
  exploratory.
