# The configuration sweep

Status: opened 2026-11-18 · spec approved 2026-11-18 · design approved 2026-11-18 · plan approved 2026-11-29
Changed at design (2026-11-18): §3 D1 limits the green rule to the gateway's run (conditions 2 and 4); conditions 5, 7, 9
and 10 are sharper; §2 gains the Makefile, contract and entry lines and a wider cost range. At approval: condition 2
gains the port check (failure mode 11), and U3 is settled.
Changed at build (2026-11-29, found by the executor; no done condition changes): the refusal without samples sits behind
`write --require-pressure`, which `make run-manifest` always passes; configuration 1 matches its cell with `cache_writes`
off; `check_test_run` dates a test run from `pressure.first_at`; cell ids are `<config>-<gate>-<mixed>-<τ>`, and `1`, `2`.
At the author's request (2026-11-29): §3 D2, a descriptive reading of MIXED that decides nothing; condition 10 gains it.
At the author's decision (2026-11-30, ADR-039): §3 D3, a `v2` floor and a hand audit of the two headline points;
conditions 6 and 10 read the `v2` floor; new conditions 11 and 12; §2 names the floor and the prompt of ADR-038.
At the author's decision (2026-12-04, ADR-041): §3 D4, Ollama 0.40.19 for Phases 6 and 7, before any cell; §2 names it.
Super-plan item: 6.2 — Five configurations at `mutation: off`, configuration 4 as three arms

## 1. Spec

**The change.** Run Entry 10's 52 cells on `v2` validation, choose each configuration's point by Entry 11's objective,
run each chosen point once on `v2` test, and read Headline B on test by Entry 11's rules, every rate with its Wilson
interval.

Three pieces of code are needed first, because 52 runs of about 70 minutes each cannot be run by hand:

- **A sweep driver** (`make sweep`) that runs one cell end to end: `cache-reset`, the gateway with the cell's settings,
  `replay`, a clean stop, `run-manifest`, the generator unloaded, `judge`, `point-metrics`. It can stop and resume.
- **Green pressure as a rule of the run.** Today pressure is printed and not kept. A run made in yellow or red is not
  valid (`CLAUDE.md`), so the driver samples it during the run and the manifest records it.
- **A test-split reader** (`make headline-b`) that applies Entry 11's reading of Headline B and of 3′ by slice to the
  test runs. No code does this today: `select_point.py` reads validation only.

**Done conditions.**

1. `make verify`: no FAIL; any SKIPPED target listed by name. Every test that exists today passes unedited.
2. **The driver** has tests against fakes: a cell runs its steps in order; it does not start until pressure is 1, nor
   while :8080 or :50051 is in use; a sample of 2 or 4 while the gateway runs, or a gap in the samples, marks the run not green; a not-green run is
   repeated once under a new `RUN_ID`, and a second in a row stops the sweep; any other failure stops it; a resumed sweep
   skips a cell that has a done run and judges a run that waits for its judge; it removes every gateway variable it
   does not set; it never deletes or edits a run. A dry run (`make sweep DRY=1`) prints the 52 cells and their
   environments and exits.
3. **The cell list is Entry 10's.** A test reads the driver's cell file and checks it against Entry 10: configurations
   1 and 2 once; 3, 3′ and 4's three arms at each of the ten τ values 0.80 to 0.98; `mutation: off`; capacity 346; no
   other cell.
4. **Pressure in the record.** Every sweep run has its samples in `results/<RUN_ID>/pressure.jsonl`, and its manifest
   (version 2) says whether they cover the run and whether every one was 1. A run that is not green is not admissible.
   `make run-manifest` refuses a run not named `-explore` that has no samples. The judge's own readings stay in
   `judge/summary.json`, recorded, stopping at 4 (§3 D1). The rule and the cell file's sha256 are in a dated
   `preregistration.md` entry written before the first cell runs.
5. **The 52 validation cells exist.** For each cell there is exactly one run that is admissible, green, judged with 0
   `UNPARSED` and `rates_reportable` true. `make sweep-status` prints the table and exits 0 only then. Every one of those
   manifests has `gateway.dirty` false, `cache.capacity` 346, and τ and arms equal to its cell's, and `gateway/` and
   `rag/src/` are the same at every `gateway.git_sha` they name.
6. **The choice.** `make select-point` over the 52 runs is saved in `evidence/`: the H1 verdict, each configuration's
   chosen point and frontier, at δ 0.05 and the 3.5 % row, every point with its hit-rate and a′ intervals.
