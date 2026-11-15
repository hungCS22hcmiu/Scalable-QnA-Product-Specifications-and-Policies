# Pre-register the sweep

Status: opened 2026-11-14 · spec approved 2026-11-14 · design approved 2026-11-14 · plan approved 2026-11-15
§3 changed §1–§2 (2026-11-14): conditions 4, 8 and 9 sharpened (exploratory runs refused, the replayed run named,
the gate-on manifest compared); configuration 5 follows configuration 4's chosen arm (ADR-016 amended); no per-run
metrics file, so `interfaces.md` is unchanged.
Design check failed at the first design `/approve` (2026-11-14), fixed, awaiting re-approval: condition 5 now names
a′'s two golden values (failure mode 3 had none in §1), and the as-run one (22 / 80 / 94 → 0.1971) is added because
18 / 74 / 88 is the report's ADR-024 view; condition 9 lists the setting fields compared (the old wording would fail on
process IDs and hit counts). §3: Entry 11 says which rate a rule reads when the correction is `consistent: false`;
Entry 14's 2b rule says "on both" twice; `metrics.md` moves to `counting-v2`.
Revised again before re-approval (2026-11-14, the author's request): 3′ is read by slice, because a SPEC namespace is
the product itself, as in 3′. Entry 11 gets the slice rule (gold POLICY slice; B-within policy beside it); condition 4
tests it; new condition 11 pins the slice join; §2 names the workload file as a new input.
Design check failed at the second design `/approve` (2026-11-14), fixed, awaiting re-approval: `h1_verdict` and
`paired_b` had no done condition; condition 4 now tests every H1 verdict, condition 5 a `paired_b` fixture (failure
modes 12 and 13).
Review change 1 (2026-11-15, the author's request at `review`): M22, a label-based reuse oracle, §3.10 and plan
Phase 8. §1 is not edited, because its hash is condition 10; the new checks are §3.10's and Phase 8's pass lines.
Super-plan item: 6.1 — Pre-register the sweep before running it

## 1. Spec

**The change.** Fix every choice that Phase 6's sweep depends on, in writing, dated and as tested code, before any
sweep point runs. These are: the headline false-hit metric, the support gate as an arm (H1), the baselines, the τ
grid, the selection objective, θ and the MIXED band. Then take three looks at validation data. Each look has a
reading rule written before it, and none may change what was fixed.

- **A. The headline metric (first, decided on the claim alone).** An ADR names the form of "false hit" that the
  headline uses. The candidates are the 12 Nov report's: a′ (a hit judged `INCORRECT` whose entry's MISS was judged
  `CORRECT`, any R7 layer), b (M08 − M20, paired by `qa_id` against configuration 1) and c (pipeline equivalence). It
  also names the noise correction and interval (ADR-026's method), and what is printed beside the headline every
  time: absolute M08, the layer counts and M20. `metrics.md` changes to match.
- **B. The support gate as an arm (H1).** An ADR amends ADR-009: the gate is no longer served by default. Both arms
  run at every τ, and validation chooses between them by the written objective. H1's decision rule is written word
  for word, read on both the headline metric and absolute M08. τ_s stays 0.6.
- **C. The baselines.** An ADR says whether configuration 3 (similarity alone, ADR-019) is joined by 3′
  (similarity within `product_id`) as an arm, and how Headline B reads against each. There stay five
  configurations.
- **D. The sweep.** Dated entries in `preregistration.md` fill the four reserved names. 6.1-a is the τ grid, with
  the run count and machine time it implies. 6.1-b is the objective: which δ rule it uses (ADR-026's "holds" or
  "certified"), the tie rule, the 3.5 % row, and what the headline says if no point holds δ. 6.1-c is the MIXED band
  (ADR-016). 6.1-d is θ (not swept, ADR-019). One more entry lists the cells of item 6.2 (configuration × arm × τ).
  The objective and the per-run metrics are code with tests, and the entries record each file's sha256.
- **E. Three looks, each after D, each `citable: no`, each recorded as a dated exploratory entry whose reading rule
  was written before the look:**
  1. **2b:** the counterfactual judge pass on the cost run `2026-11-01T21-17-56_cfg4_judgecost`: the 409 judged
     candidates and the 94 hits as controls. The rule is the 12 Nov report's (refused − passed ≥ +15 points means
     the gate filters; ≤ +5 means it does not).
  2. **2c:** `replay_sim.py --gap` (configuration 3 against configuration 4 with the gate off) on the stored
     validation vectors, read by the report's rule. It only fills the expected-outcome line of Headline B.
  3. **One gate-on replay** at τ 0.85, identical to `2026-11-14T01-43-29_cfg4_scope-off` except
     `SUPPORT_GATE=on`. It is judged, and its SUPPORT refusals go through the same counterfactual pass. This shows
     the gate under the new prompt. It is not a sweep point and decides nothing.

**Done conditions.**

1. `make verify`: no FAIL; any SKIPPED target listed by name.
2. `decisions.md` holds the three ADRs of A, B and C, each with its `Invalidates:` line. `metrics.md` defines the
   headline metric with its formula, filter, denominator, interval and correction, and keeps absolute M08.
3. `preregistration.md` holds dated entries citing 6.1-a, 6.1-b, 6.1-c and 6.1-d, the H1 rule, the cell list, and
   the reading rules of the three looks. Each is timed before the first look's output and before the gate-on
   `RUN_ID`.
4. A pytest pins the objective (`select_point`) on synthetic frontiers. It picks the point the 6.1-b entry names,
   and it applies the tie rule. When no point holds δ, it returns "none holds δ" and the frontier. It refuses a run
   whose manifest is not the validation workload, a run whose `RUN_ID` ends in `-explore`, and a run whose
   `judge/summary.json` has `rates_reportable: false`. It reads 4 against 3′ on the gold POLICY slice by Entry 11's
   slice rule: one synthetic case for each outcome (beats, holds δ where 3′ cannot, null). `h1_verdict` returns
   ADR-033's verdict: one synthetic case each for adopt, keep and open, and one where the two metrics disagree (open).
5. A pytest pins the per-run metrics (`point_metrics`) on a fixture. The headline metric counts exactly as the ADR
   says. Absolute M08's corrected value equals `noise_floor.corrected_rate` on ADR-026's worked value. `UNPARSED`
   leaves numerator and denominator alike. A Tier-1 hit, and a hit whose `entry_id` a later MISS rewrote, are
   charged to the entry their judge record names. The corrected a′ is 0.1507 on `k′` 18, `|E|` 74, `n` 88, and
   `point` on the cost run gives `k′` 22, `|E|` 80, `n` 94 and a corrected a′ of 0.1971. `paired_b` on a two-run
   fixture pairs by `qa_id` and gives the hand-computed mean difference and discordant counts.
6. `point_metrics` on `2026-11-14T01-43-29_cfg4_scope-off` and `2026-11-14T02-18-25_cfg4_scope-on` counts the same
   hits, misses and verdicts as their `judge/summary.json` and `make scope-trial`. This is the seam check that it
   reads the records right. It runs after condition 3's entries.
7. 2b: block C0 reproduces 94 of 94 control verdicts from `records.jsonl` (otherwise stop). Block C1 is printed, and
   its reading by the written rule is in an exploratory entry.
8. 2c: `replay_sim.py` finds the logged candidate on every request of the run it replays (its tests T1 and T2:
   606 of 606 on `2026-11-14T01-43-29_cfg4_scope-off`, or 622 of 622 on the cost run) before `--gap` runs.
   The `--gap` reading is in an exploratory entry.
9. The gate-on run: `make run-manifest-check` passes (`admissible: true`, `support_gate: on`), `judge/` is written,
   pressure is recorded at 1 or 2 (never 4), and its log ends with `gateway: run ended cleanly`. Its manifest equals
   the arm-off run's in every setting: `arms` but `support_gate`, `envelope` without its process IDs, the Redis
   version, `corpus`, `workload`, `cache`, `retrieval`, `generator` and `records.count`. Only `run_id`, the times,
   the gateway SHA and `dirty`, the process IDs and the results (`records.by_cache`) may differ. Its control check
   (as 7) passes, and the comparison with the arm-off run is printed.
10. The sha256 of the entries of condition 3, taken before the first look, still matches after the last look. The
    §1 hash is unchanged after design approval.
11. `point_metrics` with the validation workload on `2026-11-14T01-43-29_cfg4_scope-off` joins 606 of 606 records to
    one workload query each (by `query_raw` and `product_id`; an unmatched record stops it), and gives the slice
    sizes gold SPEC 431, gold POLICY 142, gold MIXED 33 (sum 606) and B-within policy 52.

**Out of scope.** Running the sweep (6.2). Configuration-selection code (6.0) and the static arm (6.3). H2
(write-time admission) and any other new gate. The scope arm in the sweep (ADR-031). Any change to δ, the
correction, τ_s, the judge, the references, the generator, its prompt, the corpus or the workload. Metric c's new
judge. Any run on the test split.

## 2. Impact

**Files.** Docs: `docs/decisions.md` (three ADRs), `docs/preregistration.md` (entries, append-only),
`docs/contracts/metrics.md` (the headline metric). Python, `experiments/` only: new `point_metrics.py` and
`select_point.py`, their tests, and possibly Makefile targets. The 12 Nov report's read-only scripts
(`export_sanity.py`, `score_sanity.py`, `replay_sim.py`, now only in the gitignored report) go to this trail's
`evidence/`. `point_metrics` also reads the split's workload file (gitignored, read-only) for the slices. No Go, no
`rag/` code. `docs/architecture.md`'s boundaries hold: analysis stays in `experiments/`,
reading `raw/` and `judge/`, never the hit path.

**Frozen values touched.**

- **ADR-009 ("the support gate is served"):** amended by B. The gate's code and `SUPPORT_GATE` do not change.
- **ADR-016's "configuration 5 runs with the gate on and MIXED on":** amended by B. Configuration 5 takes the arm
  validation chooses for configuration 4. ADR-016's three configuration-4 arms and its band stay.
- **M08 as the headline (`metrics.md`; ADR-026's "every wrong hit counts"):** amended if A picks a′ or b. Absolute
  M08, its correction and δ = 5 % stay, printed beside the headline.
- **New frozen values:** the headline metric, the τ grid, the objective, the H1 rule, the baseline set, the slices
  and the slice rule against 3′, and the three reading rules.
- **Unchanged:** δ 5 % and ADR-026's correction, τ_s 0.6, θ not swept (ADR-019), the band [0.20, 0.60) (ADR-016),
  `judge-v1` and its references, the generator and its prompt `7a6acf97…`, the corpus and workload, `SCOPE_ARM`
  `off`, five configurations.
- **Not edited here, flagged for the author:** CLAUDE.md's four-conjunct reuse formula has been out of date since
  ADR-019 (θ), and B makes it more so.
- **Runs invalidated:** none. No M08 rate and no frontier point has been reported against δ. The cost run and the
  three runs of 2026-11-14 are read, not changed. The gate-on run is new and `citable: no`.

**Contract change.** `metrics.md` only (the headline metric, a contract document). `point_metrics` writes no
per-run file, so `interfaces.md` is unchanged. Python only; no seam with Go changes.

**Measurement change.** Yes. The headline false-hit rate may count only the error the cache adds (a′ or b), with
absolute M08 beside it. The gate stops being part of the served rule and becomes an arm that validation chooses.

**New dependency.** None. The looks use the judge and the generator already installed, one at a time, under the
pressure rule.

**Cut scope reinstated.** No. H2 is not built; no learned model, no classifier, nothing on the hit path.

## 3. Design

### 3.1 Approach

Write every choice as a dated record first, as code with tests second, and look at data last. The order is the
12 Nov report's: the metric is decided on the claim alone, then H1's rule is read on two metrics so the metric
cannot decide the gate, then the grid and the objective, then the looks. Each look reads by a rule written before it,
and the entries are hashed before the first look.

*The alternative it beat:* write the entries as prose only and let item 6.2 compute the objective by hand. Prose
leaves room to read a rule two ways after the numbers exist; code pinned by a test and a hash does not.

### 3.2 Order of work

```mermaid
flowchart LR
    A[ADR-032 metric] --> E9[Entry 9]
    E9 --> B[ADR-033 gate arm, H1 rule] --> C[ADR-034 baselines 3 and 3′]
    C --> CODE[point_metrics + select_point, tests]
    CODE --> D[Entries 10–14: grid, objective, band, θ, reading rules]
    D --> H[hash Entries 9–14]
    H --> L1[look 2b] & L2[look 2c] & L3[gate-on run]
    L1 & L2 & L3 --> X[Entries 15–17: what each look showed]
    X --> H2[hash check: Entries 9–14 unchanged]
```

### 3.3 The decisions

**A. ADR-032 — the headline false-hit rate counts the error the cache adds (form a′).**

- *Definition.* Over the judged hits of a point (`TIER1_HIT` or `TIER2_HIT`, verdict `CORRECT` or `INCORRECT`), `n`
  is their count. `E` is the hits whose entry's MISS was judged `CORRECT`, or `UNPARSED` (counted as right, which
  is conservative). `k′` is the hits in `E` judged `INCORRECT`, whatever R7 layer they have. The judged a′ is
  `k′ / n`. The entry is found through the judge record's `entry_miss_request_id`, so a Tier-1 hit is charged to
  the entry it copies.
- *Correction.* ADR-026's method applied inside `E`: `noise_floor.corrected_rate(k′, |E|, floor.hits)`, then
  scaled by `|E| / n`, with the interval scaled the same way. Two golden values. The arithmetic: `k′` 18, `|E|`
  74, `n` 88 gives 0.1507 (0.1792 × 74/88); these are the 12 Nov report's counts in its "ADR-024 view", which
  drops the cost run's 6 cross-product hits. The run as recorded: `k′` 22, `|E|` 80, `n` 94 gives 0.1971
  (0.2316 × 80/94); the report's own as-run count is also 22 of 94.
- *`metrics.md`* moves to `counting-v2`, dated, as its own version rule asks (numbers were counted under v1).
- *Always printed beside it:* absolute M08 (judged and corrected), the layer counts, `UNPARSED`, M20, and `|E|`.
- *Cross-check b:* the paired difference against configuration 1 by `qa_id`, `mean([hit wrong] − [config-1 answer
  wrong])`, with the discordant counts and Newcombe's paired interval (method 10). It needs a configuration-1 run,
  so item 6.2 prints it; here it is code and a test only.
- *Not taken:* c, pipeline equivalence. Its noise floor is unknown, and it would reopen ADR-022, ADR-023, ADR-026 and
  the item 5.2 labels.
- *Reason, stated without any arm:* the thesis claims a reuse rule; the generator is frozen and is not the
  contribution (the author, 2026-11-12). *Invalidates:* ADR-026's "every wrong hit counts" as **the headline**
  (M08 stays, beside it). No rate was reported, so nothing published changes.

**B. ADR-033 — the support gate is an arm that validation chooses (H1).**

- Configuration 4 keeps ADR-016's three arms: (gate off, MIXED off), (gate on, MIXED off), (gate on, MIXED on).
  `τ_s` stays 0.6. No code changes.
- *H1's rule, word for word from the 12 Nov report,* read on a′ **and** absolute M08, comparing (gate off, MIXED
  off) with (gate on, MIXED off) at each τ:
  - **Adopt gate off** if it has ≥ 1.5× the hits at every τ, and at a majority of τ values its judged rate is
    within 5 points of gate on, on each of the two metrics.
  - **Keep the gate** if gate on is lower by more than 10 points on either metric at a majority of τ values.
  - **Otherwise**, or if the metrics disagree: both arms stay candidates for the objective.
