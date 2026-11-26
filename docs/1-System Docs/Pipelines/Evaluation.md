# The evaluation pipeline — how a run becomes a number and a figure

**For:** the author, as a blueprint for D10 (Ch. 5) and for the supervisor. **Describes:** the pipeline as built at
the close of Phase 5 (2026-11-12), checked at commit `4c1affe` (14 Nov 2026, Phase 6 open). **About the numbers:**
none here; this doc is about the **path** every number takes. The judge, its error and the correction have their
own file: [`Judge and noise floor.md`](Judge%20and%20noise%20floor.md).

**The message, in one sentence:** *every number in Chapter 6 comes from write-once raw logs through one checked
path; choices are made on the validation split, results are reported on the test split, and every false hit is
judged offline by a model whose own error is measured and removed.*

---

## 1. The pipeline (the blueprint for D10)

```mermaid
flowchart TD
    PR["① pre-register, BEFORE the run<br/>preregistration.md: dated, hashed entries<br/>(judge, references, ablation, δ, trial rules)"]
    ID["② run identity<br/>(config_id, mutation, support_gate, mixed_lane, scope_arm)<br/>+ split + τ + capacity round(0.25 K)"]
    PF["③ preflight<br/>make ollama-env (after reboot) · green pressure · make env-check<br/>make corpus-index-check · make cache-reset (rule 11)"]
    RUN["④ the run<br/>RUN_ID=… make dev · make replay (judged runs)<br/>or k6 (rate sweeps) · Ctrl-C ends it"]
    RAW[("⑤ raw/ — write-once<br/>requests.jsonl (one record per request)<br/>answers/{sha256}.txt")]
    MAN{"⑥ make run-manifest · run-manifest-check<br/>admissible? rules 6, 10, 12 and I9"}
    J["⑦ make judge (generator unloaded)<br/>reference from gold documents · judge-v1<br/>verdict + error layer per record"]
    FL["noise floor (item 5.3)<br/>FA 7/52 · MI 7/27"]
    M["⑧ metrics (metrics.md)<br/>Wilson · corrected rate · holds δ?<br/>validation → choose · test → report"]
    AR["⑨ make raw-archive<br/>tar outside the repo + archive.sha256 (tracked)"]
    F["⑩ make figures<br/>after raw-check, from tracked files only"]
    C6(["Chapter 6"])
    SW["the sweep's objective and grid<br/>(item 6.1, not yet written)"]

    PR --> ID --> PF --> RUN --> RAW --> MAN
    MAN -- "admissible" --> J
    MAN -- "not admissible: a new run_id" --> ID
    J --> M
    FL --> M
    SW -.-> M
    J --> AR --> F --> C6
    M --> C6

    classDef built fill:#ffffff,stroke:#333333,color:#111111
    classDef todo fill:#f2f2f2,stroke:#999999,color:#555555,stroke-dasharray: 5 5
    class PR,ID,PF,RUN,RAW,MAN,J,FL,M,AR,F built
    class SW todo
```

Every solid box is built and has run at least once. The dashed box is item 6.1's: the τ grid, the objective that
picks an operating point, and the headline metric, all written before the sweep.

## 2. Step by step

**① Pre-register.** Before a run whose numbers matter, every choice that could bend a result is written in
`docs/preregistration.md`, dated, and never edited after (a change is a new dated entry with its reason). Today it
holds Entries 1–8: the frozen judge and its hash, the reference set and its hash, the labelling ablation's draw and
rules, δ and the noise floor, and the 6.0a trial's threshold and adoption rule. Four names are reserved and still
empty: `6.1-a` (the τ grid), `6.1-b` (the selection objective), `6.1-c` (the MIXED band) and `6.1-d` (θ). Writing the
method before the data is what stops a threshold being tuned to make a headline work.

**② The run identity.** A run is named by **`(config_id, mutation)`** and its arms (`support_gate`, `mixed_lane`,
`scope_arm`), all written into every record. It also fixes the **split** (validation or test), τ, and the **cache
capacity**, `round(0.25 × K)` of that split's file: 346 or 344 on `v2` (156 or 163 on `v1`).