7. **The choice is fixed before test.** `make test-plan` writes the test runs to `experiments/sweep/cells-v2-test.json`
   from the selection (the chosen point of 3, 3′ and 4 at δ, any other point the 3.5 % row chooses, and configurations
   1 and 2). A dated `preregistration.md` entry names the H1 verdict and these runs, with the sha256 of that file and of
   `headline_b.py`, and the author commits it. `make sweep SPLIT=test` refuses until the file is committed and its
   sha256 is in `preregistration.md`. Every test run's first record is later than that commit.
8. **The test runs.** Each named point runs once on test (capacity 344), green, admissible, judged, with 0 `UNPARSED`.
   Its `REUSE_TAU` and arms equal the validation point's.
9. **No threshold was chosen on test.** The saved `select-point` output has no `refused:` line, so every run it read is
   validation. `make headline-b` recomputes the selection from the 52 validation runs with `select_point.py` and refuses
   when a test run's τ or arms differ from it.
10. **Headline B on test.** `make headline-b` prints, for each configuration, the hit rate and a′ with Wilson intervals,
    and the readings of Entry 11: 4 against 3, and 4 against 3′ on the gold POLICY slice, with the B-within policy slice
    and the 3.5 % row beside. `headline_b.py` has a pytest for each reading (beats, coincident, holds where the other
    cannot, null, and the two cases Entry 11 does not name, §3), and its output is saved in `evidence/`. The output
    ends with the MIXED description (§3 D2), and a pytest shows the arms paired by τ.
11. **The `v2` floor (ADR-039 Part A).** `evidence/floor-v2.json` holds 150 locked labels' counts, 30 a family, in
    `floor.json`'s shape, with the `v1` floor's check and each family's rates. It was written after condition 5 and
    before condition 6: `select-point.txt` and `headline-b.txt` each begin with the sha256 of the floor they read, and
    it equals `floor-v2.json`'s. Tests show the stratified draw, the blind sheet and the score.
12. **The hand audit (ADR-039 Part B).** `evidence/hand-audit.txt` gives, for configuration 4's chosen point and
    configuration 3's, `n` (300 or every hit), `k′`, hand a′ with its Wilson interval, and "holds" or "certified". Both
    passes were locked before `headline-b.txt` was written (lock time against file time). Tests show the draw, the
    shuffle that hides the point, pass 2 found through `entry_miss_request_id`, and the score.

**Out of scope.**

- The static-cache arm and the B-within against B-cross split (6.3), RQ2a (6.4), `mutation: on` and the TTL curve
  (6.5), latency and load (Phase 7), and figures for the report.
- Any change to the τ grid, the cells, the objective, the H1 rule, δ, the judge, the references or a configuration's
  path. A finding that seems to need one stops the task and goes to the author. (ADR-039 is the author's answer to
  one: it changes the floor, not the judge.)

## 2. Impact

**Files and packages.**

- New: `experiments/scripts/sweep.py`, `experiments/scripts/headline_b.py`, `experiments/sweep/cells-v2-validation.json`
  and, at condition 7, `experiments/sweep/cells-v2-test.json`; their tests in `experiments/tests/`. `Makefile`: `sweep`,
  `sweep-status`, `test-plan`, `headline-b`.
- Changed: `experiments/scripts/run_manifest.py` (the pressure record and the green rule). `Makefile`: `run-manifest`
  takes `PRESSURE=`, and `select-point` passes the dataset's validation workload (the script's default is `v1`'s, and
  its slice join stops on `v2` records).
- Records: `interfaces.md` §I to v0.40; two `preregistration.md` entries (conditions 4 and 7).
- No gateway, RAG service or contract code changes. The driver calls the Makefile targets; it does not call the
  gateway's internals. All of it sits in `experiments/`, as `architecture.md` places evaluation code.

**Frozen values touched.**

- **One changed, before any cell: the Ollama version, 0.33.2 → 0.40.19** (ADR-041, §3 D4). The slot count stays 1,
  `num_ctx` 8192, the weights blob, the prompt cache and the checkpoints off.
- **Every other value is unchanged.** The sweep uses, as frozen: the τ grid and the 52 cells (Entry 10), the objective, H1 and the slice
  rule (Entry 11, `select_point.py` `9d0b6dcd…`), a′ (Entry 9) and `point_metrics.py` (Entry 20, `dc63268f…`), δ 0.05,
  `τ_s` 0.6, the MIXED band, the judge `judge-v1`, the `v2` references, the capacities 346 and 344, and the generator.