- The objective (D) chooses only among the arms the verdict allows: adopt → (off, off); keep → the two gate-on
  arms; otherwise → all three.
- **Configuration 5** is configuration 4's chosen arm plus invalidation (amends ADR-016's "gate on and MIXED on").
  At `mutation: off` it has the same served path as that arm, so it is not swept separately; its mutation-off row
  is that point. Item 6.0's tests decide whether the paths are truly the same; if not, configuration 5 is swept as
  its own cell.
- *Invalidates:* ADR-009's "the gate is served"; ADR-016's configuration-5 sentence. No run.

**C. ADR-034 — configuration 3 gets a second arm, 3′.**

- **3** stays ADR-019's: the nearest Tier-2 entry overall and τ. **3′** is the nearest Tier-2 entry with the same
  `product_id` and τ: no policy-document partition, no gate. It is not configuration 4's gate-off arm, because
  that also splits POLICY entries by policy document (ADR-024, ADR-028).
- *Why:* every request carries a `product_id` (ADR-025), so "similarity within the product" is the baseline a
  reviewer will ask for. The ladder 3 → 3′ → 4 (off, off) then splits the gain into product scoping (mostly
  B-cross) and the policy-document partition (mostly B-within), which is what Phase 6's exit asks to report.
- **Headline B stays against 3**, as `Final_Proposal.md` §9.5 pre-registered. 3′ is reported beside it, every time.
  If 4 beats 3 and not 3′, the thesis says the gain is product scoping alone.
