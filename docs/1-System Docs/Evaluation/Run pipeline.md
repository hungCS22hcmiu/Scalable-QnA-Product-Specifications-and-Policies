# The run pipeline — how a run becomes a number and a figure

> **Tóm tắt (VN).** Trang này là đường đi của **một run**: đăng ký trước → định danh run → kiểm tra máy → chạy
> (replay hoặc k6) → log `raw/` ghi một lần → manifest và điều kiện hợp lệ (có thêm luật green) → judge → metric →
> lưu trữ → hình. Từ item 6.2, `make sweep` chạy cả chuỗi này cho từng cell. Thứ tự giữa các run (chọn điểm, test,
> hand audit) nằm ở [`Protocol timeline.md`](Protocol%20timeline.md).

**For:** the author, as a blueprint for D10 (Ch. 5) and for the supervisor. **Describes:** the pipeline as built on
30 Nov 2026: Phase 5's tools, item 6.0's configuration paths, item 6.2's sweep driver and green rule (Phases 1–3,
committed), and ADR-039's two labelling steps (planned, item 6.2 Phase 11). **About the numbers:** none here; this doc
is about the **path** every number takes. The order between runs is in [`Protocol timeline.md`](Protocol%20timeline.md);
the judge, its error and the correction are in [`Judge and noise floor.md`](Judge%20and%20noise%20floor.md).

**The message, in one sentence:** *every number in Chapter 6 comes from write-once raw logs through one checked
path; choices are made on the validation split, results are reported on the test split, and every false hit is
judged offline by a model whose own error is measured and removed.*

---

## 1. The pipeline (the blueprint for D10)

```mermaid
flowchart TD
    PR["① pre-register, BEFORE the run<br/>preregistration.md: dated, hashed entries<br/>(judge, references, δ, grid, objective, green rule)"]
    ID["② run identity<br/>(config_id, mutation, support_gate, mixed_lane, scope_arm)<br/>+ split + τ + capacity round(0.25 K)"]
    PF["③ preflight<br/>make ollama-env (after reboot) · green pressure · make env-check<br/>make corpus-index-check · make cache-reset (rule 11)"]
    RUN["④ the run<br/>make sweep: one cell = gateway + replay<br/>+ pressure every 15 s · or k6 (Phase 7)"]
    RAW[("⑤ raw/ — write-once<br/>requests.jsonl (one record per request)<br/>answers/{sha256}.txt")]
    MAN{"⑥ make run-manifest · run-manifest-check<br/>admissible? rules 6, 10, 12, I9 and green"}
    J["⑦ make judge (generator unloaded)<br/>reference from gold documents · judge-v1<br/>verdict + error layer per record"]
    FL["noise floor<br/>v1: FA 7/52 · MI 7/27 (item 5.3)<br/>v2: 150 hand labels (ADR-039 A)"]
    M["⑧ metrics (metrics.md)<br/>a′ · Wilson · corrected rate · holds δ?<br/>validation → choose · test → report"]
    HA["hand audit of the two headline points<br/>600 hand labels (ADR-039 B)"]
    AR["⑨ make raw-archive<br/>tar outside the repo + archive.sha256 (tracked)"]
    F["⑩ make figures<br/>after raw-check, from tracked files only"]
    C6(["Chapter 6"])
    SW["the grid, H1 and the objective<br/>(Entries 10 and 11)"]

    PR --> ID --> PF --> RUN --> RAW --> MAN
    MAN -- "admissible" --> J
    MAN -- "not admissible: a new run_id" --> ID
    J --> M
    FL --> M
    SW --> M
    HA -.->|"beside"| C6
    J --> AR --> F --> C6
    M --> C6

    classDef built fill:#ffffff,stroke:#333333,color:#111111
    classDef todo fill:#f2f2f2,stroke:#999999,color:#555555,stroke-dasharray: 5 5
    class PR,ID,PF,RUN,RAW,MAN,J,FL,M,AR,F,SW built
    class HA todo
```

Every solid box is built. The floor box holds both floors: the `v1` floor is measured; the `v2` floor's tools are
planned with the hand audit (the dashed box), in item 6.2's Phase 11, and both are labelled by the author.

## 2. Step by step