- **What "admissible" means grows by one rule (green pressure).** `select_point.py` reads `admissible` and is not
  edited, so its eligibility tightens with no code change. This is recorded in a dated entry before the first cell
  (condition 4), because it changes which runs a pinned rule can see.
- **The noise floor (ADR-039).** Every `v2` point reads the `v2` floor of condition 11, not ADR-026's `v1` floor, which
  stays the floor of `v1` runs. `point_metrics.py`, `select_point.py` and `headline_b.py` take it through `--floor`
  and are not edited. The served prompt is ADR-038's (`dd51a127…`), changed before any cell.
- **Runs invalidated: none.** None of the seven earlier runs is a sweep point: six are on `v1`, and the `v2` one ends
  in `-explore`. Their manifests stay as written: a manifest without samples is version 1 and reads as it always did.
- **The cost estimate is not frozen and is out of date.** Entry 10 says about 35 minutes a run and 30 hours. That came
  from `v1` (606 queries). The `v2` end-to-end run took 37 minutes to replay and 33 to judge 1,385 queries, so about
  70 minutes a cell. A cell with fewer hits generates more answers (§3 U2): about 61 to 80 hours for the 52 cells and
  8 for the test runs.

**Contract change.** Yes, `interfaces.md` §I (the run manifest), to v0.40: version 2 adds a `pressure` block and
`admissibility.green`. Writer: `run_manifest.py`; readers: `run-manifest-check`, `judge.py`, `point_metrics.py` and
`select_point.py` (through `admissible` only), `sweep.py` and `headline_b.py`. The gateway, the gRPC seam and §H do
not change.

**Measurement change.** One. A run whose gateway ran in yellow or red is no longer admissible; until now this rule
lived only in `CLAUDE.md` and was checked by hand. The judge's pass is recorded, not ruled (§3 D1). No metric changes
what it counts.

**New dependency.** None. The driver is Python with the standard library and the existing scripts.

**Cut scope reinstated.** No.

## 3. Design

**The approach.** One Python driver, `sweep.py`, runs each cell as a fixed chain of the existing Makefile targets. It
keeps no state file. On every start it reads each cell's state from `experiments/results/`, and it matches a run to a
cell by what the run's manifest says, not by the run's name. The alternative it beat: a shell loop in the Makefile. A
loop cannot sample pressure beside the replay, cannot be tested against fakes, and needs a state file that can disagree
with the results folder.

### D1. Which pressure makes a run invalid

**The gateway's run must be green. The judge's pass is recorded and stops at red, as `judge.py` does today.** This is
narrower than the approved condition 2, which named the judge too.

The reason is a measurement. On the one `v2` run, 18 of the judge's 28 readings were 2 (yellow). The judge model
(`gemma3:4b`) is the largest model a run loads. A rule that voids a run for one yellow judge reading would void most
cells, and the repeat would likely fail again. The judge is not a run of the system: it scores saved answers at
temperature 0, with a fixed seed and 8 tokens. Pressure changes how long it takes, not what it says. On that same run,
mostly in yellow, its re-judge of 30 keys changed none.

The replay is different. It is the run that `CLAUDE.md`'s rule names, and its records carry the latencies. A reader of
a record cannot tell a request that waited on swap from a normal one. So the replay stays strict.

Other option: keep the judge strict, and run the whole sweep with every other app closed. If the author prefers it,
conditions 2 and 4 go back to the approved text and the driver samples the judge too. Nothing else here changes.

### One cell

```mermaid
sequenceDiagram
  participant D as sweep.py
  participant M as make targets
  participant G as gateway (make dev)
  participant S as sampler thread
  D->>D: wait for pressure 1 (at most 30 min), check ports 8080 and 50051 are free
  D->>M: make cache-reset
  D->>G: start with the cell's environment, own process group, output to the private log
  D->>G: GET /stats until 200 (at most 180 s)
  D->>S: start: one level every 15 s into results/RUN_ID/pressure.jsonl
  D->>M: make replay SPLIT=…
  D->>G: one SIGINT to the group, wait at most 120 s for it to exit
  D->>S: stop
  D->>M: make run-manifest RUN_ID=… GATEWAY_LOG=… SPLIT=… PRESSURE=…
  alt not admissible
    D->>D: not green → a new RUN_ID, once in a row. Any other rule → stop
  end
  D->>M: ollama stop (the generator the manifest names)
  D->>M: make judge RUN_ID=…
  D->>M: make point-metrics RUN_ID=… WORKLOAD=… → evidence/points/RUN_ID.json
```