- **4 against 3′ is read by slice** (Entry 11). A SPEC namespace is the product itself, as in 3′, so the
  policy-document partition can only act on POLICY questions. Read on the whole workload, the 431 of 606 validation
  requests that are SPEC would dilute it into a null that says nothing about the partition. The slices come from the
  workload (gold `doc_ids`, `stratum`, `probe_kind`), never from a configuration's own lane, so every configuration is
  sliced the same way.
- Five configurations stay. Item 6.0 builds the 3′ path and its record label.

**D. The pre-registration entries** (`preregistration.md`, append-only; a value only, the reasons are in the ADRs).

- **Entry 9:** ADR-032's definition, the golden value, and the sha256 of `point_metrics.py`.
- **Entry 10 — 6.1-a, the τ grid:** τ ∈ {0.80, 0.82, …, 0.98}, 10 points, the same for every τ-dependent cell. The
  cells on validation: 3, 3′, 4 (off, off), 4 (on, off), 4 (on, on), that is 5 × 10 = 50 runs, plus configurations
  1 and 2 once each. At about 35 minutes a run (20 for the replay, 15 for the judge), that is about 30 hours. One run
  per cell, with no repeats.
- **Entry 11 — 6.1-b, the objective,** with the sha256 of `select_point.py`:
  - A point is **eligible** when its manifest is admissible, its workload is validation, its `RUN_ID` does not end in
    `-explore`, and `rates_reportable` is true.
  - A point **holds δ** when its corrected a′ is ≤ 0.05 (ADR-026's "holds"; nothing can be certified with this
    floor). When the correction is `consistent: false`, it holds δ only if its judged a′ is ≤ 0.05. A point with no
    judged hits has no rate and does not hold δ.
  - **Per configuration** (3, 3′, 4 over the arms ADR-033 allows): choose the eligible point that holds δ with the
    most hits. A tie goes to the higher τ, then to the lower corrected a′.
  - **No point holds δ** for a configuration: it has no operating point at δ. Its validation frontier is reported,
    and its test point is the one with the lowest corrected a′ (a tie goes to more hits).
  - **The rate a rule reads:** every rule above that reads the corrected a′ (holds δ, the tie, the lowest rate)
    reads the judged a′ instead when the correction is `consistent: false`.
  - **The 3.5 % row:** the same rule at 0.035, reported as a second row.
  - **Test:** each chosen point runs once on test. No test number informs any choice.
  - **The reading of Headline B** (§9.5): 4 beats 3 when both hold δ on test and 4's hit-rate Wilson interval lies
    wholly above 3's. The intervals overlap → coincident, a pre-registered null. 4 holds δ and 3 does not →
    "4 holds δ where 3 cannot". Neither holds δ → a null, reported with both frontiers.
  - **The reading against 3′, by slice** (ADR-034). The slices, from the workload: gold SPEC (`doc_ids` all
    products), gold POLICY (all policies), gold MIXED (both), and B-within policy (`probe_kind` `policy-condition`,
    `policy-region` or `policy-kind`). On test, at the points chosen for 3′ and for 4, each slice gets its requests,
    hit rate with Wilson interval, and a′ (read as above). A slice **holds δ** by the same rule as a point. The
    partition is credited **only on the gold POLICY slice**: 4 beats 3′ there when both hold δ and 4's hit-rate
    interval lies wholly above 3′'s, or "4 holds δ where 3′ cannot" when only 4 holds it. Otherwise the partition's
    effect is a null. The B-within policy slice is printed beside it, with its interval, and decides nothing. The gold
    SPEC slice is expected to be close for 3′ and 4 (both search inside the product); it is printed, not read.
