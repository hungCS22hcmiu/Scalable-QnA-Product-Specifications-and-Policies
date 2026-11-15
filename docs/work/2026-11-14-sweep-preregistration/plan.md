# Plan — Pre-register the sweep

Design: design.md (approved 2026-11-14)

Rules for every step: `.claude/rules/execution.md`. Never commit. Never edit an existing test. Before any step that
loads a model, run `sysctl -n kern.memorystatus_vm_pressure_level`: 1 or 2 may proceed (write the level in
`Result:`), 4 stops. Every number this plan produces is `citable: no`.

Short names: `E` = `docs/work/2026-11-14-sweep-preregistration/evidence`; anything that may hold Amazon-PQA wording
(questions, answers, judge logs) goes in `E/private/` (gitignored). `CR` = `experiments/results/2026-11-01T21-17-56_cfg4_judgecost`
(the cost run), `OFF` = `experiments/results/2026-11-14T01-43-29_cfg4_scope-off`, `ON` =
`experiments/results/2026-11-14T02-18-25_cfg4_scope-on`, `GATE` = the gate-on run of step 6.6.

**One ordering note.** Entry 9 carries the sha256 of `point_metrics.py` (§3.3 D), so the entries are written after
the code. ADR-032 is still the first text this task writes (§3.2): the metric is fixed on the claim alone, before the
gate rule, the baselines and any code.

## Phase 0 — Baselines

- [x] 0.1 Confirm the §1 hash taken at design approval.
  - Run: `cat E/spec-sha.txt`
  - Pass: one line, `42d86a1f8d358b64…` (written by the main session at approval).
  - Result: `spec-sha.txt` holds `42d86a1f…9e1`; the current §1 hash equals it.
- [x] 0.2 Record `make verify` before any change.
  - Run: `make verify > E/verify-before.txt 2>&1; echo "exit $?" >> E/verify-before.txt`
  - Pass: the file exists. Name every FAIL and SKIPPED target in `Result:` (the reference for 7.1).
  - Result: exit 0; 109 rag tests and 1400 experiments tests pass; no FAIL, no SKIPPED target.

## Phase 1 — The decisions, in the design's order (§3.3 A, B, C)

- [x] 1.1 ADR-032, first (§3.3 A).
  - Files: `docs/decisions.md`: append "ADR-032 — The headline false-hit rate counts the error the cache adds (form
    a′)", in the file's ADR format (Decided line, rationale, alternatives, consequences, `Invalidates:`), with every
    point of §3.3 A: the definition (`n`, `E` with `UNPARSED` misses counted as right, `k′`, the entry found through
    `entry_miss_request_id`), the correction (ADR-026's method inside `E`, scaled by `|E| / n`, the interval scaled
    the same), both golden values (18 / 74 / 88 → 0.1507; 22 / 80 / 94 → 0.1971), what is always printed beside it,
    cross-check b, why c is not taken, the reason, and its `Invalidates:` line. Add its row to the index table, and
    add "headline amended by ADR-032 (M08 stays beside it)" to ADR-026's row.
  - Pass: ADR-032 and its row exist; nothing else of this task is written yet.
  - Result: ADR-032 appended to `docs/decisions.md` (line 2502) with its index row and the ADR-026 row note; goldens 0.1507 and 0.1971 re-checked against `noise_floor.corrected_rate`.
- [x] 1.2 `metrics.md` moves to `counting-v2` (§3.3 A).
  - Files: `docs/contracts/metrics.md`: the status line becomes `counting-v2`, dated, with one sentence on what
    changed and that v1 counts stay readable as v1. M08 names a′ as the headline with formula, filter, denominator,
    interval and correction exactly as ADR-032, and keeps absolute M08 (judged and corrected) printed beside it.
    No other metric changes.
  - Pass: condition 2's `metrics.md` half reads true.
  - Result: `metrics.md` status line, Version paragraph and M08 rewritten (a′ headline with formula, filter, denominator, interval, correction; absolute M08 kept); no other metric touched.
- [x] 1.3 ADR-033 (§3.3 B).
  - Files: `docs/decisions.md`: append "ADR-033 — The support gate is an arm that validation chooses (H1)": the three
    configuration-4 arms kept, τ_s 0.6, no code change; H1's rule word for word as §3.3 B (adopt / keep / otherwise,
    read on a′ **and** absolute M08); the arms the objective may choose per verdict; configuration 5 = configuration
    4's chosen arm plus invalidation, and when it is swept as its own cell; `Invalidates:` as §3.3 B. Index row; add
    "amended by ADR-033" to ADR-009's row and to ADR-016's row (the configuration-5 sentence only).
  - Pass: ADR-033, its row and both amendment notes exist.
  - Result: ADR-033 appended (line 2561) with its index row and the "amended by ADR-033" notes on the ADR-009 and ADR-016 rows.