The sampler starts once `/stats` answers, so the gateway's `raw/` folder exists and the driver never makes a run's
folder itself. Gateway and child output go to `evidence/private/logs/<RUN_ID>.log` (gitignored: they may hold question
text). The driver's own lines, which hold counts only, go to `evidence/sweep.log`.

`RUN_ID` is `<UTC %Y-%m-%dT%H-%M-%S>_cfg<config>_sweep-<cell>`, or `_test-<cell>` on test. It never ends in `-explore`.

**The environment of a cell** (`env_for`). The driver starts from its own environment, removes every variable the
gateway reads (`CONFIG_ID`, `RUN_ID`, `REUSE_TAU`, `REUSE_TAU_HIGH`, `REUSE_TAU_P`, `REUSE_THETA`, `CACHE_CAPACITY`,
`CACHE_WRITES`, `SUPPORT_GATE`, `LANE_SIGMA`, `LANE_SIGMA_HI`, `SCOPE_ARM`, `MUTATION`, `DATASET_EPOCH_FILE`,
`RESULTS_DIR`), then sets:

| Variable | Value |
| :--- | :--- |
| `RUN_ID`, `DATASET_VERSION` | the run's; `v2` |
| `CONFIG_ID` | `1`, `2`, `3`, `3p` or `4` |
| `CACHE_CAPACITY` | `run_files.<split>.cache_capacity` of `data/v2-freeze.json`: 346 or 344 |
| `REUSE_TAU` | the cell's τ; not set for 1 and 2 |
| `SUPPORT_GATE`, `LANE_SIGMA_HI` | the cell's arm: gate `on`/`off`; `0.20` (MIXED off) or `0.60` (on) |
| `MUTATION`, `SCOPE_ARM` | `off`, `off` |

**The cell file.** `experiments/sweep/cells-v2-validation.json`, a list of 52 objects in run order, for example
`{"cell": "4-on-off-0.86", "config": "4", "support_gate": "on", "mixed_lane": "off", "tau": 0.86}`. Configurations
1 and 2 have `tau: null`, gate off and MIXED off. `sweep.py write-cells --out` writes it once and refuses when the file
exists. The test of condition 3 does not call that function: it spells Entry 10 out itself.

### The state of a cell

A run belongs to a cell when its manifest has the split's workload file; `point_metrics.config_label(arms)` equal to the
cell's `config`; the cell's `support_gate` and `mixed_lane`; `scope_arm`, `mutation` off; `cache_writes` on (off for
configuration 1, which never writes); and
`cache.tau_run` equal to the cell's τ (any τ for 1 and 2). A run folder with no manifest belongs to the cell its
`RUN_ID` names, only so that the status can list it.

| State of a run | When | The driver |
| :--- | :--- | :--- |
| abandoned | no `manifest.yaml` | lists it; starts a new run |
| not green | `admissibility.green` false | starts a new run, once in a row |
| not admissible | another rule false | stops |
| to judge | admissible; no `judge/`, no `judge.partial/` | judges it |
| judge stopped | `judge.partial/` exists | stops; the author moves it aside by hand |
| not reportable | judged; `UNPARSED` above 0 or `rates_reportable` false | stops |
| done | judged; 0 `UNPARSED`; `rates_reportable`; `cache.capacity` equals `workload.frozen_cache_capacity` | skips the cell |

Only "not green" repeats by itself, because it is noise from the machine. Every other state is a fact the author
should see first. "Once in a row" counts within one call of the driver, so a resume after the author has lowered the
load tries again. A cell with two done runs stops the driver and fails the status: choosing one after both are judged
would be a choice made on numbers.

`sweep.py status` prints one row per cell (cell, `RUN_ID`, state, attempts, hits, minutes) and exits 0 only when every
cell has exactly one done run, every done run has `dirty` false, and `git diff --quiet <first sha> <sha> -- gateway
rag/src` holds for every other sha. That last check replaces "the same `git_sha`": the author may commit documents
during a sweep of several days, and that changes no code the runs used.

### The pressure record (`run_manifest.py`)

- `read_pressure(path) -> list[dict]`: one line per sample, `{"t": "<UTC ISO 8601>", "level": 1 | 2 | 4 | null}`.
- `pressure_block(samples, records) -> dict`: `file`, `samples`, `levels` (count of each, `null` as `unread`),
  `first_at`, `last_at`, `max_gap_s`, `covers_run`, `green`. **`covers_run`**: the first sample is at or before the first
  record's `ts`, the last is at or after the last record's `ts`, and no two samples are more than 60 s apart (four
  intervals). **`green`**: `covers_run`, and every level is 1. An unread level is not green.