- **Entry 12 — 6.1-c:** the MIXED band is [0.20, 0.60), an on/off arm, not swept (ADR-016, unchanged).
- **Entry 13 — 6.1-d:** θ is not swept; it is logged as a counterfactual (ADR-019, unchanged).
- **Entry 14 — the reading rules of the three looks:**
  - **2b** (the 12 Nov report, block C1): refused − passed ≥ +15 points on both metrics → the gate filters; ≤ +5
    points on both → it does not; otherwise, or if the two metrics disagree, not decided.
  - **2c** (the report): "a gap is expected" when, at a majority of τ values, configuration 3's share of hits that
    are not "same product, same cluster" is at least 5 points above configuration 4's (gate off), or configuration
    4 has at least 10 more "same product, same cluster" hits. Otherwise "a null is expected". It only fills the
    expected-outcome line.
  - **The gate-on run:** the same reading as 2b, on its own refusals.
  - **For every look:** none changes Entries 9–14. A change needs a new dated entry with its reason.

### 3.4 The code (Python, `experiments/` only; no Go, no `rag/`)

- **`experiments/scripts/point_metrics.py`** (new). `point(run_dir: Path, floor: dict) -> dict` reads
  `manifest.yaml`, `raw/requests.jsonl` and `judge/records.jsonl`. It returns the arms and τ, the requests, hits by
  tier, a′ (k′, |E|, n, judged, Wilson, corrected, interval, consistent), absolute M08 (the same fields), M20, the
  layers, `UNPARSED` and `rates_reportable`. With `workload: Path | None`, it also returns `slices`: the same
  fields for each slice of Entry 11, joining each record to one workload query by `(query_raw, product_id)` and
  stopping on a record that matches none. `paired_b(run_dir, config1_dir) -> dict` gives b. `main` prints JSON
  and writes nothing into `experiments/results/`. The floor is read from the cost run's `ablation/floor.json`, the
  file ADR-026 names.