- [x] 1.4 ADR-034 (§3.3 C).
  - Files: `docs/decisions.md`: append "ADR-034 — Configuration 3 gets a second arm, 3′": 3′'s definition (nearest
    Tier-2 entry with the same `product_id`, and τ; no policy-document partition, no gate) and why it is not 4's
    gate-off arm; the ladder 3 → 3′ → 4 (off, off); Headline B stays against 3, 3′ beside it every time, and the
    "product scoping alone" sentence; 4 against 3′ read by slice (Entry 11), with the reason (a SPEC namespace is
    the product itself; 431 of 606 validation requests are SPEC); five configurations stay; item 6.0 builds the 3′
    path and its record label. `Invalidates:` none (no run). Index row.
  - Pass: ADR-034 and its row exist. Condition 2 now reads true in full.
  - Result: ADR-034 appended (line 2608) with its index row; ADR-032, 033 and 034 each carry an `Invalidates:` line, so condition 2 reads true.

## Phase 2 — Code (§3.4; Python, `experiments/` only)

- [x] 2.1 `experiments/scripts/point_metrics.py` (new).
  - `point(run_dir: Path, floor: dict, workload: Path | None = None) -> dict`: reads `manifest.yaml`,
    `raw/requests.jsonl`, `judge/records.jsonl` and `judge/summary.json`. Returns the arms and τ, the requests, hits
    by tier, the a′ block (`k′`, `|E|`, `n`, judged, Wilson, corrected, interval, `consistent`), the absolute M08
    block (same fields, through `noise_floor.corrected_rate`), M20, the R7 layer counts, `UNPARSED` and
    `rates_reportable`. A hit is charged to the entry its judge record names (`entry_miss_request_id`), never by
    `entry_id`.
  - With `workload`, it also returns `slices`: the same fields for gold SPEC, gold POLICY, gold MIXED (from each
    query's `doc_ids`) and B-within policy (`stratum` B-within and `probe_kind` `policy-condition`, `policy-region` or
    `policy-kind`). Each record joins to one workload query by `(query_raw, product_id)`; a record with no match, or
    with two, stops the function with an error naming it.
  - `paired_b(run_dir: Path, config1_dir: Path) -> dict`: pairs by `qa_id`; `mean([hit wrong] − [config-1 answer
    wrong])` with the discordant counts and Newcombe's paired interval (method 10). Unpaired requests are counted and
    returned, never dropped silently.
  - `main`: `--run-id`, optional `--workload`, optional `--floor` (default `CR/ablation/floor.json`, the file ADR-026
    names); prints JSON; writes nothing under `experiments/results/`.
  - Run: `make lint`
  - Pass: no lint finding in the new file.
  - Result: added `point_metrics.py` (`point`, `paired_b`, `newcombe_paired`, `slice_members`, `main`); `make lint` clean; a smoke run on the cost run gives a′ 22 / 80 / 94, corrected 0.1971.
- [x] 2.2 `experiments/scripts/select_point.py` (new), following Entry 11's text in §3.3 D.
  - `eligible(point: dict) -> str | None`: the reason a point is refused (manifest not admissible, workload not
    validation, `RUN_ID` ending in `-explore`, `rates_reportable` false), or `None`.
  - `select(points: list[dict], delta: float = 0.05, allowed_arms: set | None = None) -> dict`: pure. Holds δ on the
    corrected a′ (judged a′ when `consistent: false`; no judged hits → does not hold). Per configuration, the
    eligible point that holds δ with the most hits; tie → higher τ, then lower rate. None holds δ → "none holds δ",
    the frontier, and the test point with the lowest rate (tie → more hits). Also returns the 3.5 % row.
  - `h1_verdict(points: list[dict]) -> str`: `adopt`, `keep` or `open`, by ADR-033's rule on both metrics.
  - `vs_3prime(slice4: dict, slice3p: dict) -> str`: `beats`, `holds where 3′ cannot` or `null`, by Entry 11's
    slice rule on the gold POLICY slice.
  - `main`: reads `RUNS="…"`, calls `point` for each (with the validation workload), prints the H1 verdict, the
    choice, the frontier and the slice readings.
  - Run: `make lint`
  - Pass: no lint finding in the new file.
  - Result: added `select_point.py` (`eligible`, `select`, `h1_verdict`, `vs_3prime`, `main`); `make lint` clean, module imports.