- `admissibility(records, log, pressure=None) -> dict`: with no block, the dict of today. With one, it adds `green`, and
  `admissible` needs it too.
- `build_manifest(..., pressure_path=None)`: with a path, `manifest_version: 2` and a `pressure` block just before
  `admissibility`. Without one, version 1, exactly as today, so the existing tests stay unedited.
- `pressure_refusal(run_id, pressure_path) -> str | None`: `write --require-pressure` refuses a `RUN_ID` that does not
  end in `-explore` and has no `--pressure`. A citable run must carry its samples. `make run-manifest` always passes the
  flag; a direct `write` without it keeps today's behaviour, so the existing tests run unedited. Such a manifest is
  version 1, has no `admissibility.green`, and the driver reads it as not admissible, so it never becomes a done cell.
- `manifest_problems`: for version 2, `pressure.samples`, `pressure.covers_run`, `pressure.green` and
  `admissibility.green` are required too (a second tuple, `REQUIRED_V2`; `REQUIRED` is unchanged).

### The test reader (`headline_b.py`)

It imports `select_point` and `point_metrics` and copies no rule, so the reading on test is the pinned code's.

- `plan(validation_points) -> list[dict]`: the test cells. It runs `select_point.h1_verdict` and `select_point.select`
  at δ 0.05 and 0.035, takes each configuration's `test_point`, adds the runs of 1 and 2, and joins a point that two rows
  choose into one cell with two `roles`. Each cell carries its `validation_run_id`. `make test-plan` writes it to
  `cells-v2-test.json` and refuses when the file exists. No one types a τ by hand.
- `check_test_run(point, manifest, cell, entry_time) -> list[str]`: split test, capacity 344, τ and arms equal to the
  cell's, admissible, green, `rates_reportable`, 0 `UNPARSED`, first record later than `entry_time`. With no records at
  hand it reads the start as `pressure.first_at`, which comes before the first record, so the check is conservative.
- `read_b(p4, p3, delta) -> str`, on the hit-rate Wilson interval and `select_point.holds`:

| Both hold δ? | Hit-rate intervals | Reading |
| :--- | :--- | :--- |
| both | 4's wholly above 3's | `beats` |
| both | overlap | `coincident` (a pre-registered null) |
| both | 3's wholly above 4's | `3 above 4` (a null; Entry 11 does not name it) |
| only 4 | — | `4 holds δ where 3 cannot` |
| only 3 | — | `3 holds δ where 4 cannot` (a null; Entry 11 does not name it) |
| neither | — | `neither holds δ` (a null, printed with both validation frontiers) |

  The two names Entry 11 does not give go into the condition-7 entry, before any test run.
- `read_partition(p4, p3p, delta) -> str`: `select_point.vs_3prime` on the gold POLICY slice.
- `main`: `plan` or `read`. `read` recomputes `plan` from the validation runs and refuses when it differs from
  `cells-v2-test.json` (condition 9). Then it prints every configuration (requests, hits, hit rate and its interval,
  judged and corrected a′ with the interval, holds at 0.05 and at 0.035), the readings at δ 0.05 and at the 3.5 % row,
  the slice reading, and the B-within policy, SPEC and MIXED slices beside it, "printed, not read".

`make sweep SPLIT=test` refuses unless `cells-v2-test.json` is tracked and unchanged from `HEAD`, and its sha256 is in
`preregistration.md`. The entry's time is the commit that added that sha (`git log -S`).

### D2. The MIXED description (added 2026-11-29, the author)

ADR-016 runs MIXED as an arm, and Entry 11 chooses between arms, but no rule says how MIXED's effect is read. A rule
written after the numbers could choose its own way to show them. So a descriptive reading goes into the green-rule
entry, before any cell. **It decides nothing:** H1, the objective and the reading of Headline B are unchanged.

- **Data:** the validation runs of (4, gate on, MIXED off) and (4, gate on, MIXED on) at each of the ten τ. All 20 run
  whatever H1 later says.
- **Printed at each τ, the two arms side by side:**
  - the run: hits, hit rate with its Wilson interval, corrected a′ with its interval;
  - the gold MIXED slice: requests, hit rate with its interval, a′ (read as Entry 11 reads a slice);
  - the requests whose `query_lane` is MIXED, counted by gold slice (SPEC, POLICY, MIXED).