- **`experiments/scripts/select_point.py`** (new). `eligible(point) -> str | None` returns why a point is refused.
  `select(points, delta=0.05, allowed_arms=None) -> dict` is pure and follows Entry 11.
  `h1_verdict(points) -> str` returns `adopt`, `keep` or `open`. `vs_3prime(slice4: dict, slice3p: dict) -> str`
  returns `beats`, `holds where 3′ cannot` or `null` by Entry 11's slice rule. `main` reads `RUNS="…"`, calls
  `point` for each, and prints the choice, the frontier and the slice readings.
- **Makefile:** `point-metrics RUN_ID=…`, `select-point RUNS="…"`.
- **Tests (new):** `experiments/tests/test_point_metrics.py` and `test_select_point.py`.
- **The looks' scripts** (`export_sanity.py`, `score_sanity.py`, `replay_sim.py`) are copied unchanged from the 12
  Nov report's Appendix A into `evidence/`. They are read-only on their inputs.

### 3.5 The looks

- **2b.** `export_sanity.py` writes the 503 rows from the cost run. Then: unload the generator, check pressure,
  `make judge-sanity FILE=…` (exit 1 only means some rows are `INCORRECT`; the log is what counts), and
  `score_sanity.py`. C0 must give 94 of 94; otherwise stop.