- [x] 2.3 Makefile targets.
  - Files: `Makefile`: `point-metrics: ## Item 6.1: …` (`RUN_ID=…`, optional `WORKLOAD=…`) and `select-point: ## Item
    6.1: …` (`RUNS="…"`), each with a usage check like `scope-trial`'s; add both to `.PHONY`.
  - Run: `make help | grep -E "point-metrics|select-point"`
  - Pass: both listed.
  - Result: `point-metrics` and `select-point` added to the Makefile and `.PHONY`; both listed by `make help`; without arguments each prints its usage and exits 2. Recipes are quiet (`@`) so stdout is JSON.

## Phase 3 — Unit tests (done conditions 4 and 5)

- [x] 3.1 `experiments/tests/test_select_point.py` (new), on synthetic points, one test per clause of condition 4:
  the point Entry 11 names; the tie rule (τ, then rate); "none holds δ" with the frontier and the lowest-rate test
  point; `consistent: false` reads the judged rate; refusal of a non-validation manifest, an `-explore` run and
  `rates_reportable: false`; the 3.5 % row; `allowed_arms` per H1 verdict; `vs_3prime` one case each for `beats`,
  `holds where 3′ cannot` and `null`; `h1_verdict` one case each for `adopt`, `keep`, `open`, and one where the two
  metrics disagree (`open`).
  - Result: added `test_select_point.py`, 36 tests; a 16-mutant check of `select_point.py` found one survivor (the exact 5-point boundary, float noise), fixed with a 6-place round in `_gaps` and a boundary test; all 16 killed.
- [x] 3.2 `experiments/tests/test_point_metrics.py` (new), on a fixture run folder built in `tmp_path`, one test per
  clause of condition 5: a′ counts as ADR-032; absolute M08's corrected value equals `noise_floor.corrected_rate` on
  ADR-026's worked value; `UNPARSED` leaves numerator and denominator alike; a Tier-1 hit and a hit whose `entry_id`
  a later MISS rewrote are charged to the entry their judge record names; the corrected a′ is 0.1507 on 18 / 74 / 88;
  `point` on `CR` gives 22 / 80 / 94 and 0.1971 (skipped only when `CR/raw/` is absent, with that reason); `paired_b`
  on a two-run fixture pairs by `qa_id` and gives the hand-computed mean difference and discordant counts; the slice
  join stops on an unmatched record.
  - Result: added `test_point_metrics.py`, 24 tests (fixtures in `tmp_path`, plus the `CR` test); a 21-mutant check of `point_metrics.py` leaves none alive; Newcombe's method 10 also checked by Monte Carlo coverage (95.1–96.1 % at nominal 95 %, five correlation settings).
