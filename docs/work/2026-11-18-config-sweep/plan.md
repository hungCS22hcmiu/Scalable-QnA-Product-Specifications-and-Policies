# Plan — The configuration sweep

Design: design.md (approved 2026-11-18)

Changed before approval (2026-11-29, the author's order: this task's code first, then item 7.0, then the runs): Phase 3
ends on a pause at 3.3; the pin check and the pre-registration entry move to Phase 3b, just before the pilot; the two
entries are named by role, not by number, because item 7.0 may add one first.

Who runs what. The `executor` runs Phases 1–3, then stops at 3.3; it is continued for Phase 3b when the author lifts the
pause. Phases 4, 5 and 7 are runs of many hours. The main
session runs them in the background, or the author runs them from a terminal (U1: the editor and agents may need to be
closed to stay green). The executor is continued for Phases 6, 8 and 9. Every `STOP` step waits for the author.
Phase 10 was added at build (2026-11-29, the author's request, §3 D2). It runs before 3.3's commit, so the commit holds
it.

Memory pressure: `make sweep` waits for level 1 before each cell and records it during the run. Before starting any
`make sweep` that is not `DRY=1`, also read `sysctl kern.memorystatus_vm_pressure_level` by hand and write it in the
step's Result.

## Phase 1 — Implement

- [x] 1.1 The pressure record: `read_pressure`, `pressure_block` (with `covers_run`: first sample at or before the first
  record's `ts`, last at or after the last record's, no gap over 60 s; `green`), `admissibility(records, log,
  pressure=None)`, `build_manifest(..., pressure_path=None)` (version 2 with a `pressure` block before
  `admissibility`, version 1 without), `REQUIRED_V2` in `manifest_problems`, `pressure_refusal`, and `write --pressure`.
  Compare times as parsed UTC times (`ts` is RFC 3339 with nanoseconds, §3 U3).
  - Files: `experiments/scripts/run_manifest.py`
  - Run: `DATASET_VERSION=v1 pytest experiments/tests/test_run_manifest.py experiments/tests/test_run_manifest_config.py experiments/tests/test_run_manifest_end.py experiments/tests/test_run_manifest_scope.py -q`
  - Pass: every existing test passes, unedited
  - Result: added the pressure record to run_manifest.py (read_pressure, pressure_block, admissibility(pressure=), build_manifest(pressure_path=), REQUIRED_V2, pressure_refusal, write --pressure and --require-pressure); 197 existing manifest and dataset-option tests pass unedited. The refusal is behind --require-pressure (make passes it) because existing tests call write with a plain RUN_ID.
- [x] 1.2 `run-manifest` takes `PRESSURE=` and passes `--pressure` when it is set; `select-point` passes
  `--workload $(or $(WORKLOAD),data/workload-$(DATASET_VERSION)-validation.json)`.
  - Files: `Makefile`
  - Run: `make -n run-manifest RUN_ID=x GATEWAY_LOG=y SPLIT=validation PRESSURE=z` and `make -n select-point RUNS=a`
  - Pass: the first prints `--pressure "z"`; the second prints `--workload data/workload-v2-validation.json`
  - Result: run-manifest takes PRESSURE= and always passes --require-pressure; select-point passes --workload data/workload-v2-validation.json (the global WORKLOAD default is ignored unless given on the command line, since the Makefile already sets WORKLOAD for corpus-gate).
- [x] 1.3 `sweep.py`, the cells: `load_cells`, `write_cells(out)` (refuses an existing file), `capacity_for(split)` from
  `data/v2-freeze.json`, `env_for(cell, split, run_id, capacity, base_env)` (removes the 15 gateway variables of §3,
  sets the table's), `run_id_for(cell, split, now)`.
  - Files: `experiments/scripts/sweep.py`
  - Run: `python3 -c "import sys; sys.path.insert(0, 'experiments/scripts'); import sweep"`
  - Pass: imports with no error
  - Result: sweep.py: load_cells, write_cells, capacity_for, env_for (removes the 15 variables), run_id_for; imports clean.
- [x] 1.4 `sweep.py`, the state: `runs_of(cell, split, results_dir)` (match by manifest values, §3 "The state of a
  cell"; a folder with no manifest by its `RUN_ID`), `state_of(run_dir)` (the seven states of the table),
  `status(cells, split, results_dir, git)` (the table, exactly one done run per cell, `dirty` false, the
  `git diff --quiet` tree check), `done_ids`.
  - Files: `experiments/scripts/sweep.py`
  - Run: same import as 1.3
  - Pass: imports with no error
  - Result: sweep.py: runs_of, state_of (seven states), status, done_ids; imports clean. Config 1 matches cache_writes off (it never writes), the others on.
- [x] 1.5 `sweep.py`, one cell: the `Deps` it is given (run a make target, start the gateway in its own process group,
  read pressure, poll `/stats`, check a port, clock, sleep, git), `wait_green` (at most 30 min), the `Sampler` thread
  (one `{"t", "level"}` line every 15 s), and `run_cell` in the order of §3's diagram: one SIGINT, then wait at most
  120 s; `ollama stop` with the manifest's `generator.model`; `point-metrics` output to `<SWEEP_EVIDENCE>/points/`.
  - Files: `experiments/scripts/sweep.py`
  - Run: same import as 1.3
  - Pass: imports with no error
  - Result: sweep.py: Deps, Sampler, wait_green, run_cell, finish_run in the order of the diagram; imports clean.
- [x] 1.6 `sweep.py`, the command: `run` (`--split --cells --dry --limit --evidence`; skip done cells, judge "to
  judge" runs, start the rest; repeat not green once in a row within this call, stop on every other state, exit 3 when
  pressure is not 1 within 30 min; on SIGINT/SIGTERM stop the gateway with one SIGINT and exit), the test-split guard
  (the cell file tracked and unchanged from `HEAD`, its sha256 in `docs/preregistration.md`), `status` (`--ids`) and
  `write-cells`. It never removes, renames or rewrites anything under `experiments/results/`.
  - Files: `experiments/scripts/sweep.py`
  - Run: `python3 experiments/scripts/sweep.py --help`
  - Pass: lists `run`, `status`, `write-cells`
  - Result: sweep.py: run (--split --cells --dry --limit --evidence), test-split guard, status (--ids), write-cells; --help lists all three; never touches results/ except each run's own pressure.jsonl.
- [x] 1.7 Write the cell file.
  - Files: `experiments/sweep/cells-v2-validation.json`
  - Run: `python3 experiments/scripts/sweep.py write-cells --out experiments/sweep/cells-v2-validation.json`
  - Pass: 52 objects; a second run of the same command refuses because the file exists
  - Result: wrote experiments/sweep/cells-v2-validation.json (52 cells); a second run refuses (exit 2, file exists).
- [x] 1.8 `headline_b.py`: `plan`, `check_test_run`, `read_b` (the six rows of §3), `read_partition`
  (`select_point.vs_3prime` on gold POLICY), `main` with `plan` (writes, refuses an existing file) and `read`
  (recomputes `plan`, refuses a difference, prints §3's list). It imports `select_point` and `point_metrics`; it copies
  no rule from them.
  - Files: `experiments/scripts/headline_b.py`
  - Run: `python3 experiments/scripts/headline_b.py --help`
  - Pass: lists `plan` and `read`
  - Result: added experiments/scripts/headline_b.py: plan, check_test_run, read_b (six rows), read_partition, main with plan and read; --help lists plan and read.
- [x] 1.9 The Makefile targets of §3 "Commands": `sweep`, `sweep-status`, `test-plan`, `headline-b`, with
  `SWEEP_EVIDENCE ?= docs/work/2026-11-18-config-sweep/evidence`.
  - Files: `Makefile`
  - Run: `make help | grep -E 'sweep|test-plan|headline-b'`
  - Pass: four lines, each with a `##` description
  - Result: added sweep, sweep-status, test-plan, headline-b and SWEEP_EVIDENCE to the Makefile; make help shows the four (a fifth line is the old footprint target, which says "sweep's").
- [x] 1.10 The dry run.
  - Run: `make sweep DRY=1`
  - Pass: prints 52 cells with their environments (`CACHE_CAPACITY=346` on each), starts nothing, exits 0
  - Result: make sweep DRY=1 prints 52 cells, each with CACHE_CAPACITY=346, exits 0, starts nothing; results/ untouched.

## Phase 2 — Unit tests

- [x] 2.1 `test_run_manifest_pressure.py`: a full green block; one sample of 2; one of 4; an unread level; a gap over
  60 s; first sample after the first record; last sample before the last record; admissible needs green; version 1
  unchanged without a path; version 2 requires the four fields; `pressure_refusal` refuses a plain `RUN_ID` and allows
  one ending in `-explore`.
  - Files: `experiments/tests/test_run_manifest_pressure.py`
  - Run: `DATASET_VERSION=v1 pytest experiments/tests/test_run_manifest_pressure.py -q`
  - Pass: all pass
  - Result: added experiments/tests/test_run_manifest_pressure.py; 31 tests pass (block, coverage both ends, gap, times as times, unread, admissible needs green, v1 unchanged, REQUIRED_V2, refusal).
- [x] 2.2 `test_sweep_cells.py`: Entry 10 spelled out in the test (the ten τ values, 1 and 2 once, 3, 3p and 4's three
  arms ten times each); the file has exactly these 52 cells, no other, no repeat; `capacity_for("validation")` is 346 and
  `capacity_for("test")` 344; `env_for` gives `MUTATION=off` and `SCOPE_ARM=off` on every cell.
  - Files: `experiments/tests/test_sweep_cells.py`
  - Run: `DATASET_VERSION=v1 pytest experiments/tests/test_sweep_cells.py -q`
  - Pass: all pass
  - Result: added experiments/tests/test_sweep_cells.py; 16 tests pass (Entry 10 spelled out, 52 cells, no repeat, capacity 346/344, env_for MUTATION and SCOPE_ARM off, 15 variables removed).
- [x] 2.3 `test_sweep.py`, with fakes for make, the gateway, pressure, ports, clock and git, on a fake results tree:
  the steps in order; waits while pressure is 2, then runs; exit 3 after 30 min of 2; refuses while :8080 or :50051 is
  in use; a not-green run is repeated once under a new `RUN_ID`, and a second stops the sweep; a not-admissible run, a
  `judge.partial/`, and a run with `UNPARSED` each stop it; resume skips a done cell and judges a "to judge" run without a
  new replay; two done runs for one cell stop it and fail `status`; `env_for` removes each of the 15 variables when set
  in the base environment; the results tree hashes the same before and after, except the new runs' own files; one
  SIGINT on stop; the test-split guard refuses an uncommitted file and a sha256 absent from `preregistration.md`;
  `status` exits 0 only when every condition-5 rule holds, and fails on capacity 0, a τ that is not the cell's, `dirty`
  true, and a changed `gateway/` between two shas.
  - Files: `experiments/tests/test_sweep.py`
  - Run: `DATASET_VERSION=v1 pytest experiments/tests/test_sweep.py -q`
  - Pass: all pass
  - Result: added experiments/tests/test_sweep.py; 64 tests pass on fakes (step order, wait and exit 3, busy ports, not green once and twice, other failures stop, resume, two done runs, tree hash, one SIGINT, guard, status, dry run); two mutations of sweep.py were caught and reverted.
- [x] 2.4 `test_headline_b.py`, on hand-made `point_metrics`-shaped dicts: one case per row of §3's `read_b` table;
  `read_partition` beats, holds where 3′ cannot, null; `plan` joins a point chosen by both rows into one cell and adds 1
  and 2; `read` refuses a test file with one τ changed; `check_test_run` refuses split validation, capacity 346, an arm
  that differs, not green, and a first record before the entry.
  - Files: `experiments/tests/test_headline_b.py`
  - Run: `DATASET_VERSION=v1 pytest experiments/tests/test_headline_b.py -q`
  - Pass: all pass
  - Result: added experiments/tests/test_headline_b.py; 42 tests pass (six read_b rows, read_partition beats/holds/null, plan joins and adds 1 and 2, read refuses a changed tau/arm/role, check_test_run refusals, render); a mutation of read_b was caught and reverted.
- [x] 2.5 Everything together.
  - Run: `make lint && make test`
  - Pass: no FAIL; SKIPPED targets named
  - Result: make lint and make test: no FAIL, nothing SKIPPED; Go tests ok, rag 109 passed, experiments 1894 passed (ruff found via ~/Library/Python/3.13/bin on PATH).

## Phase 3 — Records

- [x] 3.1 `interfaces.md` §I to v0.40: manifest version 2, the `pressure` block and its keys, `covers_run` and `green`,
  `admissibility.green`, the refusal without samples, and that the judge's readings stay in `judge/summary.json`
  (D1). Bump "Current version".
  - Files: `docs/contracts/interfaces.md`
  - Run: `grep -n 'v0.40' docs/contracts/interfaces.md`
  - Pass: the version line and the §I text
  - Result: interfaces.md to v0.40: status line, §I manifest version 2 (pressure block, admissibility.green, PRESSURE= and the refusal, judge readings stay in judge/summary.json), current version and a changelog row.
- [x] 3.2 `make verify`.
  - Run: `make verify`
  - Pass: no FAIL; SKIPPED targets named
  - Result: make verify exits 0: ruff clean, Go build and tests ok, rag 109 passed, experiments 1894 passed; no FAIL, nothing SKIPPED (ruff found via ~/Library/Python/3.13/bin).
- [x] 3.3 **STOP.** The executor reports. The author commits Phases 1–3. The task then pauses: item 7.0 runs before
  any cell, so every run of Phases 6 and 7 uses one gateway and one RAG service, and the supervisor's answer on the
  dataset and the metrics is awaited. `STAGE` stays `build`. `.claude/state/active-task` is emptied so 7.0 can open,
  and set back to this task after 7.0's `/done`.
  - Pass: `git status --short experiments/ Makefile docs/contracts/` prints nothing
  - Result: 2026-11-29, committed by Claude at the author's request as `c233751` (with Phase 10); the status prints nothing; `active-task` emptied, 6.2 paused.

## Phase 3b — Before the first cell (the executor, continued)

Paused again 2026-12-03 for item 7.0a (the author), before any cell. `STAGE` stays `build`; `.claude/state/active-task`
is set back to this task after 7.0a's `/done`, or when 7.0a moves to Future work.
Resumed 2026-12-04: 7.0a is done (ADR-040), and this is the active task again. Step 3.4 is next.

- [ ] 3.4 **STOP** until the author writes here that the supervisor's answer leaves the dataset, the metrics and the
  judge as §2 names them. If it changes one of them, the design changes first.
  - Pass: the author's line, dated
  - Result:
- [ ] 3.5 The pinned files still match their latest pins.
  - Run: `shasum -a 256` over every file Entry 20 lists, and `experiments/scripts/point_metrics.py`
  - Pass: each equals its pin in Entry 20 (`select_point.py` `9d0b6dcd…`, `point_metrics.py` `dc63268f…`, and the
    rest), or in a later entry that re-pins it and says why (item 7.0 may re-pin `retrieve.py`)
  - Result:
- [ ] 3.6 The green-rule entry: the next entry in `docs/preregistration.md`, dated, before any cell: the green rule (the
  gateway's run must be green and covered; the judge's readings recorded, stop at 4, D1, with its reason in counts);
  the sha256 of `cells-v2-validation.json`, `sweep.py` and `run_manifest.py`; the cost estimate of §2 (not frozen); the
  `select-point` workload fix; that a run enters the selection or Headline B only through `make sweep-status`; the
  MIXED description of §3 D2 (its data, the three things printed at each τ, on minus off in points, validation only,
  decides nothing), with the sha256 of `headline_b.py`, which prints it; ADR-039's two parts as §3 D3 builds them (Part
  A's frame, 150 = 5 × 30, the unconditional rule and its stop; Part B's two points, 300 a point, the two passes, the
  blind shuffle, the two words; seed 39), with the sha256 of `label_ablation.py`; that the served prompt is ADR-038's
  (`dd51a127…`); and that every cell runs on Ollama 0.40.19 (ADR-041). It cites Entries 5, 10, 11 and 20, ADR-016, ADR-038 and ADR-039, and edits none. Counts and hashes only.
  Runs after Phase 11.
  - Files: `docs/preregistration.md`
  - Run: `shasum -a 256 experiments/sweep/cells-v2-validation.json experiments/scripts/sweep.py experiments/scripts/run_manifest.py experiments/scripts/headline_b.py experiments/scripts/label_ablation.py`
  - Pass: the five hashes appear in that entry exactly
  - Result:
- [ ] 3.7 `make verify`.
  - Run: `make verify`
  - Pass: no FAIL; SKIPPED targets named
  - Result:
- [ ] 3.8 **STOP.** The author commits the green-rule entry, so it has a commit time before the first cell.
  - Pass: `git log -1 --format=%cI -S <cell file sha256> -- docs/preregistration.md` prints a time
  - Result:

## Phase 4 — The pilot (main session or author)

- [ ] 4.1 Before the first cell: `make redis-check`, `make corpus-index-check`, `make env-check` (loads both models,
  pressure first).
  - Run: those three, in order
  - Pass: each exits 0; pressure level written here
  - citable: no
  - Result:
- [ ] 4.2 The first cell, alone.
  - Run: `make sweep LIMIT=1`
  - Pass: exits 0; `make sweep-status` shows the first cell done and green
  - citable: yes
  - Result:
- [ ] 4.3 If 4.2 stopped on "not green" twice: **STOP** for the author (U1). Otherwise tick with "green at first try"
  or "green at second".
  - Result:

## Phase 5 — The validation sweep (main session or author)

- [ ] 5.1 The other 51 cells. Resume with the same command after any stop that the §3 table allows to resume.
  - Run: `make sweep`
  - Pass: exits 0 with no cell left
  - citable: yes
  - Result:
- [ ] 5.2 The status.
  - Run: `make sweep-status > docs/work/2026-11-18-config-sweep/evidence/sweep-status.txt`
  - Pass: exits 0; 52 done rows
  - Result:

## Phase 6 — The choice, fixed before test

- [ ] 6.1 The selection. Runs after Phase 12.
  - Run: `F=docs/work/2026-11-18-config-sweep/evidence/floor-v2.json; O=docs/work/2026-11-18-config-sweep/evidence/select-point.txt; shasum -a 256 $F > $O && make -s select-point FLOOR=$F RUNS="$(make -s sweep-status IDS=1)" >> $O`
  - Pass: exits 0; the first line is `floor-v2.json`'s sha256; the file has the H1 verdict, both rows, and no `refused:` line
  - citable: no (validation)
  - Result:
- [ ] 6.2 The test plan.
  - Run: `make test-plan`
  - Pass: `experiments/sweep/cells-v2-test.json` exists; its cells are the `test point`s of 6.1's file plus 1 and 2
  - Result:
- [ ] 6.3 The test-plan entry: the next entry in `docs/preregistration.md`, dated: the H1 verdict, the test cells (configuration, arm, τ,
  `validation_run_id`, roles), the names `3 above 4` and `3 holds δ where 4 cannot` read as nulls, and the sha256 of
  `cells-v2-test.json` and `headline_b.py`. Counts and hashes only.
  - Files: `docs/preregistration.md`
  - Run: `shasum -a 256 experiments/sweep/cells-v2-test.json experiments/scripts/headline_b.py`
  - Pass: both hashes appear in that entry exactly
  - Result:
- [ ] 6.4 **STOP.** The author commits the test-plan entry and `cells-v2-test.json`.
  - Result:
- [ ] 6.5 The guard now lets test through.
  - Run: `make sweep SPLIT=test DRY=1`
  - Pass: prints the test cells with `CACHE_CAPACITY=344`; exits 0
  - Result:

## Phase 7 — The test runs (main session or author)

- [ ] 7.1 Each test cell, once.
  - Run: `make sweep SPLIT=test`
  - Pass: exits 0 with no cell left
  - citable: yes
  - Result:
- [ ] 7.2 The status.
  - Run: `make sweep-status SPLIT=test > docs/work/2026-11-18-config-sweep/evidence/sweep-status-test.txt`
  - Pass: exits 0
  - Result:

## Phase 8 — Headline B

- [ ] 8.1 The reading. Runs after Phase 13.
  - Run: `F=docs/work/2026-11-18-config-sweep/evidence/floor-v2.json; O=docs/work/2026-11-18-config-sweep/evidence/headline-b.txt; shasum -a 256 $F > $O && make -s headline-b FLOOR=$F >> $O`
  - Pass: exits 0; the first line is `floor-v2.json`'s sha256; the file has every configuration, both readings at δ 0.05 and at 0.035, and the slices
  - citable: yes (test)
  - Result:

## Phase 9 — Done conditions

- [ ] 9.1 Condition 1.
  - Run: `make verify`
  - Pass: no FAIL; SKIPPED targets named; `git diff --stat` shows no edit to a test that existed before the task
  - Result:
- [ ] 9.2 Condition 2.
  - Run: `DATASET_VERSION=v1 pytest experiments/tests/test_sweep.py -v` and `make sweep DRY=1`
  - Pass: all pass; 52 cells printed
  - Result:
- [ ] 9.3 Condition 3.
  - Run: `DATASET_VERSION=v1 pytest experiments/tests/test_sweep_cells.py -v`
  - Pass: all pass
  - Result:
- [ ] 9.4 Condition 4.
  - Run: `DATASET_VERSION=v1 pytest experiments/tests/test_run_manifest_pressure.py -v`; each done run has
    `pressure.jsonl` and a version-2 manifest with `pressure.green: true`; the green-rule entry's commit time against the first
    cell's first `ts`
  - Pass: all pass; every run; the commit is earlier
  - Result:
- [ ] 9.5 Condition 5.
  - Run: `make sweep-status`
  - Pass: exits 0
  - Result:
- [ ] 9.6 Condition 6.
  - Run: `grep -c . docs/work/2026-11-18-config-sweep/evidence/select-point.txt` and read its head
  - Pass: the file exists, with the H1 verdict and the two rows
  - Result:
- [ ] 9.7 Condition 7.
  - Run: `git log -1 --format=%cI -S <cells-v2-test.json sha256> -- docs/preregistration.md`; the first `ts` of every
    test run; `DATASET_VERSION=v1 pytest experiments/tests/test_sweep.py -k guard -v`
  - Pass: every test run starts after the commit; the guard tests pass
  - Result:
- [ ] 9.8 Condition 8.
  - Run: `make sweep-status SPLIT=test`
  - Pass: exits 0
  - Result:
- [ ] 9.9 Condition 9.
  - Run: `grep -c '^refused:' docs/work/2026-11-18-config-sweep/evidence/select-point.txt`;
    `DATASET_VERSION=v1 pytest experiments/tests/test_headline_b.py -k refuse -v`
  - Pass: `0`; the tests pass; 8.1 ran without a refusal
  - Result:
- [ ] 9.10 Condition 10.
  - Run: `make headline-b` and `DATASET_VERSION=v1 pytest experiments/tests/test_headline_b.py experiments/tests/test_headline_b_mixed.py -v`
  - Pass: exits 0 and equals `evidence/headline-b.txt` after its first line, which ends with the MIXED description; all pass
  - Result:
- [ ] 9.11 Condition 11.
  - Run: `DATASET_VERSION=v1 pytest experiments/tests/test_label_floor_v2.py -v`; `shasum -a 256` of `evidence/floor-v2.json`
    against the first line of `select-point.txt` and `headline-b.txt`; its `written_at` against the last validation
    run's end and `select-point.txt`'s time
  - Pass: all pass; both lines equal; written after the sweep and before the selection
  - Result:
- [ ] 9.12 Condition 12.
  - Run: `DATASET_VERSION=v1 pytest experiments/tests/test_label_audit.py -v`; read `evidence/hand-audit.txt`; its two
    lock times against `headline-b.txt`'s time
  - Pass: all pass; both points with `n`, `k′`, hand a′, interval and word; both locks earlier
  - Result:

## Phase 10 — The MIXED description (added at build, 2026-11-29; runs before 3.3's commit)

- [x] 10.1 `headline_b.describe_mixed(points, raws) -> list[str]`, as §3 D2: pair (4, gate on, MIXED off) and (4, gate
  on, MIXED on) by `cache.tau_run`; at each τ, the run line, the gold MIXED slice line, and the requests whose
  `query_lane` is MIXED counted by gold slice (through `point_metrics.slice_members`); on minus off in points for the
  hit rate and a′ of the run and of the slice; "missing" for a τ with one arm, and no difference there. `read` prints it
  last, under "MIXED, described (validation, decides nothing)", and every line it printed before stays as it was. It
  copies no rule from `select_point` or `point_metrics`.
  - Files: `experiments/scripts/headline_b.py`
  - Run: `python3 experiments/scripts/headline_b.py --help`
  - Pass: lists `plan` and `read`
  - Result: headline_b.py: describe_mixed(points, raws, workload) (a third argument, the validation queries, which slice_members needs), mixed_points pairs by tau, and read prints it last under the heading; --help lists plan and read; the 42 old tests still pass.
- [x] 10.2 `test_headline_b_mixed.py`, on hand-made point and record dicts: the arms are paired by τ, and shuffled
  input gives the same pairs; a τ with one arm prints "missing" and no difference; on minus off in points for the run
  and the slice; the MIXED-lane counts by gold slice; the heading says validation and decides nothing.
  - Files: `experiments/tests/test_headline_b_mixed.py`
  - Run: `DATASET_VERSION=v1 pytest experiments/tests/test_headline_b_mixed.py experiments/tests/test_headline_b.py -q`
  - Pass: all pass; `test_headline_b.py` is not edited (its 42 tests pass as written at 2.4)
  - Result: added experiments/tests/test_headline_b_mixed.py; with test_headline_b.py 53 pass; test_headline_b.py unedited (its 42 pass as written).
- [x] 10.3 Everything together.
  - Run: `make lint && make test`
  - Pass: no FAIL; SKIPPED targets named
  - Result: make lint && make test exit 0: no FAIL, nothing SKIPPED; experiments 1905 passed (1894 + 11 new); ruff via ~/Library/Python/3.13/bin.

## Phase 11 — ADR-039's code (added at build, 2026-11-30; runs before 3.6, so its hash enters the entry)

- [x] 11.1 Part A in `label_ablation.py`, as §3 D3: `floor-draw` (the 52 runs of `sweep-status IDS=1`, one row per
  verdict key, 30 a family by `random.Random(39)` over sorted keys, refusal below 30, `identical` on a second draw),
  `floor-sheet`, `floor-lock`, `floor-refsheet` (the existing sheet, lock and refsheet code, items in key order) and
  `floor-score` (`evidence/floor-v2.json`: `hits`, `correction`, `v1_check`, `by_family`; counts and hashes only).
  Existing subcommands unchanged.
  - Files: `experiments/scripts/label_ablation.py`
  - Run: `python3 experiments/scripts/label_ablation.py --help`
  - Pass: lists the five new subcommands and the old ones
  - Result: added floor-draw, floor-sheet, floor-lock, floor-refsheet, floor-score to label_ablation.py (shared helpers `_lock_marks`, `_items_for`, `_write_numbered_sheet`; `write_sheet`/`write_refsheet` got a defaulted `title`); `--help` lists them and the old six. Choices: frame = TIER1/TIER2 hits with a product_id (as point_metrics' hits), one row per key over all runs (first run in sorted order gives the family); floor-lock only locks, floor-refsheet writes the second sheet (`make floor-v2-lock` runs both); floor-score writes the file, then stops (exit 1) if the correction is refused or consistent is false; dataset v2 paths via `--dataset`.
- [x] 11.2 Part B in `label_ablation.py`: `audit-draw` (two test runs, 300 a run or all, one shuffle by seed 39),
  `audit-sheet`, `audit-lock`, `audit-sheet2` (each `incorrect` item's entry MISS through `entry_miss_request_id`),
  `audit-lock2`, `audit-score` (`evidence/hand-audit.json` and `.txt`: `n`, `k′`, hand a′, Wilson 95 %, `holds`,
  `certified`, lock times).
  - Files: `experiments/scripts/label_ablation.py`
  - Run: `python3 experiments/scripts/label_ablation.py --help`
  - Pass: lists the six new subcommands
  - Result: added audit-draw, audit-sheet, audit-lock, audit-sheet2, audit-lock2, audit-score; `--help` lists them. Choices: n = hits marked correct or incorrect (unsure left out and counted); k' needs the MISS marked `correct` (unsure/incorrect not counted, both reported); one pass-2 item per distinct entry MISS; audit-lock2 also writes `lock2.json` (lock time and sha) so an empty pass 2 still has one; `holds` by integer test k*20 <= n.
- [x] 11.3 Makefile: the eleven targets of §3 D3, writing sheets under the trail's `evidence/private/` (gitignored); and
  `FLOOR=` passed as `--floor` by `point-metrics`, `select-point` and `headline-b` (unset: the scripts' default, as
  today).
  - Files: `Makefile`
  - Run: `make help | grep -E 'floor-v2|audit-'` and `make -n select-point FLOOR=x RUNS=y`
  - Pass: eleven targets; the dry run shows `--floor x`
  - Result: added floor-v2-draw|sheet|lock|refsheet|score and audit-draw|sheet|lock|sheet2|lock2|score; `FLOOR=` passes `--floor` in point-metrics, select-point and headline-b (unset: unchanged, dry runs checked); `make help` regex widened to `[a-z0-9-]+` so names with a digit show; `evidence/private/` is gitignored (checked).
- [x] 11.4 Tests on hand-made runs: `test_label_floor_v2.py` (the draw: 30 a family, the refusal, re-draw identical;
  every sheet line from the allowed fields; the score against counts worked by hand; `v1_check`) and
  `test_label_audit.py` (300 or all; the shuffle hides the run; pass 2 with a rewritten `entry_id`; Wilson against
  3/300 and 12/300 from ADR-039; `holds` and `certified`). No existing test is edited.
  - Files: `experiments/tests/test_label_floor_v2.py`, `experiments/tests/test_label_audit.py`
  - Run: `DATASET_VERSION=v1 pytest experiments/tests/test_label_floor_v2.py experiments/tests/test_label_audit.py experiments/tests/test_label_ablation.py -q`
  - Pass: all pass; `test_label_ablation.py` unedited
  - Result: added test_label_floor_v2.py (16) and test_label_audit.py (15), plus helper adr39_world.py (hand-made runs, no real data); 134 pass with test_label_ablation.py (103, unedited).
- [x] 11.5 Everything together.
  - Run: `make lint && make test`
  - Pass: no FAIL; SKIPPED targets named
  - Result: `make lint` clean; `make test`: 143 + 1936 passed, no SKIPPED, no FAIL.

## Phase 12 — Part A, the `v2` floor (the author labels; runs after 5.2, before 6.1)

- [ ] 12.1 The draw, twice.
  - Run: `make floor-v2-draw RUNS="$(make -s sweep-status IDS=1)"` twice
  - Pass: 150 items, 30 a family; the second prints `identical`
  - Result:
- [ ] 12.2 The blind sheet. **STOP** while the author labels it.
  - Run: `make floor-v2-sheet`
  - Pass: the sheet exists under `evidence/private/floor-v2/`
  - Result:
- [ ] 12.3 Lock, then the reference sheet. **STOP** while the author marks it.
  - Run: `make floor-v2-lock`
  - Pass: labels locked; the second sheet exists
  - Result:
- [ ] 12.4 The score.
  - Run: `make floor-v2-score`
  - Pass: `evidence/floor-v2.json` exists; the correction is not refused and `consistent` (otherwise **STOP** for the
    author, ADR-039); its numbers written here, `citable: yes`
  - Result:

## Phase 13 — Part B, the hand audit (the author labels; runs after 7.2, before 8.1)

- [ ] 13.1 The draw, from the test runs of configuration 4's chosen point and configuration 3's.
  - Run: `make audit-draw RUNS="<test run of 4> <test run of 3>"`, the ids read from `cells-v2-test.json`'s roles
  - Pass: 600 items or every hit, shuffled; nobody has opened either run's point file
  - Result:
- [ ] 13.2 Pass 1. **STOP** while the author labels it.
  - Run: `make audit-sheet`
  - Pass: the sheet exists
  - Result:
- [ ] 13.3 Lock pass 1, then pass 2. **STOP** while the author labels it.
  - Run: `make audit-lock && make audit-sheet2`
  - Pass: pass 1 locked; the second sheet lists each `incorrect` item's entry MISS
  - Result:
- [ ] 13.4 Lock pass 2, and score.
  - Run: `make audit-lock2 && make audit-score`
  - Pass: `evidence/hand-audit.txt` has both points with `n`, `k′`, hand a′, interval and word; `citable: yes`
  - Result:

## Phase 14 — Ollama 0.40.19 (the author, 2026-12-04, ADR-041; the main session; runs before 3.4)

- [x] 14.1 What the version changes, on isolated copies of both versions (port 11435; the installed app is not touched):
  400 question vectors, the 997 chunk vectors, and 200 stored verdicts judged again. The stop rule was written before
  the 0.40.19 verdicts were read: more than 10 of 200 flips, or any `UNPARSED`, is a **STOP** for the author.
  - Pass: the numbers are in §3 D4
  - citable: no
  - Result: 0 of 200 verdicts flipped on both versions and none was `UNPARSED`; 997/997 chunk vectors identical; 381/400 question vectors identical (smallest cosine 0.99999931). Pressure 1–2.
- [x] 14.2 Install the official release over the installed app: `Ollama-darwin.zip` v0.40.19, its sha256 equal to ADR-041's.
  The old app and the app's settings file are kept until 14.4 passes.
  - Pass: `/api/version` says 0.40.19; `auto_update_enabled` is 0
  - Result: 2026-12-04: sha256 equal, signature valid, `/api/version` 0.40.19, `auto_update_enabled` 0, all 11 models listed. The app it replaced was 0.35.1, not 0.33.2.
- [x] 14.3 The pin and the records: `OLLAMA_VERSION`; `make ollama-env` also sets `OLLAMA_NUM_PARALLEL` from the same
  Makefile value the gateway reads; the live documents that name the version; ADR-041.
  - Files: `Makefile`, `gateway/cmd/gateway/main.go` (a comment), `docs/decisions.md`, `docs/contracts/interfaces.md`,
    `docs/super-plan.md`, `CLAUDE.md`, `docs/1-System Docs/`
  - Result: done; `interfaces.md` is v0.44.
- [x] 14.4 The live checks, pressure read first.
  - Run: `make ollama-env`, `make env-check`, `make corpus-index-check`, `make corpus-verify`
  - Pass: each exits 0 (`corpus-verify` may warn that the freeze was taken on 0.33.2); the runner's log says the prompt
    cache and the context checkpoints are disabled
  - citable: no
  - Result: all four exit 0 (pressure 1 before, 2 after the models loaded); `corpus-verify` warned about the version, as expected; the log says both are disabled; a repeated prompt got no free prefill.
- [x] 14.5 `make verify`.
  - Pass: no FAIL; SKIPPED targets named
  - Result: exit 0, 143 and 1,948 tests passed, nothing SKIPPED. The first run failed 2 tests in `test_env_check_runner_cache.py`; the author approved changing one line (design §4).