- **2c.** Run `replay_sim.py` T1/T2 on `2026-11-14T01-43-29_cfg4_scope-off`, today's served rule. If it does not
  reproduce 606 of 606, fall back to the cost run (622 of 622) and say so in the entry. Then run `--gap`.
- **The gate-on run.** `make cache-reset`; pressure check;
  `RUN_ID=<now>_cfg4_gate-on-explore CONFIG_ID=4 MUTATION=off SUPPORT_GATE=on LANE_SIGMA_HI=0.20 REUSE_TAU=0.85 CACHE_CAPACITY=156 SCOPE_ARM=off make dev`;
  `make replay SPLIT=validation`; `make run-manifest`, `make run-manifest-check`, `make judge`. Then the 2b steps on
  its own SUPPORT refusals, and `point_metrics` beside the arm-off run.

### 3.6 Failure modes, silent ones first

1. **The objective's code says one thing and Entry 11 another.** A different point is chosen with no error.
   *Caught by* condition 4 (each clause of Entry 11 is a test) and the sha256 in Entry 11.
2. **a′ joins a hit to the wrong entry** (by `entry_id` when a later MISS rewrote it, or not at all for Tier 1). A
   plausible wrong rate. *Caught by* condition 5 (fixture with a Tier-1 hit and a rewritten entry; 22 / 80 / 94 on
   the cost run) and 6 (the counts equal `judge/summary.json` and `make scope-trial`).
3. **The correction runs on the wrong base** (all hits, not `E`, or scaled twice). Off by a factor. *Caught by*
   condition 5 (goldens 0.1507 and 0.1971).
4. **A look bends an entry.** *Caught by* condition 10 (the hash of Entries 9–14).
5. **An exploratory run or a test run enters the selection.** *Caught by* condition 4 (`-explore` and non-validation
   runs refused).
6. **The gate-on run differs from the arm-off run in more than the gate.** The comparison is confounded. *Caught by*
   condition 9 (every setting of the two manifests compared).
7. **2b's judge path differs from `make judge`'s.** The counterfactual verdicts mean something else. *Caught by*
   condition 7 (C0 94 of 94).
8. **`replay_sim` replays a different history.** The 2c reading describes no real run. *Caught by* condition 8.
9. **`UNPARSED` counted as wrong, or dropped from one side only.** *Caught by* condition 5.
10. **A record joins to the wrong workload query, or falls out of every slice.** The slice rates are plausible and
    wrong, and the partition's reading with them. *Caught by* condition 11 (606 of 606 joined; slice sizes 431, 142,
    33, 52 against the workload).
11. **The slice rule's code reads differently from Entry 11.** *Caught by* condition 4 (one case per outcome).
12. **`h1_verdict` misreads ADR-033's rule.** The objective then chooses among the wrong arms, and a different point
    is chosen with no error. *Caught by* condition 4 (one case per verdict, and the disagreeing-metrics case).
13. **`paired_b` pairs the wrong requests** (not by `qa_id`, or drops unpaired ones silently). A plausible wrong
    cross-check beside the headline. *Caught by* condition 5 (the two-run fixture).

### 3.7 Edge cases