- **On minus off**, in points, for the hit rate and a′ of the run and of the slice. No interval of its own, no verdict.
- **Validation only.** On test only the chosen arm of 4 runs, so MIXED's effect is not measured there, and the
  description says so in its heading.
- **Code.** `headline_b.describe_mixed(points, raws, workload) -> list[str]`, printed by `read` after the readings, under
  "MIXED, described (validation, decides nothing)". Slices come from `point_metrics` and lanes from `raw/requests.jsonl`
  through `point_metrics.slice_members`; it copies no rule.
- **Its silent failure:** an arm at one τ paired with the other arm at another τ, which gives a plausible difference.
  The arms are paired by `cache.tau_run`; a τ with one arm missing prints "missing" and is not paired.

### D3. The `v2` floor and the hand audit (added 2026-11-30, ADR-039)

ADR-039 holds the rules; this section says how they are built. Both parts reuse `label_ablation.py`'s sheet format,
rubric, lock and reference check (Entry 5), so the labels mean what item 5.2's meant.

- **Part A, `floor-v2` subcommands of `label_ablation.py`.**
  - `floor-draw --runs <52 ids> --seed 39 -> sample.jsonl`: the frame is every judged hit of the runs, one row per
    verdict key; each row carries its family (`config_label` and arms); 30 a family by `random.Random(39).sample` over
    the family's keys sorted. Refuses unless the runs are exactly `sweep-status IDS=1`'s 52 and a family has ≥ 30 keys.
    A second draw prints `identical`.
  - `floor-sheet`, `floor-lock`, `floor-refsheet`: as `sheet`, `lock`, `write_refsheet`, under the trail's
    `evidence/private/floor-v2/`, with the items in key order (a family is not visible from the order).
  - `floor-score -> evidence/floor-v2.json`: `hits` (false alarm, miss, disagreement, as ADR-026), `correction`,
    `v1_check` (each `v2` rate, the `v1` interval, inside or not), `by_family`. Counts and hashes only, so it is tracked.
- **Part B, `audit` subcommands of `label_ablation.py`.**
  - `audit-draw --runs <test id of 4> <test id of 3> --seed 39`: 300 hit keys a run (all if fewer), then one shuffle
    of both lists together by the same seed. The point of each item is kept only in the locked sample file.
  - `audit-sheet`, `audit-lock` (pass 1); `audit-sheet2` for each item marked `incorrect`, its entry's MISS through the
    judge record's `entry_miss_request_id`, then `audit-lock2` (pass 2).
  - `audit-score -> evidence/hand-audit.json` and `.txt`: per point `n`, `k′`, hand a′, Wilson 95 %, `holds`,
    `certified`, and the lock times.
- **Makefile.** `floor-v2-draw|sheet|lock|refsheet|score` and `audit-draw|sheet|lock|sheet2|lock2|score`; `FLOOR=` passed
  as `--floor` by `point-metrics`, `select-point` and `headline-b`. Plan steps 6.1 and 8.1 write the floor's sha256 as
  the first line of their output file.
- **Order.** Code and tests before the green-rule entry, whose hashes include `label_ablation.py`. Part A between
  conditions 5 and 6. Part B after the test runs, before `make headline-b`; until both passes are locked, nobody
  reads a test run's point file.
- **Choices made while building (Phase 11, 2026-11-30).**
  - Floor frame: TIER1 and TIER2 hits with a `product_id`, as `point_metrics`' hits; configurations 1 and 2 add none.
    One row per verdict key over all 52 runs; the first run in sorted order gives the family. The 52 expected ids
    come from `sweep.done_ids` on the `v2` validation cells file.
  - `floor-lock` only locks; `floor-refsheet` writes the second sheet; `make floor-v2-lock` runs both.
    `floor-score` writes `floor-v2.json` first, then exits 1 ("STOP for the author") if the correction is refused or
    `consistent` is false. `v1_check` reads `point_metrics.DEFAULT_FLOOR` unless `--v1-floor` is given.
  - Audit: `n` = hits marked `correct` or `incorrect` (`unsure` left out and counted). `k′` = hits marked
    `incorrect` whose entry MISS is marked `correct`; a MISS marked `incorrect` or `unsure` is not counted, and both
    are reported. `holds` is the integer test `20·k′ ≤ n`; `certified` is Wilson upper ≤ 0.05.
  - Pass 2 has one item per distinct entry MISS, keeping the pass-1 numbers in `hit_items`. `audit-lock2` also
    writes `lock2.json`, so an empty pass 2 still has a lock time.
  - `make help`'s pattern now allows digits (`[a-z0-9-]+`), so `floor-v2-*` is listed.