| Config | What is served | Arms |
| :---: | :--- | :--- |
| 1 | no cache: every request generates | — |
| 2 | Tier 1 only | — |
| 3 | similarity alone: nearest entry overall, k = 1, and τ (GPTCache's rule; ADR-019) | — |
| 4 | the served rule: similarity ∧ namespace ∧ support | gate off / MIXED off · gate on / MIXED off · gate on / MIXED on (ADR-016) |
| 5 | the full system: configuration 4 plus invalidation | gate on, MIXED on (ADR-016; item 6.1 proposes the arm chosen for 4) |

Each is run at `mutation: off` and, for RQ3, at `mutation: on` (the update set applied during the run).
⚠️ **Today `CONFIG_ID` only labels the record**; item 6.0 builds the switch that makes each configuration run its own
path. Every run so far is configuration 4.

**③ Preflight.** `make ollama-env` after every reboot (it turns off the model runner's prompt cache, ADR-017); the
memory pressure must be green before every model load; `make env-check` reads the live runner (one slot, context
8192, Ollama's version, the weights); `make corpus-index-check` confirms Redis holds `v1`; `make cache-reset` empties
`t1:`, `t2:`, `lru:`, `dep:` and `entry:`, so a run starts on a cache it writes itself (rule 11).

**④ The run.** The gateway starts with a fresh `RUN_ID` (`RUN_ID=… make dev`, with every arm set explicitly). Two ways
to send questions:
- **A judged run** (Phases 5 and 6): `make replay SPLIT=validation` sends **every question once**, one at a time, in a
  seeded order, so two runs see the same sequence. It skips the 16 validation questions with no `product_id`, so it
  sends 606 ([`Workload.md`](Workload.md) ⑦′). It checks the pressure every 50 requests and stops at red.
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
`make run-manifest-check` then checks every field. A run is **admissible** only if all four hold:
- **rule 6:** the gateway's log ends with `gateway: run ended cleanly` and has none of the three warning lines (a lost
  record, a request still in flight, an incomplete dependency map). A killed gateway prints neither, so both checks
  are needed.
- **rule 10:** no Tier-2 candidate was `NOT_SCORED` (an evidence text was missing).
- **rule 12:** no Tier-2 search failed (for example, `idx:cache` vanished during the run).
- **I9:** the cold start: every hit's entry was written in this run.

`make judge` refuses a run with `admissible: false`. **A wrong run is never edited: it gets a new `run_id`.** §H also
defines invariants I1–I15 over a finished log (for example "cause `NONE` ⇔ `TIER2_HIT`", "a fallback answer is a MISS
that wrote nothing"); only rules 6, 10, 12 and I9 are checked by a script today.

*The protocol caught its own error once.* Commit `29da622` renamed the gateway's shutdown line, and rule 6 kept looking
for the old text, so every run after it read as inadmissible. The 6.0a trial found it at its first manifest, fixed it
(the gateway now prints a dedicated end line; tests pin both sides), and repeated the run under a new `run_id`.

**⑦ Judge, offline.** `make judge RUN_ID=…` labels every served answer `CORRECT`, `INCORRECT` or `UNPARSED`, against a
reference written from the question's **gold** documents, with the generator unloaded. A wrong hit is a **false hit**,
and every wrong record gets one **error layer** (retrieval, generation, inherited, reuse). How the reference, the
judge, the verdict key and the layers work, and how far the judge can be trusted, is in
[`Judge and noise floor.md`](Judge%20and%20noise%20floor.md).

**⑧ Metrics.** `docs/contracts/metrics.md` (`counting-v1`, dated 1 Nov 2026, written before the first verdict) defines
M01–M21: each metric's claim, formula, filter, denominator and interval. [`Metrics explained.md`](Metrics%20explained.md)
says the same in plain words, with how capacity is measured in Phase 7. The rules that bind them:
- one run is one cell, never pooled; only an admissible run counts;
- **validation** chooses (τ, the arm, the operating point), **test** reports, once;
- every judged rate gets a **Wilson interval**; the false-hit rate (M08) also gets a **corrected rate** and a box
  interval, and a point **holds δ** when the corrected rate is ≤ 5 % (ADR-026);
- M08 is always printed with M20 (the miss path's own error) and the layer counts beside it.

**⑨ Archive.** `make raw-archive RUN_ID=…` writes `raw/` and `judge/` into one tar **outside** the repository
(`~/thesis-raw-archive/`, never pushed) and a hash list `archive.sha256` (tracked, paths and hashes only). `make
raw-check` proves the files are unchanged; `make raw-restore` puts them back (ADR-027).

**⑩ Figures.** `make figures` first checks every run against its `archive.sha256`, then draws each registered figure
from the run's **tracked** files only. Today two figures exist: F10 (judge agreement by overlap bucket, from
`ablation/scores.json`) and F16 (the noise-floor correction, from `ablation/floor.json`). `make figures-clean-check`
shows that a clean checkout plus the archive draws byte-identical figures. A figure is never drawn by hand.

## 3. What exists today (14 Nov 2026)

| Step | State | Owner |
| :--- | :--- | :--- |
| run labels in every record (`config_id`, `mutation`, the three arms) | ✅ built | — |
| configuration selection (`CONFIG_ID` changes the path) and the static-cache arm | ⬜ labels only | items 6.0, 6.3 |
| preflight targets, `make replay`, the clean end line | ✅ built | — |
| k6 scenario and μ_hit probe | ✅ built, not yet run for a result | items 7.1, 7.2 |
| `raw/` log and answer store, write-once | ✅ built | — |
| manifest and admissibility (rules 6, 10, 12, I9) | ✅ built (item 5.1) | — |
| a script for the other invariants of §H | ⬜ defined, not scripted | — |
| metric definitions (`metrics.md`, `counting-v1`; a′ in `counting-v2`, M22 in `counting-v3`) | ✅ built (items 5.1, 6.1) | — |
| judge, references, verdict key, layers | ✅ built (item 5.1, ADR-022, ADR-023) | — |
| labelling ablation, noise floor, δ final | ✅ built (items 5.2, 5.3, ADR-026) | — |
| raw archive and figure generators | ✅ built (item 5.4, ADR-027) | — |
| the sweep's grid, objective and headline metric | ✅ pre-registered (item 6.1, ADR-032 to ADR-034, Entries 9–14; `point_metrics.py`, `select_point.py`) | — |
| configuration paths (`CONFIG_ID` chooses the path) | ✅ built (item 6.0, ADR-036) | — |
| the sweep driver, the green-pressure rule, the test-split reader | ⬜ planned | item 6.2 (current task) |
| references for `mutation: on` (the staleness rate) | ⬜ | item 6.5 |

## 4. Which runs feed which result

```mermaid
flowchart LR
    subgraph P6["Phase 6 — Headline B (reuse safety) and RQ3"]
        B1["configs 3 and 4 (three arms), mutation off<br/>τ swept on validation, chosen points once on test<br/>+ configs 1, 2 · static-cache control"] --> HB(["hit rate vs false-hit rate frontier at δ<br/>+ strata + RQ2a residual + M15"])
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
- **Mark only item 6.1's box as not built** (dashed grey, `figures.md` §0.2); redraw it solid when 6.1 closes.
- **The second figure (§4)** is optional; it is the one to show the supervisor when the question is "which run answers
  which RQ?".
- **File:** `d10-evaluation-pipeline`.

## 7. Sources

`docs/contracts/interfaces.md` §H (the record, run rules, invariants I1–I15) and §I (manifest, references, judge,
ablation, floor, archive); `docs/contracts/metrics.md`; `docs/preregistration.md`; `docs/super-plan.md` Phases 5–7;
ADR-001, ADR-005, ADR-010, ADR-016, ADR-019, ADR-022, ADR-023, ADR-026, ADR-027; `experiments/scripts/replay.py`,
`run_manifest.py`, `judge.py`, `raw_archive.py`, `make_figures.py`; [`runs-and-judge.md`](../Codebase/experiments/runs-and-judge.md),
[`telemetry.md`](../Codebase/gateway/telemetry.md), [`cmd-gateway.md`](../Codebase/gateway/cmd-gateway.md).