- An entry's MISS is `UNPARSED`: the hit is in `E` (conservative), and the count is printed.
- A point with no judged hits: no rate, so it does not hold δ, and the frontier shows it.
- Every point of a configuration fails `rates_reportable`: the configuration has no eligible point, said as such.
- Configuration 2 has only Tier-1 hits and no τ: one point, read by the same rules.
- `judge-sanity` exits 1 because some rows are `INCORRECT`: expected; the plan reads the log, not the exit code.

### 3.8 Unknowns

- **Judge errors may correlate between a hit and its entry** (same answer, near-same question). Then `k′/|E|` sits
  below `FA`, and the correction over-subtracts or comes back `consistent: false`. Entry 11's fallback covers the
  rule; the looks' counts show how often it happens.
- **Whether the new prompt changes the gate.** The gate-on look shows it at τ 0.85 only.
- **30 hours of machine time** for 6.2's validation sweep, before the static arm (6.3) and `mutation: on` (6.5).
  A step of 0.03 (7 points, about 21 hours) is the fallback; choosing it is a change to Entry 10 and needs a new
  dated entry before 6.2 starts.
- **Whether configuration 5's path at `mutation: off` equals 4's chosen arm.** Item 6.0 settles it.

### 3.9 Verification

| Condition | How |
| :--- | :--- |
| 1 | `make verify` |
| 2, 3 | read `decisions.md`, `metrics.md` and `preregistration.md`; entry times against the looks' output times |
| 4, 5 | `pytest experiments/tests/test_select_point.py experiments/tests/test_point_metrics.py` |
| 6 | `make point-metrics` on the two trial runs, against `judge/summary.json` and `make scope-trial` |
| 7 | `score_sanity.py` block C0 |
| 8 | `replay_sim.py` T1/T2 |
| 9 | `make run-manifest-check`; a field-by-field diff of the two manifests; the gateway log's last line |
| 10 | `shasum -a 256 -c` on Entries 9–14 and on §1 |
| 11 | `make point-metrics RUN_ID=2026-11-14T01-43-29_cfg4_scope-off` with the workload: the join count and slice sizes |

Rough cost: build about 1.5 days. Runs about 1.5 hours: the 2b judge pass 15 min, the gate-on replay 20 min and its
judge 15 min, its counterfactual pass 10 min; 2c needs no model.

### 3.10 Review change 1: M22, the reuse oracle (2026-11-15)

**What.** A judge-free view of each hit-or-miss decision, read against the workload's labels. It gives ρ (the share
of requests that should hit), recall, precision and the false misses by their logged cause. It is printed beside M07
and M08 at every point. `select_point` never reads it, so Entries 9–14 and the objective are unchanged. One line on
the alternative: reading should-hit from the judge's verdicts would bring back the judge's noise this view avoids.

**The oracle.** Records are sorted by `ts`, not by file order. *Served* is R4's: `cache` ∈ {`MISS`, `TIER1_HIT`,
`TIER2_HIT`}. Each served record joins to exactly one workload query by `(query_raw, product_id or "")`, the rule
`point_metrics.slice_members` uses; no match, or two, stops with an error naming the record. The key is
`(cluster_id, product_id)`. A served record **should hit** when an earlier served record has the same key, and
**should miss** otherwise. The same cluster on another product is should-miss in both lanes (ADR-024's namespaces;
conservative). A record that was not served is counted beside and never makes a later one should-hit.

**Counts**, over the run and per `query_lane` and per stratum: `n` served; `S` should-hit; `H` hits; `TP` = hits that
should hit; `FM` = should-hit MISSes, by `refusal_cause` as logged (null kept as its own value); label false hits =
hits that should miss, split into same product (another cluster) and another product. ρ = `S/n`, h = `H/n`, recall =
`TP/S`, precision = `TP/H`, each with Wilson on its own `k` and `n`; a rate with `n` = 0 is null. One check line:
`H − S`, since h > ρ is reachable only through label false hits.

**Limits, printed in M22's entry.** The clusters were built (ADR-013), so the labels are a proxy: a label false hit
can be judged right (two clusters can ask one thing). It says nothing about whether an answer is right; that is M08.

**Files.**
- `experiments/scripts/reuse_oracle.py` (new): `oracle(run_dir: Path, workload: Path) -> dict`; `main(argv)` with
  `--run-id` and `--workload`, both required; prints JSON; writes nothing under `experiments/results/`.
- `experiments/tests/test_reuse_oracle.py` (new), on fixture runs in `tmp_path`: the first record of a key is
  should-miss and the second should-hit; the same cluster on another product is should-miss; an earlier record that
  was not served seeds nothing; `ts` order wins over file order; the counts, rates and Wilson bounds; `FM` by cause,
  null included; the label false-hit split; the join stops on no match and on two matches; the as-run golden on
  `2026-11-14T01-43-29_cfg4_scope-off` (skipped only when its `raw/` is absent).