- [x] 3.3 Run the new tests.
  - Run: `pytest experiments/tests/test_select_point.py experiments/tests/test_point_metrics.py -q`
  - Pass: all pass, none skipped (the `CR` test runs here).
  - Result: 60 passed, 0 skipped (`-rs` shows no skip; `pytest` needed the Makefile's user-site PATH).

## Phase 4 — Seam checks on real runs (no model)

- [x] 4.1 The as-run golden of condition 5.
  - Run: `make point-metrics RUN_ID=2026-11-01T21-17-56_cfg4_judgecost > E/point-costrun.json`
  - Pass: a′ `k′` 22, `|E|` 80, `n` 94, corrected 0.1971 (4 places).
  - Result: `E/point-costrun.json` gives `k′` 22, `|E|` 80, `n` 94, corrected 0.1971 [0, 0.6558]; absolute M08 31/94 corrected 0.322; M20 132/528.
- [x] 4.2 Done condition 11, the slice join.
  - Run: `make point-metrics RUN_ID=2026-11-14T01-43-29_cfg4_scope-off WORKLOAD=data/workload-v1-validation.json > E/point-scope-off.json`
  - Pass: 606 of 606 records joined; slice requests gold SPEC 431, POLICY 142, MIXED 33 (sum 606), B-within policy 52.
  - Result: `E/point-scope-off.json`: join 606 of 606; slices SPEC 431, POLICY 142, MIXED 33 (sum 606), B-within policy 52.

## Phase 5 — The entries, then their hash (done conditions 3 and 10)

- [x] 5.1 Entries 9–14 in `docs/preregistration.md` (append-only; a value only, the reasons stay in the ADRs). Each
  heading carries the time from `date "+%Y-%m-%d %H:%M %z"`.
  - Entry 9: ADR-032's definition, both golden values, and `shasum -a 256 experiments/scripts/point_metrics.py`.
  - Entry 10 (6.1-a): τ ∈ {0.80, 0.82, …, 0.98}; the cells 3, 3′, 4 (off, off), 4 (on, off), 4 (on, on) × 10 τ =
    50 runs, plus configurations 1 and 2 once each; about 30 hours; one run per cell, no repeats.
  - Entry 11 (6.1-b): the objective exactly as §3.3 D, with the slice rule, and `shasum -a 256
    experiments/scripts/select_point.py`.
  - Entry 12 (6.1-c): the MIXED band [0.20, 0.60), an on/off arm, not swept (ADR-016). Entry 13 (6.1-d): θ not
    swept, logged (ADR-019). Entry 14: the reading rules of 2b, 2c and the gate-on run, word for word as §3.3 D, and
    "none changes Entries 9–14".
  - Pass: the six entries exist; both sha256 values equal the files' current hashes.
  - Result: Entries 9–14 appended (headings 2026-11-15 01:08 +0700); the sha256 in Entry 9 (`ddc1ccca…`) and Entry 11 (`9d0b6dcd…`) equal the files' current hashes. H1's rule is in Entry 11; the cell list is in Entry 10.
- [x] 5.2 Hash Entries 9–14, before any look.
  - Run: `awk '/^## Entry 15/{exit} /^## Entry 9 /{p=1} p' docs/preregistration.md > E/entries-9-14.txt && shasum -a 256 E/entries-9-14.txt > E/entries-9-14.sha && date "+%Y-%m-%d %H:%M %z"`
  - Pass: the text starts at Entry 9 and ends after Entry 14; write the time in `Result:`.
  - Result: hashed at 2026-11-15 01:08 +0700: `5e6dc968644d191b3c851fe09462484585448ada5d09b44582d9b5232c2527bd` (155 lines, Entry 9 to the `---` after Entry 14); no look output and no gate-on run existed yet.
- [x] 5.3 Done condition 6, the seam check (after the entries).
  - Run: `make point-metrics RUN_ID=2026-11-14T01-43-29_cfg4_scope-off > E/point-off.json`;
    `make point-metrics RUN_ID=2026-11-14T02-18-25_cfg4_scope-on > E/point-on.json`;
    `make scope-trial RUNS="2026-11-14T01-43-29_cfg4_scope-off 2026-11-14T02-18-25_cfg4_scope-on" OUT=E/scope-trial-recheck.json`
  - Pass: for each run, hits, misses and verdict counts equal its `judge/summary.json` and the scope-trial output.
  - Result: for both runs all 18 compared counts are equal (hits 180 / 183, misses 426 / 423, verdicts 361+245 / 363+243, layers, judged-correct and judged-wrong hits and misses vs scope-trial); table in `E/seam-check-5-3.txt`.

## Phase 6 — The three looks (all `citable: no`; §3.5)

- [x] 6.1 Copy the look scripts unchanged.
  - Files: `E/export_sanity.py`, `E/score_sanity.py`, `E/replay_sim.py`: the code blocks of Appendix A steps 5, 6
    and 7 of `docs/learning/tier2-recommendation-for-optimization.md`, byte for byte (code only).
  - Pass: each file's text equals its block (diff against the block extracted from the report).
  - Result: `E/export_sanity.py` (24 lines), `E/score_sanity.py` (55) and `E/replay_sim.py` (82) equal their code blocks of the report (independent awk extraction, `diff` empty); all three compile.
- [x] 6.2 2b, export (no model).
  - Run: `python3 -I E/export_sanity.py CR/raw/requests.jsonl CR/judge/records.jsonl CR/raw/answers E/private/sanity-counterfactual.jsonl`
  - Pass: 503 rows: 409 candidates and 94 controls.
  - Result: `E/private/sanity-counterfactual.jsonl` has 503 rows, 409 candidates and 94 controls (written 2026-11-15 01:09 +0700, after the 01:08 hash).
- [x] 6.3 2b, the judge pass (loads the judge).
  - Run: `ollama stop qwen3.5:2b-q4_K_M`; pressure check;
    `make judge-sanity FILE=E/private/sanity-counterfactual.jsonl > E/private/sanity.log 2>&1`
  - Pass: the log has 503 verdicts; exit 1 only means some rows are `INCORRECT` (§3.7). Pressure in `Result:`.
  - Result: ollama stop done; `E/private/sanity.log` has 503 verdicts (166 CORRECT, 337 INCORRECT, 0 UNPARSED), script exit 1 as expected (make shows 2); 01:09:55 to 01:23:46 +0700; pressure 1 before the first verdict, then 2 (yellow) at 35 of 39 samples and 1 at 4, never 4 (citable: no, yellow allowed).
- [x] 6.4 2b, score (no model; done condition 7).
  - Run: `python3 -I E/score_sanity.py E/private/sanity.log CR/raw/requests.jsonl CR/judge/records.jsonl data/workload-v1-validation.json > E/private/score-sanity-costrun.txt`
  - Pass: block C0 says 94 of 94; otherwise **stop** and report. Copy the counts of C0 and C1 (numbers only) to
    `E/2b-costrun.txt`.
  - Result: C0 94 of 94 (503 rows read, 0 missing, 0 UNPARSED); C1 absolute passed 27/88, refused 39/105 (+0.065), a′ passed 18/88, refused 16/105 (−0.052); counts in `E/2b-costrun.txt`, full output in `E/private/`.
- [x] 6.5 2c (no model; done condition 8).
  - Run: `python3 -I E/replay_sim.py OFF/raw/requests.jsonl OFF/judge/records.jsonl data/v1-draft/workload/vectors.json data/workload-v1-validation.json > E/replay-sim-selftest.txt`
  - Pass: T1 and T2 hold on 606 of 606. If not, run the same on `CR` (622 of 622) and say so in `Result:` and in
    Entry 16. Then the same command with `--gap` on the run that passed, `> E/replay-sim-gap.txt`.
  - Result: on the arm-off run T1 holds (346 candidates, max difference 0.00000) but T2 finds the logged candidate on only 462 of 606 (the script's T2 uses the pre-ADR-024 namespace), so, as the step says, the cost run was used: T1 503 candidates (0.00000), T2 622 of 622; `--gap` ran on the cost run (`E/replay-sim-gap.txt`, 2026-11-15 01:25 +0700). Fallback to be said in Entry 16.
- [x] 6.6 The gate-on replay (loads the generator and the embedder).
  - Run: `make cache-reset`; pressure check; in one shell
    `RUN_ID=$(date +%Y-%m-%dT%H-%M-%S)_cfg4_gate-on-explore CONFIG_ID=4 MUTATION=off SUPPORT_GATE=on LANE_SIGMA_HI=0.20 REUSE_TAU=0.85 CACHE_CAPACITY=156 SCOPE_ARM=off make dev 2>&1 | tee E/private/gateway-gate-on.log`;
    in another `make replay SPLIT=validation 2>&1 | tee E/private/replay-gate-on.log`; sample pressure each minute
    to `E/pressure-gate-on.log`; stop the gateway with `kill -INT` on the gateway binary.
  - Pass: 606 sent, 16 skipped, 0 SHED; no `THIS RUN IS INCOMPLETE`; the last `gateway:` line is
    `gateway: run ended cleanly`; pressure never 4. The `RUN_ID` is later than 5.2's time.
  - Result: RUN_ID `2026-11-15T01-25-39_cfg4_gate-on-explore` (GATE; later than the 01:08 hash); judge model unloaded and `make cache-reset` first; pressure 1 at all 24 samples (`E/pressure-gate-on.log`), citable: no; 606 sent, 16 skipped, 606 http_200, 0 shed (510 MISS, 96 TIER2_HIT; refusal causes NONE 96, SUPPORT 71, SIMILARITY 166); records `support_gate` on, `mixed_lane` off, `scope_arm` off on all 606; no INCOMPLETE line; stopped with `kill -INT` on the gateway binary; last `gateway:` line is `run ended cleanly`.
- [x] 6.7 Manifest and judge.
  - Run: `make run-manifest RUN_ID=<GATE> GATEWAY_LOG=E/private/gateway-gate-on.log SPLIT=validation && make run-manifest-check RUN_ID=<GATE> GATEWAY_LOG=E/private/gateway-gate-on.log`;
    `ollama stop qwen3.5:2b-q4_K_M`; pressure check; `make judge RUN_ID=<GATE>`
  - Pass: `admissible: true`, `support_gate: on`; `judge/` written. Pressure in `Result:`.
  - Result: pressure 1 before the manifest and at all 60 samples during the judge pass (citable: no); `make run-manifest`: admissible true, arms config 4 / off / on / off / scope_arm off, 606 records; `run-manifest-check` ok; generator and embedder unloaded (`ollama stop`); `make judge` wrote `judge/` (606 records, CORRECT 366, INCORRECT 240, 0 UNPARSED, `rates_reportable` true), 01:48:15 to 02:03:36 +0700.
- [x] 6.8 Compare the two manifests (done condition 9).
  - Files: `E/compare_manifests.py` (new, read-only): compares, between `OFF` and `GATE`, `arms` without
    `support_gate`, `envelope` without process IDs, the Redis version, `corpus`, `workload`, `cache`, `retrieval`,
    `generator` and `records.count`, and lists the fields that differ.
  - Run: `python3 -I E/compare_manifests.py OFF/manifest.yaml experiments/results/<GATE>/manifest.yaml > E/manifest-compare.txt`
  - Pass: every compared field is equal; only `run_id`, times, the gateway SHA and `dirty`, process IDs and
    `records.by_cache` differ.
  - Result: `E/compare_manifests.py` written (read-only); `E/manifest-compare.txt`: all 9 compared fields equal (arms without `support_gate`, envelope without process IDs, Redis version, corpus, workload, cache, retrieval, generator, `records.count` 606); only `support_gate` off to on, `run_id`, times, gateway SHA and `dirty`, process IDs and `records.by_cache` differ. Run without `-I` because `-I` hides PyYAML (user site); inputs are the repo's own manifests.
- [x] 6.9 2b on the gate-on run's own SUPPORT refusals, and the side-by-side.
  - Run: the 6.2–6.4 commands with `GATE` in place of `CR`, writing `E/private/sanity-gate-on.jsonl`,
    `E/private/sanity-gate-on.log` and `E/private/score-sanity-gate-on.txt` (generator unloaded, pressure check
    before the judge); then `make point-metrics RUN_ID=<GATE> > E/point-gate-on.json`.
  - Pass: C0 reproduces every control verdict of `GATE/judge/records.jsonl` (otherwise stop). Counts to
    `E/2b-gate-on.txt`; the comparison of `E/point-gate-on.json` with `E/point-off.json` printed in `Result:`.
  - Result: export 333 rows (237 candidates, 96 controls); generator unloaded, pressure 1 at all 32 samples (citable: no); judge pass 112 CORRECT, 221 INCORRECT, 0 UNPARSED; C0 96 of 96; C1 absolute passed 40/96, refused 28/71 (−0.022), a′ passed 17/96, refused 8/71 (−0.064); counts in `E/2b-gate-on.txt`. Side by side at τ 0.85 (gate off → gate on): hits 180 → 96; a′ k′/E/n 22/115/180 → 17/70/96, judged 0.122 → 0.177, corrected 0.0597 → 0.1302; absolute M08 judged 71/180 = 0.394 → 40/96 = 0.417, corrected 0.4287 → 0.4653; M20 174/426 → 200/510 (`E/gate-on-vs-off.txt`).
- [x] 6.10 Entries 15–17 (exploratory, dated, append-only): what 2b, 2c and the gate-on run showed, each read by
  Entry 14's rule word for word. Entries 9–14 are not touched.
  - Pass: three entries exist, each later than the output it reads.
  - Result: Entries 15 (2b on the cost run: refused − passed +6.5 points judged, −5.2 points a′ → not decided), 16 (2c on the cost run after the fallback: the gap condition holds at 2 of 7 τ values → a null is expected) and 17 (gate-on run: −2.2 and −6.4 points → the gate does not filter) appended, all 2026-11-15 02:13 +0700; Entries 9–14 not touched.

## Phase 7 — Run and verify every done condition

- [x] 7.1 Done condition 1 — `make verify`
  - Pass: no FAIL; any SKIPPED target listed by name (compare with 0.2).
  - Result: `make verify` exit 0 (`E/verify-after.txt`): go vet, build and tests ok, ruff clean, 109 rag tests and 1462 experiments tests pass (1400 before + 62 new); no FAIL and no SKIPPED target, as in `E/verify-before.txt`.
- [x] 7.2 Done condition 2 — read `docs/decisions.md` (ADR-032, ADR-033, ADR-034, each with `Invalidates:`) and
  `docs/contracts/metrics.md` (`counting-v2`; the headline's formula, filter, denominator, interval and correction;
  absolute M08 kept).
  - Result: ADR-032, ADR-033 and ADR-034 are in `decisions.md`, each with an `Invalidates:` line and an index row; `metrics.md` is `counting-v2` (2026-11-15) with the a′ headline (formula, filter, denominator, interval, correction, goldens 0.1507 and 0.1971) and absolute M08 kept.
- [x] 7.3 Done condition 3 — Entries 9–14 cite 6.1-a, 6.1-b, 6.1-c, 6.1-d, the H1 rule, the cell list and the three
  reading rules; their times are earlier than 6.2's output and than the `GATE` `RUN_ID`.
  - Result: Entries 9–14 name 6.1-a (Entry 10), 6.1-b (Entry 11), 6.1-c (12), 6.1-d (13); the H1 rule is in Entry 11, the cell list in Entry 10, the three reading rules in Entry 14; headings 01:08 +0700, before 6.2's output (01:09:37) and the `GATE` `RUN_ID` (01:25:39).
- [x] 7.4 Done condition 4 — `pytest experiments/tests/test_select_point.py -q`
  - Result: 38 passed.
- [x] 7.5 Done condition 5 — `pytest experiments/tests/test_point_metrics.py -q` and `E/point-costrun.json` (22 / 80
  / 94, 0.1971).
  - Result: 24 passed, 0 skipped; `E/point-costrun.json`: `k′` 22, `|E|` 80, `n` 94, corrected 0.1971.
- [x] 7.6 Done condition 6 — the 5.3 comparison holds for both runs.
  - Result: `point_metrics` and `scope-trial` re-run: both JSON files reproduce byte for byte, and all 18 compared counts per run are equal (`E/seam-check-5-3.txt`: ALL EQUAL).
- [x] 7.7 Done condition 7 — C0 94 of 94 (`E/2b-costrun.txt`); C1's reading is in Entry 15.
  - Result: C0 94 of 94 in `E/2b-costrun.txt`; C1 (+6.5 points judged, −5.2 points a′) is read in Entry 15 by Entry 14's rule: not decided.
- [x] 7.8 Done condition 8 — T1 and T2 on 606 of 606 (or 622 of 622, said so); the `--gap` reading is in Entry 16.
  - Result: not 606 of 606: on the arm-off run T2 gave 462 of 606 (T1 held); on the cost run T1 503 candidates (0.00000) and T2 622 of 622 (`E/replay-sim-selftest-costrun.txt`), so `--gap` ran on the cost run; Entry 16 says so and reads it: a null is expected (gap condition at 2 of 7 τ values).
- [x] 7.9 Done condition 9 — `make run-manifest-check RUN_ID=<GATE> GATEWAY_LOG=E/private/gateway-gate-on.log`;
  `E/manifest-compare.txt`; `E/pressure-gate-on.log` never 4; the log's last `gateway:` line; the 6.9 control check.
  - Result: `run-manifest-check: ok` (admissible true, `support_gate: on`); `E/manifest-compare.txt`: 9 of 9 compared settings equal; pressure 1 at all 24 samples; last `gateway:` line `run ended cleanly`; C0 96 of 96; `judge/` written.
- [x] 7.10 Done condition 10 — `awk '/^## Entry 15/{exit} /^## Entry 9 /{p=1} p' docs/preregistration.md | shasum -a 256`
  equals the hash in `E/entries-9-14.sha`; `awk '/^## 1\. Spec/,/^## 2\. Impact/' docs/work/2026-11-14-sweep-preregistration/design.md | shasum -a 256`
  equals `E/spec-sha.txt`.
  - Result: Entries 9–14 hash `5e6dc968…27bd`, equal to `E/entries-9-14.sha` after the last look; the §1 hash `42d86a1f…9e1` equals `E/spec-sha.txt`.
- [x] 7.11 Done condition 11 — `E/point-scope-off.json`: 606 of 606 joined; slices 431, 142, 33, 52.
  - Result: join 606 of 606; slices SPEC 431, POLICY 142, MIXED 33 (sum 606), B-within policy 52.

## Phase 8 — Review change 1: M22, the reuse oracle (design §3.10; `citable: no`; no model)

- [x] 8.1 `metrics.md` moves to `counting-v3` and gains M22.
  - Files: `docs/contracts/metrics.md`: status line `counting-v3`, dated 2026-11-15, "v3 adds M22 only; a v2 count is
    a v3 count"; the Version paragraph and the intro's metric count follow. M22 "Reuse against the label oracle" in
    the six parts, with §3.10's oracle, counts, rates and limits word for word. No other metric changes.
  - Pass: M22 exists; `git diff docs/contracts/metrics.md` touches only the status, version, intro and M22 lines.
  - Result: `metrics.md` is `counting-v3` (status, v3 note, Version, intro, one M22 Index row, M22 in six parts from §3.10's words); checked by `diff` against a copy taken before this step, because `git diff` also shows the uncommitted v2 edit; nothing else changed.
- [x] 8.2 `experiments/scripts/reuse_oracle.py` (new), as §3.10.
  - Run: `make lint`
  - Pass: no lint finding in the new file.
  - Result: added `reuse_oracle.py` (`oracle`, `rows_of`, `tally`, `main`; `ts` parsed as a time, the entry of a label false hit found by R7's rule through `judge.entry_misses`); `make lint` clean, module imports.
- [x] 8.3 Makefile target `reuse-oracle`.
  - Files: `Makefile`: `reuse-oracle: ## Item 6.1 (review change): M22, the reuse oracle of one run; read-only, no
    model` with `RUN_ID` and `WORKLOAD` required, a usage check like `point-metrics`' and quiet recipes; `.PHONY`.
  - Run: `make help | grep reuse-oracle`; `make reuse-oracle; echo "exit $?"`
  - Pass: listed; without arguments it prints its usage and exits 2.
  - Result: `reuse-oracle` added to the Makefile and `.PHONY` (quiet recipe, `RUN_ID` and `WORKLOAD` both required); listed by `make help`; `make reuse-oracle` prints its usage and exits 2.
- [x] 8.4 `experiments/tests/test_reuse_oracle.py` (new): one test per §3.10 test clause.
  - Run: `pytest experiments/tests/test_reuse_oracle.py -q -rs`
  - Pass: all pass, none skipped.
  - Result: added `test_reuse_oracle.py`, 23 tests, 23 passed, 0 skipped (the two golden tests ran); a 21-mutant check of `reuse_oracle.py` (file order, `ts` as text, unserved seeding, key without product, join, TP/FM/false-hit definitions, split, null cause, each rate, H − S, lane, leader versus first or last MISS) leaves none alive; two tests were tightened after one mutant survived.
- [x] 8.5 The goldens on both runs.
  - Run: `make reuse-oracle RUN_ID=2026-11-14T01-43-29_cfg4_scope-off WORKLOAD=data/workload-v1-validation.json > E/oracle-off.json`;
    `make reuse-oracle RUN_ID=2026-11-15T01-25-39_cfg4_gate-on-explore WORKLOAD=data/workload-v1-validation.json > E/oracle-gate-on.json`
  - Pass: `n` / `S` / `H` / `TP` / `FM` / label false hits are 606 / 232 / 180 / 147 / 85 / 33 and 606 / 232 / 96 /
    76 / 156 / 20. Otherwise **stop** and report both outputs.
  - Result: both match. Arm off `E/oracle-off.json`: `n` 606, `S` 232, `H` 180, `TP` 147, `FM` 85 (SIMILARITY 62, null 23), label false hits 33 (all same product); ρ 0.383, h 0.297, recall 0.634, precision 0.817, `H − S` −52. Gate on `E/oracle-gate-on.json`: 606 / 232 / 96 / 76 / 156 (SIMILARITY 62, SUPPORT 59, null 35) / 20 (all same product); recall 0.328, precision 0.792, `H − S` −136. Join 606 of 606 on both; nothing unserved.
- [x] 8.6 Entry 18 in `docs/preregistration.md` (append-only), heading time from `date "+%Y-%m-%d %H:%M %z"`, as §3.10,
  with `shasum -a 256 experiments/scripts/reuse_oracle.py`.
  - Pass: the entry exists and its sha256 equals the file's current hash.
  - Result: Entry 18 appended after Entry 17, heading 2026-11-15 13:09 +0700, with `reuse_oracle.py` sha256 `a41616a6…511f`, equal to the file's current hash; M22 by reference to `metrics.md`, never read by the objective, changes none of Entries 9–14.
- [x] 8.7 Re-run the checks this change could break.
  - Run: `make verify`; done condition 10's two commands (plan 7.10); `shasum -a 256 experiments/scripts/point_metrics.py experiments/scripts/select_point.py`
  - Pass: `make verify` has no FAIL and no SKIPPED target; both condition-10 hashes still match; the two sha256 values
    equal those in Entries 9 and 11.
  - Result: `make verify` exit 0 (`E/verify-phase8.txt`): 109 rag and 1485 experiments tests pass (1462 + 23 new), no FAIL, no SKIPPED target; Entries 9–14 hash `5e6dc968…27bd` equals `E/entries-9-14.sha`; §1 hash `42d86a1f…9e1` equals `E/spec-sha.txt`; `point_metrics.py` `ddc1ccca…` and `select_point.py` `9d0b6dcd…` equal the values in Entries 9 and 11; nothing written under `experiments/results/`.