Its silent failures (numbered after the list below):

12. **The selection reads the `v1` floor**, because `FLOOR=` was left out: a plausible, wrong choice. The sha line at
    the head of `select-point.txt` and `headline-b.txt` must equal `floor-v2.json`'s (condition 11).
13. **The sheet leaks the point or a verdict** (a field, or items grouped by run), and labels lean. A test reads every
    sheet line against the allowed fields, and the shuffle is tested.
14. **Pass 2 finds the wrong MISS** through `entry_id`, which a later MISS can rewrite. It uses
    `entry_miss_request_id`, as the judge does; a test has a rewritten `entry_id`.
15. **A family is thin** and the draw takes what is there: the floor then speaks for fewer configurations. The draw
    refuses below 30.

### D4. Ollama 0.40.19 (added 2026-12-04, ADR-041)

The author's decision: Phases 6 and 7 use one Ollama version, 0.40.19, because Phase 7 will probably test more than one
slot and 0.33.2 cannot serve Qwen 3.5 at more than one. Phase 6 stays at one slot. ADR-041 holds the rule; this section
holds what was checked. Everything here is `citable: no`.

| Checked | 0.33.2 | 0.40.19 |
| :--- | :--- | :--- |
| 997 stored chunk vectors, embedded again (green) | 997 identical | 997 identical; the freeze's vector digest reproduces |
| 400 stored question vectors, embedded again (yellow) | 400 identical | 381 identical; smallest cosine 0.99999931 |
| 200 stored verdicts, judged again | 0 flips | 0 flips |
| Runner memory, one slot | 3,030–3,070 MB at load (ADR-017) | 2,651 MB at load; 2,664 → 2,672 MB over 35 more prompts |

- The largest change in the similarity of two questions was 0.00053, and no pair crossed τ 0.80, 0.85, 0.90 or 0.95.
- The prompt cache and the checkpoints are off on the live runner: its log says so, and the same 698-token prompt sent
  twice took 1.30 s of prefill both times.
- **Nothing is made again:** not the corpus, the references, the judge or its labels. The `v2` floor (ADR-039) is
  measured on the new version anyway.
- **Not checked:** whether the generator's answers are as good as on 0.33.2. They are sampled, and every cell uses the
  new version, so the configurations stay comparable.
- **Silent failure:** the slot count set for Ollama and the gateway's permits differ. Both now come from one Makefile
  value, and `make env-check` reads the served count.

### Commands

`SPLIT` defaults to `validation`, and `CELLS` to `experiments/sweep/cells-v2-<split>.json`. Logs and point files go to
`SWEEP_EVIDENCE`, by default this trail's `evidence/`.

- `make sweep [SPLIT=] [CELLS=] [DRY=1] [LIMIT=n]`: `caffeinate -i` around `sweep.py run`. `LIMIT=n` runs at most n
  cells and stops; the pilot is `LIMIT=1`.
- `make sweep-status [SPLIT=] [CELLS=] [IDS=1]`: `sweep.py status`. With `IDS=1` it prints only the done `RUN_ID`s, one
  line, space-separated, for `make select-point RUNS=…`.
- `make test-plan`: `headline_b.py plan`, from the done validation runs to `cells-v2-test.json`.
- `make headline-b`: `headline_b.py read`, the validation and test runs found the same way.

The unit tests run under `make test`, which sets `DATASET_VERSION=v1`: no new test reads that variable or a real run.

### Failure modes, silent ones first

1. **A warm cache at the start** gives hits on another cell's entries: more hits, a plausible number. `cache-reset`
   runs before every cell, and I9 (in `admissible`) fails a hit whose entry no MISS of this run wrote.
2. **No capacity.** `CACHE_CAPACITY` unset means unbounded, and the run is still admissible, with too many hits. The
   driver sets it from the freeze file; "done", the status and `check_test_run` need it equal to the frozen value.
3. **A variable left in the shell** (`LANE_SIGMA`, `REUSE_THETA`, `CACHE_WRITES=off`, `RESULTS_DIR`) runs a cell with
   other settings under its name. `env_for` removes them (tested), and runs match cells by manifest values.
4. **The sampler stops or starts late**, and "every sample was 1" is true over part of the run. `covers_run`.
5. **The laptop sleeps** during a run. The samples have a gap, so it is not green. `make sweep` also runs the driver
   under `caffeinate -i`.