- `Makefile`: `reuse-oracle` (`RUN_ID`, `WORKLOAD`, both required; usage check like `point-metrics`'); `.PHONY`.
- `docs/contracts/metrics.md` → `counting-v3` (2026-11-15): adds M22 in the six parts, changes nothing else, so a v2
  count is a v3 count. The intro's metric count is updated.
- `docs/preregistration.md` Entry 18, after the code is final: M22 by reference to `metrics.md`, the sha256 of
  `reuse_oracle.py`, "printed beside M07 and M08 at every point, never read by the objective; changes none of Entries
  9–14". Before item 6.2 starts.

**Golden values** (the main session's own count, separate code, 2026-11-15, `citable: no`): the arm-off run
`2026-11-14T01-43-29_cfg4_scope-off` gives `n` 606, `S` 232, `H` 180, `TP` 147, `FM` 85, label false hits 33. The
gate-on run `2026-11-15T01-25-39_cfg4_gate-on-explore` gives 606, 232, 96, 76, 156, 20.

**Failure modes, silent first.**
1. File order instead of `ts`: a concurrent load run gets another should-hit set. *Caught by* the order test.
2. An unserved record seeds should-hit, or another product counts as should-hit: ρ and recall inflate. *Caught by*
   their tests and the goldens.
3. A wrong join: plausible wrong counts. *Caught by* the join tests and both goldens.
4. Entry 18 bends Entries 9–14, or a pinned file changes. *Caught by* Phase 8's last step: condition 10 again, and
   the Entry 9 and Entry 11 sha256 values against the files.

## 4. Findings

**Re-check, 2026-11-15 (main session).** `make verify` exit 0 (109 rag, 1,462 experiments tests; no FAIL, no
SKIPPED). Done conditions 2–11 re-run or re-read: all pass, and every `E/point-*.json` reproduces byte for byte.

**Readings the executor chose where Entry 11 was silent.** They live in the `h1_verdict` / `select` docstrings, so
Entry 11's sha256 pins them. A change needs a new dated entry. Recommendation: confirm all eight as they are.

1. "The hits" = Tier-1 + Tier-2 hits. The gate acts on Tier 2 only, so the gap between arms is the same either way.
2. "Majority" = more than half of the τ values where both arms have an eligible point.
3. "Within 5 points" is one-sided (gate off not higher by more than 5), as the H1 claim reads.
4. "Judged rate" = judged a′ and judged absolute M08 (ADR-033 reads both).
5. Adopt on one metric, keep on the other → `open`. Conservative: `open` removes no arm.
6. A τ with no rate counts as neither within nor lower.
7. A tie left after τ and rate falls to `run_id` (deterministic).
8. A point with n > 0 but |E| = 0 has no a′ rate and does not hold δ. Conservative.

**Other notes.**
- Newcombe method 10 (`paired_b`) was written from memory. Checked by the main session against StatsDirect's worked
  example (20 / 12 / 2 / 16, N 50): 0.056156 to 0.329207 published, [0.0562, 0.3292] computed, φ 0.455.
- 3 and 3′ share a record label until item 6.0 builds 3′ (ADR-034). `select_point` reads 3′ as `"3p"` until then.
- The arm-off run ran on uncommitted code at `1a9d7a0` that became `4c1affe` (14 Nov 12:31). The gate-on run is
  `4c1affe`, clean. The generator prompt hash and every compared setting are equal (`E/manifest-compare.txt`).
- 2c fell back to the cost run (622 of 622): the 12 Nov `replay_sim.py` predates ADR-024, so it replays 462 of 606
  on today's rule. Entry 16 says so.
- The gate-on run has no `archive.sha256` (ADR-027); the plan did not include `make raw-archive`.

**Review change 1, re-check (2026-11-15, main session).** `test_reuse_oracle.py` 23 passed; both oracle outputs
reproduce byte for byte and equal §3.10's goldens; Entries 9–14, §1, `point_metrics.py` and `select_point.py` hashes
unchanged; Entry 18 carries `reuse_oracle.py`'s sha256 (`a41616a6…`). Readings the executor chose where §3.10 was
silent (pinned by Entry 18; recommendation: confirm): a label false hit's entry is found by R7's rule (the MISS with
its `entry_id`, the leader when coalesced), and one with no MISS in the run stops; `ts` is parsed as a time; lane is
the logged `query_lane`, null kept; M22 names no `mutation` filter.