**① Pre-register.** Before a run whose numbers matter, every choice that could bend a result is written in
`docs/preregistration.md`, dated, and never edited after (a change is a new dated entry with its reason). Today it
holds Entries 1–20: the frozen judge and the references with their hashes, the labelling ablation, δ and the noise
floor, the 6.0a trial, and item 6.1's rules: a′ (Entry 9), the τ grid and the 52 cells (Entry 10), H1, the objective
and the slice reading (Entry 11), the MIXED band (Entry 12), θ not swept (Entry 13), the reuse oracle M22 (Entry 18),
the `v2` corpus (Entry 19) and the `3p` label (Entry 20). One more entry comes **before the first cell**: the green
rule, the cell file's hash, and ADR-039's two labelling steps. Writing the method before the data is what stops a
threshold being tuned to make a headline work.

**② The run identity.** A run is named by **`(config_id, mutation)`** and its arms (`support_gate`, `mixed_lane`,
`scope_arm`), all written into every record. It also fixes the **split** (validation or test), τ, and the **cache
capacity**, `round(0.25 × K)` of that split's file: 346 or 344 on `v2` (156 or 163 on `v1`). A planned run is a
**cell** (configuration, arms, τ); item 6.2's cell file lists the 52 of validation.

| Config | What is served | Arms |
| :---: | :--- | :--- |
| 1 | no cache: every request generates | — |
| 2 | Tier 1 only | — |
| 3 | similarity alone: nearest entry over the whole cache, k = 1, and τ (GPTCache's rule; ADR-019) | — |
| 3′ | similarity alone, searched only among the product's own entries (ADR-034) | — |
| 4 | the served rule: similarity ∧ namespace ∧ support | gate off / MIXED off · gate on / MIXED off · gate on / MIXED on (ADR-016) |
| 5 | the full system: configuration 4's chosen arm plus invalidation (ADR-033) | the arm H1 and the objective choose |

Each is run at `mutation: off` and, for RQ3, at `mutation: on` (the update set applied during the run). `CONFIG_ID`
chooses the served path (item 6.0, ADR-036), and every record says which path served it. At `mutation: off`,
configuration 5 gives the same records as 4, so it is not a cell of its own in item 6.2.

**③ Preflight.** `make ollama-env` after every reboot (it turns off the model runner's prompt cache, ADR-017); the
memory pressure must be green before every model load; `make env-check` reads the live runner (one slot, context
8192, Ollama's version, the weights); `make corpus-index-check` confirms Redis holds `v2`; `make demo-edits-check`
confirms no demo edit is left in the corpus; `make cache-reset` empties
`t1:`, `t2:`, `lru:`, `dep:` and `entry:`, so a run starts on a cache it writes itself (rule 11).

**④ The run.** The gateway starts with a fresh `RUN_ID` and every arm set explicitly. Two ways to send questions:
- **A judged run** (Phases 5 and 6): `make replay` sends **every question of the split once**, one at a time, in a
  seeded order, so two runs see the same sequence: 1,385 on `v2` validation, 1,374 on test (on `v1` it skipped the 16
  validation questions with no `product_id`; [`Workload.md`](../Pipelines/Workload.md) ⑦′). It stops at red pressure.
  Since item 6.2, **`make sweep`** runs one cell end to end: `cache-reset`, the gateway with the cell's settings, the
  replay, a clean stop, `run-manifest`, the generator unloaded, `judge`, `point-metrics`. Beside the replay it samples
  the pressure every 15 seconds into `pressure.jsonl`. It can stop and resume, and it never edits a run.
- **A rate sweep** (Phase 7): k6 (`ask.js`) sends a Zipf stream at a set rate. The load generator shares the machine
  (ADR-001), so goodput is a **lower bound** and the shed rate an **upper bound**.

The run ends with Ctrl-C. The gateway stops taking requests, waits up to 60 s for the ones in flight, closes the
dependency map and the log, judges its own counters, and prints **`gateway: run ended cleanly`** as its last line
only if nothing was lost ([`cmd-gateway.md`](../Codebase/gateway/cmd-gateway.md)).

**⑤ `raw/`, write-once.** One JSON line per request (`interfaces.md` §H: the outcome, similarity, refusal cause,
support values, namespace, retrieved chunks, timings, permit wait, epoch, `answer_sha256`, the arms, …) and the text
of every served answer, written **before** the line that names it. A reused `RUN_ID` makes the gateway refuse to
start. `raw/` is gitignored (it holds PQA text) and archived (⑨).

**⑥ The manifest, and is the run admissible?** After the gateway stops, `make run-manifest RUN_ID=… GATEWAY_LOG=…
SPLIT=…` writes `manifest.yaml` once: the git SHA, the arms (read from the records, never from the environment), the
live envelope, the corpus digest, the workload file and its hash, `K` and the capacity, τ, the retrieval version, the
generator's six fields (its prompt's hash included), the record counts, and the admissibility block.
`make run-manifest-check` then checks every field. A run is **admissible** only if all five hold:
- **rule 6:** the gateway's log ends with `gateway: run ended cleanly` and has none of the three warning lines (a lost
  record, a request still in flight, an incomplete dependency map). A killed gateway prints neither, so both checks
  are needed.
- **rule 10:** no Tier-2 candidate was `NOT_SCORED` (an evidence text was missing).
- **rule 12:** no Tier-2 search failed (for example, `idx:cache` vanished during the run).
- **I9:** the cold start: every hit's entry was written in this run.
- **green** (manifest version 2, `interfaces.md` v0.40): the pressure samples cover the gateway's whole run and every
  one is 1. A run that is not green is repeated once under a new `run_id`. The judge's own readings are recorded in
  `judge/summary.json` and stop only at red, because the judge's verdicts do not depend on load (item 6.2, §3 D1).

`make judge` refuses a run with `admissible: false`. **A wrong run is never edited: it gets a new `run_id`.** §H also
defines invariants I1–I15 over a finished log (for example "cause `NONE` ⇔ `TIER2_HIT`", "a fallback answer is a MISS
that wrote nothing"); only rules 6, 10, 12, I9 and green are checked by a script today.

*The protocol caught its own error once.* Commit `29da622` renamed the gateway's shutdown line, and rule 6 kept looking
for the old text, so every run after it read as inadmissible. The 6.0a trial found it at its first manifest, fixed it
(the gateway now prints a dedicated end line; tests pin both sides), and repeated the run under a new `run_id`.

**⑦ Judge, offline.** `make judge RUN_ID=…` labels every served answer `CORRECT`, `INCORRECT` or `UNPARSED`, against a
reference written from the question's **gold** documents, with the generator unloaded. A wrong hit is a **false hit**,
and every wrong record gets one **error layer** (retrieval, generation, inherited, reuse). How the reference, the
judge, the verdict key and the layers work, and how far the judge can be trusted, is in
[`Judge and noise floor.md`](Judge%20and%20noise%20floor.md).

**⑧ Metrics.** `docs/contracts/metrics.md` (`counting-v3`; first written 1 Nov 2026, before the first verdict) defines
M01–M22: each metric's claim, formula, filter, denominator and interval. `make point-metrics` gives one run's point. [`Metrics explained.md`](Metrics%20explained.md)
says the same in plain words, with how capacity is measured in Phase 7. The rules that bind them:
- one run is one cell, never pooled; only an admissible run counts;
- **validation** chooses (τ, the arm, the operating point), **test** reports, once;
- every judged rate gets a **Wilson interval**; the headline false-hit rate is **a′**, the error the cache adds
  (ADR-032), with a **corrected rate** and a box interval; a point **holds δ** when the corrected a′ is ≤ 5 % (ADR-026);
- every `v2` point is corrected with the **`v2` floor** (ADR-039 Part A), passed to the scripts with `FLOOR=`;
- a′ is always printed with absolute M08, M20 (the miss path's own error), the layer counts and M22 beside it;
- the two headline points on test also get **a′ by hand** (ADR-039 Part B), printed beside, never replacing the
  registered reading.

**⑨ Archive.** `make raw-archive RUN_ID=…` writes `raw/` and `judge/` into one tar **outside** the repository
(`~/thesis-raw-archive/`, never pushed) and a hash list `archive.sha256` (tracked, paths and hashes only). `make
raw-check` proves the files are unchanged; `make raw-restore` puts them back (ADR-027).

**⑩ Figures.** `make figures` first checks every run against its `archive.sha256`, then draws each registered figure
from the run's **tracked** files only. Today two figures exist: F10 (judge agreement by overlap bucket, from
`ablation/scores.json`) and F16 (the noise-floor correction, from `ablation/floor.json`). `make figures-clean-check`
shows that a clean checkout plus the archive draws byte-identical figures. A figure is never drawn by hand.

## 3. What exists today (checked 30 Nov 2026)

| Step | State | Owner |
| :--- | :--- | :--- |
| run labels in every record (`config_id`, `mutation`, the three arms) | ✅ built | — |
| configuration paths (`CONFIG_ID` chooses the path, 3′ included) | ✅ built (item 6.0, ADR-036) | — |
| the static-cache arm (`CACHE_WRITES=off`) | ✅ switch built (item 6.0); its runs ⬜ | item 6.3 |
| preflight targets, `make replay`, the clean end line | ✅ built | — |
| k6 scenario and μ_hit probe | ✅ built, not yet run for a result | items 7.1, 7.2 |
| `raw/` log and answer store, write-once | ✅ built | — |
| manifest and admissibility (rules 6, 10, 12, I9) | ✅ built (item 5.1) | — |
| the green rule: pressure samples in the manifest, version 2 | ✅ built (item 6.2 Phase 1, `interfaces.md` v0.40) | — |
| a script for the other invariants of §H | ⬜ defined, not scripted | — |
| metric definitions (`metrics.md`, `counting-v1`; a′ in `counting-v2`, M22 in `counting-v3`) | ✅ built (items 5.1, 6.1) | — |
| judge, references, verdict key, layers | ✅ built (item 5.1, ADR-022, ADR-023) | — |
| labelling ablation, noise floor, δ final | ✅ built (items 5.2, 5.3, ADR-026) | — |
| raw archive and figure generators | ✅ built (item 5.4, ADR-027) | — |
| the sweep's grid, objective and headline metric | ✅ pre-registered (item 6.1, ADR-032 to ADR-034, Entries 9–14; `point_metrics.py`, `select_point.py`) | — |
| the sweep driver (`make sweep`, `sweep-status`), the test plan and the test-split reader (`make test-plan`, `headline-b`) | ✅ built and tested (item 6.2 Phases 1–3 and 10); no cell has run | item 6.2 (paused before the first cell) |
| the `v2` floor and the hand audit (ADR-039) | ⬜ planned | item 6.2 Phase 11 |
| references for `mutation: on` (the staleness rate) | ⬜ | item 6.5 |

## 4. Which runs feed which result

```mermaid
flowchart LR
    subgraph P6["Phase 6 — Headline B (reuse safety) and RQ3"]
        B1["configs 3, 3′ and 4 (three arms), mutation off<br/>τ swept on validation, chosen points once on test<br/>+ configs 1, 2 · static-cache control"] --> HB(["hit rate vs false-hit rate frontier at δ<br/>+ slices + RQ2a residual + M15 + hand audit"])
        B2["configs 3 and 5, mutation on<br/>+ swept TTL baseline"] --> R3(["RQ3: staleness, completeness, precision"])
    end
    subgraph P7["Phase 7 — Headline A (capacity)"]
        A1["configs 1 → 2 → 5, three Zipf skews<br/>governed vs ungoverned admission"] --> HA(["goodput and p99 vs offered load<br/>measured λ_max vs the model · μ_hit · promotion"])
    end
```

## 5. Rules that bind every step

- **Never tune to make a headline work.** Thresholds are swept on validation and reported on test; the result is a
  frontier, not a tuned point. A pre-registered null is a result.
- **`dev-v0` is never cited.** Functional runs and validation runs are not cited either.
- **Green pressure only** for a citable run; a yellow or red run is discarded and repeated.
- **`raw/` and the manifest are write-once**; figures regenerate from the archive, never the reverse.

## 6. Drawing notes

- **D10 is a vertical flow** with three bands: *before the run* (①–③), *the run* (④–⑥), *after the run* (⑦–⑩). Put
  the band names on the left.
- **Show the judge offline**: a dotted line between the run and the judge, labelled "generator unloaded".
- **Show the noise floor feeding the metrics**, not the judge: it corrects the count, it does not change a verdict.
- **Mark only the hand-audit box as not built** (dashed grey, `figures.md` §0.2); redraw it solid when item 6.2's
  Phase 11 closes. Draw it beside the metrics, not inside: it is reported next to the registered reading.
- **The second figure (§4)** is optional; it is the one to show the supervisor when the question is "which run answers
  which RQ?".
- **File:** `d10-evaluation-pipeline`.

## 7. Sources

`docs/contracts/interfaces.md` §H (the record, run rules, invariants I1–I15) and §I (manifest, references, judge,
ablation, floor, archive); `docs/contracts/metrics.md`; `docs/preregistration.md`; `docs/super-plan.md` Phases 5–7;
ADR-001, ADR-005, ADR-010, ADR-016, ADR-019, ADR-022, ADR-023, ADR-026, ADR-027, ADR-032 to ADR-034, ADR-036,
ADR-039; item 6.2's trail `docs/work/2026-11-18-config-sweep/`; `experiments/scripts/replay.py`, `sweep.py`,
`run_manifest.py`, `judge.py`, `point_metrics.py`, `select_point.py`, `headline_b.py`, `raw_archive.py`,
`make_figures.py`; [`runs-and-judge.md`](../Codebase/experiments/runs-and-judge.md),
[`telemetry.md`](../Codebase/gateway/telemetry.md), [`cmd-gateway.md`](../Codebase/gateway/cmd-gateway.md).