6. **The code changes mid-sweep**, and cells from two gateways are pooled. `dirty` and the tree check in the status.
7. **A test point that is not the selection's**, or a τ typed by hand. `plan` writes the file, and `read` recomputes it.
8. **Two done runs for one cell.** The driver stops and the status fails. Neither is chosen.
9. **A not-green run judged, then repeated**, so its numbers were seen first. It cannot happen: `make judge` refuses a
   run that is not admissible, and green is part of admissible.
10. **3 and 3′ pooled.** `config_label`'s `3p` (Entry 20), and the match on `search_scope` through it.
11. **A stale gateway or `rag.server`** on :8080 or :50051 answers the replay. The driver checks both ports first; its own
    gateway could not bind and would exit, which stops the driver.

Loud ones: the gateway does not answer in 180 s; `replay` exits non-zero; the judge refuses (generator loaded, red,
`judge.partial/`); `make dev` finds under 25 % of memory free.

### Edge cases

- Configurations 1 and 2: any τ matches. Configuration 1 has no hits, so it has no a′; its row prints hit rate 0 and M20.
- `sysctl` cannot be read: the level is `null`, which is not green.
- Ctrl-C to the driver mid-cell: it sends one SIGINT to the gateway's group and exits. The run is abandoned or not
  green, and a resume redoes the cell. A second SIGINT is never sent, because it loses records.
- Pressure is not 1 before a cell: the driver waits up to 30 minutes, then stops with exit 3.
- One run chosen by both the δ row and the 3.5 % row: one test run serves both.

### Unknowns

- **U1. Can a replay stay green here?** 6.0's smoke runs went yellow after the first, with the editor and agents open;
  the `v2` run kept no replay reading. Settled by a pilot: the first cell runs alone, and the rest start only when
  `make sweep-status` shows it green. If it fails twice, the sweep waits for the author (close other apps, or run from
  a terminal with the editor closed).
- **U2. Time.** 70 minutes is one run at τ 0.85 with 525 hits. The replay costs about 2.6 s per MISS, so a cell with
  few hits (configuration 1, high τ) replays in about 60 minutes. About 61 to 80 hours in all; the status's minutes
  column settles it.
- **U3. The clock of `ts`.** Settled at approval: `ts` is the request's start, UTC, RFC 3339 with nanoseconds
  (`httpapi/handler.go:319`). The sampler writes UTC too, and coverage compares the two as times, not as text.

### Verification

| Condition | Shown by |
| :--- | :--- |
| 1 | `make verify` |
| 2 | `test_sweep.py` with fake make, gateway, clock and pressure: the order of steps, the wait, a busy port, not green once and twice, a failure that stops, resume, the removed variables, a fake results tree hashed before and after; `make sweep DRY=1` |
| 3 | `test_sweep_cells.py`: the file against Entry 10, written out in the test |
| 4 | `test_run_manifest_pressure.py`: the block, coverage, a gap, an unread level, admissible needs green, version 1 unchanged, the refusal without samples; the entry holds the cell file's sha256 |
| 5 | `make sweep-status` exits 0; output in `evidence/sweep-status.txt` |
| 6 | `make select-point RUNS=…` → `evidence/select-point.txt` |
| 7 | the entry and its commit; `test_sweep.py`: test cells refused while the file is uncommitted or its sha is absent |
| 8 | `make sweep-status SPLIT=test CELLS=experiments/sweep/cells-v2-test.json` exits 0 |
| 9 | no `refused:` line in `evidence/select-point.txt`; `test_headline_b.py`: a plan with one τ changed is refused |
| 10 | `make headline-b` → `evidence/headline-b.txt`; `test_headline_b.py`: one case per row of the reading table, and the slice reading; `test_headline_b_mixed.py`: the D2 description, paired by τ |
| 11 | `test_label_floor_v2.py`: draw (30 a family, refusal below 30, identical on re-draw), sheet fields, score against hand counts; `evidence/floor-v2.json`; the sha lines of `select-point.txt` and `headline-b.txt` |
| 12 | `test_label_audit.py`: draw (300 or all), the shuffle, pass 2 through `entry_miss_request_id`, Wilson and the two words; `evidence/hand-audit.txt`; its lock times against `headline-b.txt`'s time |

## 4. Findings

- **An existing test changed, approved by the author (2026-12-04, in chat).** `test_env_check_runner_cache.py`, one line: the
  fake server's version, 0.33.2 → 0.40.19. The test takes the pinned version from the Makefile, so the old value made two
  tests fail after ADR-041. No assertion changed.
