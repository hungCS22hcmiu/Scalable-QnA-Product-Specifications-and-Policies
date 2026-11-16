# Rebuild the corpus and workload as v2

Status: opened 2026-11-15 (base commit `6b452ab`) · spec approved 2026-11-15 · design approved 2026-11-15 · plan approved 2026-11-15
Changed before `/approve` (the author, 2026-11-15): no author review of the new policy documents or of the workload
sample, as for `v1`; conditions 4 and 6 now name a Claude read, recorded as not independent.
§3 changed §1–§2 (2026-11-15): condition 5 pins each `v1` query's fields, gives B-cross reachability a corpus-maximum
fallback and scopes the real-wording share to policy A and C; condition 10 checks the reference set; §2 adds `judge.py`.
Design check failed at the first design `/approve` (2026-11-15), fixed, awaiting re-approval: failure mode 10 had no
done condition (condition 5 now times the rules commit); conditions 5 and 9 now catch modes 4 and 5 in full.
Changed in build, 2026-11-15: 9 departments (the author; conditions 3, 6); total and real-wording floor (5, delegated).
Changed in build, 2026-11-16 (the author): condition 5's B-cross, reach and real-wording lines are measured shortfalls (§4).
Super-plan item: 6.0b — Rebuild the corpus and workload as `v2`

## 1. Spec

**The change.** Build and freeze `v2`, a corpus and workload that holds `v1` unchanged (152 products, 12 policy
documents) and adds five Amazon-PQA departments of about 25 products each, with their authored policy documents,
and about 3,000 queries. Every later run uses `v2`. `v1` and its six runs stay as they are.

**Decided at opening** (the author, 2026-11-15; §3 may refine a number and says so under `Status:`):
- 10 departments. The 4 of `v1` keep 38 products each; 6 new ones take 24–26 each, about 300 in all. A probe picks the
  new ones by ADR-002's three constraints (thick in questions per product, return and warranty terms that really
  differ, a recognisable department) before any is chosen.
- The workload keeps `v1`'s 1,274 queries and their split, changed only where this spec says, and adds about 1,700
  for the new products. Its rules are `v1`'s `rules.md` (R3–R8), plus any rule §3 adds, committed before the first
  new sheet is read.
- The models, chunking (256 / 40), retrieval (FLAT, COSINE, 768, `top_k` 5, ADR-020/021), the reference writer, the
  judge and δ are `v1`'s.

**Done conditions.**
1. `make verify`: no FAIL; any SKIPPED target named. No test that existed at `6b452ab` is changed:
   `git diff --stat 6b452ab -- rag/tests experiments/tests gateway` lists new files only.
2. `v1` is untouched. `make corpus-verify` passes against `data/v1-freeze.json`. The sha256 of every file under
   `data/v1/` and `data/policies-v1/`, and of the three `data/workload-v1*.json`, equals the list in
   `evidence/v1-hashes.txt`, taken before the first step.
3. `v2 ⊇ v1`. Every `v1` document is in `data/v2/` byte for byte. Products per department: the 4 `v1` departments
   38 each, each new department 24–26, 9 departments. Each new PQA source file is pinned by size and sha256, and
   parses at a non-zero rate (item 3.1's checks).
4. Policy. Each new department has at least one return and one warranty document, written by `v1`'s writing rules
   (W1–W9). `make policy-check` passes on the `v2` policy set (G5 included, with any new condition axis declared).
   A separate Claude read of every new document is recorded in the trail, each finding fixed or answered. The author
   does not read them (the author's decision, 2026-11-15); the ADR and `data-card.md` say so.
5. The workload (`data/workload-v2.json` and its two split files) holds 2,500–3,300 queries. Every query has a
   `product_id`. It is split by cluster unit as `v1`. Every `v1` query keeps its split, question, `product_id`,
   `doc_ids`, `cluster_id`, `stratum` and `pair_of`, except the 16 re-targeted by R10 (§3). Per split: A ≥ 400,
   B-within ≥ 150, C ≥ 100, D ≥ 60, B-cross ≥ 50. At least 20 B-cross probes per split sit at cosine ≥ 0.85 with their
   partner, or, if the corpus holds fewer such pairs, every one of them (the count and the corpus maximum recorded). The
   policy-lane A and C queries worded from a real PQA question (`origin` `pqa` or `pqa-template`) are at least `v1`'s
   share, 57 / 171, over the workload (reported per split). `rules-v2.md`'s commit precedes the first `v2` sheet.
6. The read before the freeze, as `v1`'s (ADR-013). A seeded random sample of 60 `v2` queries (6 or 7 per department) is
   read by Claude against `rules.md`. The count of breaks is in the trail, and every break found is fixed or dropped
   before the freeze. It is not an independent check; the ADR and `data-card.md` say so.
7. The gate and the freeze. Two `make gate-corpus` runs on `v2` agree on every count and digest. G2, G3, G4, G5, W
   and S pass. G1 passes, or its failure is recorded in an ADR as ADR-014 did. `data/v2-freeze.json` holds the
   digests and, for each split file, `K` and `round(0.25 × K)`.
8. The live index. On `v2`, in green pressure: `make ingest`, `make docmeta`, `make corpus-index-check` and
   `make seam-check` pass.
9. References. Every query of both `v2` split files has a gold-anchored reference from the pinned writer
   (`make judge-references`, ADR-023). A `v1` query whose question and gold documents did not change keeps its `v1`
   reference byte for byte, and no other query carries a `v1` reference. `make judge-gold-check` passes.
10. One exploratory end-to-end run on the `v2` validation split (configuration 4, gate off, MIXED off, τ 0.85,
    `RUN_ID` ending `-explore`, pressure 1 or 2, `citable: no`). `make run-manifest-check` passes, and the manifest
    names `v2` and its digest. `make judge` writes `judge/`, and its `reference_set_sha256` is the `v2` set's.
    `make point-metrics` names the run's split `validation`, and `make reuse-oracle` reads it.
11. The pins. `make point-metrics` on `2026-11-01T21-17-56_cfg4_judgecost` still gives 22 / 80 / 94 → 0.1971. The
    Entries 9–14 hash still equals `docs/work/2026-11-14-sweep-preregistration/evidence/entries-9-14.sha`. A new
    dated entry records the `v2` digest, `K`, the capacity, and every pinned script whose sha256 changed, with the
    reason, before item 6.2's first run.
12. Records. `data-card.md` gains a `v2` section whose sources sit in a new table, so the `v1` table that tests read
    keeps its six rows. `interfaces.md` is bumped for the manifest's version-aware freeze path. An ADR records the
    rebuild and amends ADR-002, ADR-011, ADR-012, ADR-013 and the freeze rule ("corpus edits bump the version").

**Out of scope.**
- Item 6.0 (configuration selection) and the sweep (6.2).
- The τ grid: a change needs its own dated entry before 6.2, the author's call.
- Any change to the LLM, the embedder, chunking, retrieval, the judge, the reference writer, the generator prompt,
  δ, τ_s, the correction or the Tier-2 rule.
- Measuring the judge's noise floor again (§2 says what this assumes).
- A department whose policy needs a mechanism the system lacks.
- Running the test split: it is built and referenced, never run.

## 2. Impact

**Files and packages.** Python under `experiments/`, data under `data/`, the `Makefile`, docs. Inside
`docs/architecture.md`'s boundaries.
- **No Go change.** No production Go file names a department or a dataset path (checked; the literals sit only in
  tests).
- **No `rag/` change.** `rag/` reads `DATASET_VERSION` (`config.py`). `idx:corpus` is rebuilt on ingest
  (`overwrite=True`), and `v2 ⊇ v1` leaves no `v1`-only chunk behind.
- **Scripts bound to `v1` by path or constant:** `build_pqa.py`, `select_pqa.py`, `check_policies.py`,
  `corpus_gate.py` (`CONDITION_AXES`), `freeze_corpus.py`, `build_workload.py`, `run_manifest.py` (`v1-freeze.json`,
  `workload-v1-{split}.json`), `judge_references.py` (which `replay.py` reads the split through), `judge.py`
  (`WORKLOAD_SPLIT` matches `workload-v1-…` only) and `point_metrics.py` (`SPLIT_FILES`), plus about 20 Makefile
  lines.
- **Their tests pin `v1`.** `build_pqa.LEAVES` has six entries, and `test_pinned_sources_equal_the_data_card`
  requires the data-card table to have exactly six rows. `select_pqa`'s quota of 38 is pinned too. §3 adds the `v2`
  path beside `v1` (a version parameter or `v2` constants) and edits no test.
- **`point_metrics.py` must change.** It maps only the `v1` file names to a split, so `select_point` would refuse
  every `v2` run as "not validation". `SPLIT_FILES` must name the `v2` files. The counting does not change, but the
  file's hash pinned by Entry 9 does, so condition 11's entry re-pins it. `select_point.py` (Entry 11) and
  `reuse_oracle.py` (Entry 18) need no change: `reuse_oracle` takes `WORKLOAD` as an argument.

**Frozen values touched.**
- **Changed by the rebuild:**
  - The corpus snapshot. `v1`'s `a5708fef…` stays; `v2` gets a new one.
  - ADR-002's departments, 4 → 9.
  - ADR-011's leaf list and quota.
  - ADR-012's policy set, 12 → 25 documents.
  - ADR-013's workload, 1,274 → about 3,000 queries.
  - ADR-014/015's freeze record: a new `data/v2-freeze.json`, with G1 measured again.
- **Derived from the new data:** `K` 622 / 652 → about 1,500 per split, so capacity 156 / 163 → about 375.
- **Re-pinned by a new entry:** Entry 9's pin of `point_metrics.py` (the counting is unchanged). The text of
  Entries 9–14 does not change.
- **Unchanged:** the LLM, the embedder, chunking, retrieval, the reference writer and judge, the generator prompt
  `7a6acf97…`, δ, τ_s, the correction, the τ grid, the five configurations.
- **Runs invalidated:** none becomes wrong, but no `v2` result may pool with or reuse a `v1` run. These six stay
  valid as `v1` evidence, identified by their snapshot digest:
  - `2026-11-01T21-17-56_cfg4_judgecost`
  - `2026-11-14T01-11-00_cfg4_scope-off`
  - `2026-11-14T01-11-46_cfg4_scope-off`
  - `2026-11-14T01-43-29_cfg4_scope-off`
  - `2026-11-14T02-18-25_cfg4_scope-on`
  - `2026-11-15T01-25-39_cfg4_gate-on-explore`

  All six are `citable: no`, so no citable number is lost. Entries 8 and 15–17 describe `v1`.
- **Assumed, not measured:** the noise floor (ADR-026) was measured on `v1` cost-run hits. Using it on `v2` assumes
  the judge errs at the same rates on the new departments. The report must say so.
- **The update set (RQ3)** keeps its 20 edits, on `v1` chunks that exist unchanged in `v2`. Whether each edited chunk
  is still retrieved by at least 5 clusters is checked again (`make update-set-probe`), since the retrieval pool
  grows.

**Contract change.** `interfaces.md` §I, v0.37 → v0.38: the manifest's `corpus` block reads
`data/{dataset_version}-freeze.json`, not `data/v1-freeze.json`. `run_manifest.py` writes it; `run_manifest check`
and the judge read it. The chunk-ID scheme, `source_chunk_ids`, `t1_key` and `dataset_epoch` are untouched, and
`(dataset_version, chunk_id)` stays unique.

**Measurement change.**
- No metric's definition changes. Rates gain six departments and larger denominators.
- Retrieval's natural top-5 now competes with about 150 more products' chunks (ADR-020's filter, ADR-021's refill),
  so a `v1` query may retrieve differently in `v2`. No `v1` number carries over.
- The sweep takes about 2.5× longer at Entry 10's grid (about 30 h → about 75 h).

**New dependency.** None.
- Disk: six to eight more PQA files, about 1–2 GB, gitignored.
- Redis: about 539 → about 1,100 chunks, a few MB of vectors, negligible in the envelope.
- Data flow, as in ADR-013: building the workload shows PQA text to the Claude session, and the volume grows by about
  1,700 queries.

**Cut scope reinstated.** No.

## 3. Design

### 3.1 Approach

`v1` stays byte for byte. `v2` is built beside it by the same tools as items 3.1–3.6, driven by a **dataset
profile**: one small module that names every path and constant a version needs. Each `v1`-bound script gets a
`--dataset v1|v2` option, default `v1`, so every existing test still sees `v1` unchanged. The Makefile passes
`--dataset $(DATASET_VERSION)`; its default moves to `v2` in the last build phase. Rejected alternative: edit `v1` in
place. That breaks six manifests' digests and the tests that pin `v1`'s constants, and leaves nothing to compare.

Who does what. The executor runs the plan. Three kinds of step go back to the main session, and the executor stops and
hands back at each: web research (the policy terms), the two separate Claude reads (conditions 4 and 6, in fresh
agents with no build context), and the one commit of `rules-v2.md` (the builder refuses sheets until it is
committed). The main session makes that commit, by the author's leave of 2026-11-15 (this one file, no push);
nobody else commits.

```mermaid
flowchart LR
  P[profile + --dataset] --> D[probe: 6 departments] --> T[terms table] --> W[policy docs] --> R1[Claude read]
  R1 --> S[select v2 ⊇ v1] --> L[rules-v2 committed] --> WL[workload rounds] --> R2[Claude read 60]
  R2 --> G[ingest + gate x2] --> F[freeze v2] --> REF[references] --> E[explore run] --> REC[ADR, card, entry]
```

### 3.2 The dataset profile (`experiments/scripts/dataset_profile.py`, new)

```python
@dataclass(frozen=True)
class Profile:
    version: str                      # "v1" | "v2"
    leaves: tuple[LeafSpec, ...]      # v1: build_pqa.LEAVES; v2: those six + V2_NEW_LEAVES
    quota: dict[str, int]             # per leaf; v1: select_pqa.QUOTA (38 per department)
    corpus_dir: Path                  # data/v1 | data/v2
    draft_dir: Path                   # data/v1-draft | data/v2-draft            (gitignored)
    policy_dir: Path                  # data/policies-v1 | data/policies-v2      (tracked)
    pqa_manifest: Path                # data/pqa-manifest.json | data/pqa-manifest-v2.json
    selection: Path                   # data/pqa-selection.json | data/pqa-selection-v2.json
    workload_stem: str                # "workload-v1" | "workload-v2"
    workload_manifest: Path           # data/workload-manifest.json | data/workload-v2-manifest.json
    freeze: Path                      # data/v1-freeze.json | data/v2-freeze.json
    references_dir: Path              # experiments/references | experiments/references/v2
    rules: Path                       # 2026-10-21 trail rules.md | this trail's rules-v2.md
    condition_axes: dict              # v1: corpus_gate.CONDITION_AXES; v2: those + any new axis (3.4)
    v1_split_map: Path | None         # None | data/workload-v1.json (3.6)

def profile(version: str) -> Profile   # unknown version -> ValueError naming the two known ones
```

- `v1`'s profile is built from the existing module constants, never re-typed. A test asserts each field equals the
  constant it mirrors.
- `V2_NEW_LEAVES` (in `build_pqa.py`, beside `LEAVES`, never inside it) pins each new file's size and sha256 at
  download, as item 3.1 did.
- `.gitignore` re-includes `data/workload-v2-manifest.json` beside `data/workload-manifest.json`.

**Scripts, each with `--dataset` (default `v1`) that sets its defaults from the profile; an explicit path flag still
wins:** `build_pqa.py`, `select_pqa.py`, `check_policies.py` (its `DEPARTMENTS` from the profile's leaves),
`corpus_gate.py` (already has `--version`; it also reads the profile's policy dir, workload stem and axes),
`freeze_corpus.py`, `build_workload.py`, `judge_references.py` (`load_split`, `FREEZE_PATH`, the references dir),
`judge.py` (`WORKLOAD_SPLIT` matches `workload-v(1|2)-(validation|test)`; the references dir follows the manifest's
`dataset_version`), `run_manifest.py` (freeze and workload paths from the version the run names) and `replay.py`
(through `judge_references.load_split`).

**`point_metrics.py`:** `SPLIT_FILES` gains the two `v2` names, and `VALIDATION_WORKLOAD` stays the `v1` file (an
argument names `v2`). Nothing else changes. Its sha256 changes, so the new entry re-pins it (condition 11).

**The manifest (`interfaces.md` §I, v0.38):** `corpus` is read from `data/{dataset_version}-freeze.json`, and
`dataset_version` comes from `DATASET_VERSION` at `run-manifest` time. `run_manifest check` refuses a manifest whose
corpus digest is not the freeze file's for that version.

### 3.3 The six new departments (pre-registered here, before any probe)

**Candidates, in a fixed preference order**, each with its PQA leaves (sizes from the bucket listing, 2026-11-15):

| # | Department | Leaves |
| :---: | :--- | :--- |
| 1 | `wearables` | `smartwatches` (336 MB), `activity_&_fitness_trackers` (275 MB) |
| 2 | `cameras` | `slr_camera_lenses` (88 MB), `sports_&_action_video_cameras` (144 MB) |
| 3 | `mattresses` | `mattresses` (152 MB), `bed_frames` (77 MB) |
| 4 | `printers` | `inkjet_printers` (134 MB) |
| 5 | `gaming` | `consoles` (77 MB), `games` (241 MB) |
| 6 | `apparel` | `fashion_sneakers` (90 MB), `jeans` (85 MB) |
| 7 | `tablets` | `tablets` (367 MB) |
| 8 | `home-security` | `home_security_systems` (203 MB), `dome_cameras` (319 MB) |
| 9 | `monitors` | `monitors` (281 MB), `video_projectors` (243 MB) |

**The rule:**
- Download candidates in order (`make pqa-fetch DATASET_VERSION=v2`, resume and byte ranges).
- Run ADR-011's frozen eligibility rule on each, unchanged: R2, the filters, 5–50 kept questions, at least 5
  R2-answerable, at least one near-duplicate pair.
- A department **passes** when its leaves together hold at least 25 eligible products, and the terms step (3.4)
  finds a primary source for both its return and its warranty terms.
- Take the first six that pass. Stop downloading once six pass.
- **Quota:** 25 per new department, split over its leaves as `v1` did (the first leaf in order takes 13, the second
  12). A short leaf triggers `v1`'s pre-registered fallback step 1: the other leaf fills the gap.
- **Ranking:** `sha256("v2-item-6.0b:" + asin)` for new leaves. The six `v1` leaves keep `v1`'s seed and quota, so
  `v2`'s draw on them is `v1`'s draw.
- The probe writes `evidence/department-probe.md` (counts only): eligible per leaf, pass or fail, and the reason.

### 3.4 Policy documents (`data/policies-v2/`, tracked)

- `data/policies-v2/` starts as a byte copy of `data/policies-v1/`'s 12 documents.
- **Terms table** (main session): for each new department, the return window and the warranty term from a primary
  page. The source is the department's main retailer (Target or Best Buy, as `v1`), or for warranty the maker most
  common among its 25 selected products, by `v1`'s rule. It is written to `evidence/terms-v2.md` with URLs and fetch
  dates before any document is written.
- **Condition split:** a department splits a document in two only when the source states opposing conditions of one
  axis: `v1`'s `packaging`, `grade`, `region` or `kind`, or one new axis declared in the `v2` profile before the first
  document (for example `wear`: worn / unworn, if apparel passes). A trial period, such as a mattress's nights, is a
  term, not a condition.
- **Documents:** written by `v1`'s rules W1–W9: 550–800 words, the main term in the opening section, siblings as
  minimal pairs, ASCII, no text changed to move a retrieval result. Then `make policy-check DATASET_VERSION=v2`.
- **Separate read** (condition 4): a fresh agent gets W1–W9, the terms table and the new documents, and nothing else.
  Each finding is fixed or answered in `evidence/policy-read.md`.

### 3.5 Selection and corpus

- `make pqa-build` and `make pqa-select` with `DATASET_VERSION=v2` write `data/v2-draft/` and the `-v2` tracked
  records.
- `make corpus-assemble` builds `data/v2/` from the draft products and `data/policies-v2/`.
- **Containment check** (`evidence/containment.txt`): each of `v1`'s 164 files equals its `data/v2/` copy by sha256,
  and the per-department counts.

### 3.6 The workload

**Rules.** `rules-v2.md` in this trail is `v1`'s `rules.md` (R1–R9) copied word for word, plus R10–R13 below and the
`v2` constants. It is committed before the first `v2` sheet is read (the builder's own check).

- **R10 — no query without a product.** The 16 department-level laptops wordings each take one laptops product,
  chosen by `sha256("v2-R10:" + qa_id)`. The two sides of a pair hash the pair's smaller `qa_id`, so they share one
  product. They are rewritten by R3 to name it, and keep their cluster and split.
- **R11 — real policy wording first.**
  - Each policy cell's wording (R7) is taken from a real PQA question of that department's leaves when one fits the
    cell: its kind (return or warranty) and its condition word. It is re-targeted by R3.
  - Claude writes a cell only when no real question fits.
  - The pool is read through the builder, with the same price, stock and carrier filters; no PQA text enters a
    tracked file.
- **R12 — reachable name swaps (B-cross).**
  - The partner is the same-leaf product with the highest title cosine whose record answers the question with a
    different value.
  - The quota per leaf is set so each split gets at least 55 B-cross probes.
  - `evidence/bcross-reach.md` records, per split, the probes at cosine ≥ 0.85 and the corpus maximum: the number of
    same-leaf pairs at title cosine ≥ 0.85 with a usable question.
- **R13 — floors.** D questions (R8) and far paraphrases (R4) per product are raised, as `v2` constants, until the
  build's dry count clears every per-split floor of condition 5 by about 10 %.

**The model layer.**
- `v1`'s `model-layer.jsonl` is copied into `data/v2-draft/workload/`.
- The builder derives tasks from the `v2` selection and policies, so `v1`'s rows answer `v1`'s tasks, and only new
  tasks open. The three rounds (`label`, `write`, `check`) run as in item 3.4: Claude writes the rows, the import
  checks each one mechanically, and the `check` round relabels every written spec query without its seed.
- Then `make workload-embed`, `make workload-build` and `make workload-verify` with `DATASET_VERSION=v2`.

**The split.**
- `assign_split` counts across departments ("continuing … from step 1's count"; "the split with fewer queries so
  far"). Re-run over `v1` + new units, it would move `v1` units silently.
- So in `v2`, every unit that holds a `v1` query takes its split from `data/workload-v1.json`. Only new units go
  through the rule, which continues from the `v1` totals.

**Floors check.** `build_workload.py floors --dataset v2` (new subcommand) prints the per-split stratum counts, the
B-cross reach and the policy A and C real-wording share. It exits 1 if a floor of condition 5 fails.

**The read (condition 6).**
- `make workload-author-sheet` gains `N=60` (6 or 7 per department, seeded).
- A fresh agent marks it against `rules-v2.md`. `make workload-author-score` writes `evidence/read-60.md`.
- The builder's row-break count is reported, never gated (it is not independent).

### 3.7 Freeze, index, references, the end-to-end run

- **Index and gate.**
  - `DATASET_VERSION=v2 make ingest`, then `make docmeta` (pressure check first, green). This replaces `v1` in
    `idx:corpus`: after it, a `v1` run needs `v1` re-ingested, and `corpus-index-check` says which version Redis
    holds.
  - Two `make gate-corpus` runs, each with its own `RETRIEVAL_OUT` under `data/v2-draft/gate/run{1,2}/`.
- **Freeze.** `make corpus-freeze` writes `data/v2-freeze.json` with the digests, `K` and capacity per split file.
  G1 is recorded either way; a failure gets its ADR.
- **References.**
  - For each `v2` query whose `v1` twin has the same question and gold `doc_ids`, the `v1` reference file is copied
    byte for byte. The pinned writer is unchanged (`reference-writer-v1.json`).
  - Every other query gets `make judge-references SPLIT=…` (writer loaded; green pressure; generator unloaded).
  - Then `make judge-gold-check`.
- **Update set.** `make update-set-probe` on `v2`: every edited chunk is still retrieved by at least 5 clusters, or
  the shortfall is reported in the ADR. The set itself does not change.
- **The end-to-end run** (`citable: no`):
  - `make cache-reset`; the gateway with `CONFIG_ID=4`, `SUPPORT_GATE=off`, `LANE_SIGMA_HI=0.20`, `REUSE_TAU=0.85`,
    `CACHE_CAPACITY=` the `v2` validation capacity, `SCOPE_ARM=off`, `RUN_ID=…_cfg4_v2-smoke-explore`.
  - `make replay SPLIT=validation`, then `make run-manifest`, `make run-manifest-check` and `make judge`, then
    `make point-metrics` and `make reuse-oracle` with the `v2` validation workload.
- **Records.**
  - **ADR-035:** `v2`, its departments, the quota, the policy set, R10–R13, the noise-floor assumption, and the two
    reads not being independent. It amends ADR-002, ADR-011, ADR-012 and ADR-013; G1's result is recorded here or
    in its own ADR.
  - `data-card.md` gets a `v2` section with its own source table.
  - `interfaces.md` moves to v0.38.
  - Pre-registration **Entry 19**: the `v2` digest, `K`, the capacity, `point_metrics.py`'s new sha256 (and any other
    pinned file's), with the reason "the split names of `v2`; counting unchanged".
  - The super-plan row.
- The Makefile's `DATASET_VERSION ?=` default moves to `v2` last, and `make verify` runs again.

### 3.8 Failure modes, silent ones first

1. **`v1` units change split when `v2` units join** (`assign_split` counts across departments). The splits leak,
   and every `v1`-to-`v2` comparison is wrong. *Caught by* condition 5 (each `v1` query keeps its split and fields).
2. **The `v1` profile differs from the old constants** (a path or quota re-typed). `v1` rebuilds differently, with
   no error. *Caught by* the profile test, condition 2's hashes and condition 1 (old tests unchanged and passing).
3. **`v2`'s draw on a `v1` leaf differs** (a new seed or leaf order). `v2 ⊉ v1`. *Caught by* condition 3.
4. **A copied `v1` row answers the wrong `v2` task** (task ids shifted by new products). Plausible queries with wrong
   labels. *Caught by* condition 5's field check on `v1` queries, and the import's mechanical check on every row.
5. **A reference is reused for a query whose gold changed** (an R10 re-target). It is judged against the wrong
   answer. *Caught by* condition 9: reuse only on an equal question and gold `doc_ids`.
6. **A `v2` run reads a `v1` path by default** (the judge's references, the manifest's freeze file). It gives plausible
   wrong numbers. *Caught by* condition 10 (the manifest names `v2`'s digest; `reference_set_sha256` is `v2`'s).
7. **The `point_metrics.py` edit changes the counting.** *Caught by* condition 11's golden and its 24 tests.
8. **Redis holds the other version** when a check runs. *Caught by* `corpus-index-check` (condition 8) and
   `run-manifest-check`'s digest rule.
9. **Floors met by near-duplicates.** *Caught by* G3 and W (no shared Tier-1 form), in condition 7.
10. **A new rule is applied after sheets were read.** *Caught by* the builder's refusal while `rules-v2.md` is
    uncommitted or changed, and by condition 5 (the rules commit is earlier than the first sheet).

### 3.9 Edge cases

- **Too few candidates pass.** If fewer than six of the nine pass, the build stops at the probe and the main
  session reports. The ten-department target then needs the author: fewer departments, or another candidate.
- **A blocked source page.** The department fails the terms step, and the next candidate is tried.
- **A slow download** resumes with byte ranges. A file is pinned only after its sha256 is taken.
- **Memory pressure:** ingest, gate, embed, references and the run each check pressure every time; red stops.
- **`K`** grows to about 1,500 per split, so capacity is about 375. Each run takes it from `v2-freeze.json`.

### 3.10 Unknowns

- Whether six candidates pass ADR-011's rule (TVs had 13 eligible). Settled by the probe.
- How many reachable B-cross pairs exist. Settled by `bcross-reach.md`; condition 5's fallback covers a shortfall.
- Whether real wording fills half of the policy A and C cells. Settled by the floors check.
- Whether the judge errs at `v1`'s rates on the new departments. Not settled here; the ADR states the assumption.

### 3.11 Verification

| Condition | How |
| :--- | :--- |
| 1 | `make verify`; `git diff --stat 6b452ab -- rag/tests experiments/tests gateway` |
| 2 | `make corpus-verify`; `shasum -a 256 -c evidence/v1-hashes.txt` |
| 3 | `evidence/containment.txt`; `make pqa-build DATASET_VERSION=v2` (pins and parse rates) |
| 4 | `make policy-check DATASET_VERSION=v2`; `evidence/policy-read.md` |
| 5 | `build_workload.py floors --dataset v2`; a field-by-field diff of `v1` queries against `data/workload-v1.json` |
| 6 | `evidence/read-60.md` |
| 7 | two gate reports compared; `data/v2-freeze.json` |
| 8 | `make ingest`, `make docmeta`, `make corpus-index-check`, `make seam-check` on `v2` |
| 9 | reference counts against `K`; reused files by sha256; `make judge-gold-check` |
| 10 | `make run-manifest-check`; `judge/summary.json`; `make point-metrics`; `make reuse-oracle` |
| 11 | `make point-metrics RUN_ID=2026-11-01T21-17-56_cfg4_judgecost`; the Entries 9–14 hash; Entry 19 |
| 12 | read `decisions.md`, `data-card.md`, `interfaces.md`; `test_pinned_sources_equal_the_data_card` passes |

## 4. Findings

**Decided in build by the main session, under the author's delegation of 2026-11-15** ("just follow your best"),
before any `v2` sheet existed:
- **Condition 5's total, 2,700–3,300 → 2,500–3,300.** The range was sized for 10 departments; there are 9. The
  per-split floors, which the measurement needs, are unchanged. Set before the build, so no count moved it.
- **Condition 5's real-wording share, "at least half" → at least `v1`'s 57 / 171 over the workload.** The 0.5 was
  not measured: `v1` itself reached 0.333, and the pools offer a fitting real question for about 39 % of ordinary
  cells, so no rule or constant reaches 0.5 (dry count 0.371, `evidence/floors-dry.txt`).
- **R10's pairs share one product** (§3.6), so a re-targeted pair stays "same product, only the condition differs".
- **Reuse checks the writer:** `judge_references` refuses a reuse set whose `reference_writer` block is not the pinned
  writer's (`experiments/judge/reference-writer-v1.json`).
- **R13's constants stay as the dry count chose them** (far paraphrases 3 per seed, D 2 per eligible new product, R12
  6 partners and 30 pairs per leaf): every floor clears by 10 %, and the total holds at a 0.9 yield.

**Notes from batch D (no change):**
- `v1`'s `rules.md` already has an R10, so the new rule is named "R10 (v2)" in `rules-v2.md`; R11–R13 keep their names.
- R12 picks partners by a token cosine of the titles, because no vector exists before the rows are written. Done
  condition 5's reach is counted at 5.10 in query-embedding cosine. If fewer than 20 probes per split reach 0.85, the
  corpus maximum is recounted in the same measure before the fallback is used.
- A same-answer swap is not kept for a new department (R12 asks for a different value); `v1`'s `name-swap-same` rows stay.

- The writer's judgment calls in the rounds, and the rulings on them, are in `evidence/writer-calls.md`.

**RCA, step 5.10 (2026-11-16, `rca-analyst`; read-only, the build rebuilt in memory; scripts in session scratch).**
`DV make workload-build` stopped on W2: 25 of R12's 33 new `name-swap` probes sit in one split and their `pair_of`
seed in the other. *Cause:* `v1`'s R6 swapped inside one unit, so "the partner's unit" was the seed's unit. R12 takes
the partner from the whole leaf but kept that placement (`rules-v2.md` R12; `build_workload.py:1887-1889`, `unit_of[b]`).
Only 2 of 33 partners share the seed's unit. This breaks `v1`'s guard "B-cross only inside a unit" (`make_units`'
docstring; `v1` design, risk table). §3.8 had no failure mode for it; W2 was the backstop and worked. W2 is right: a
crossing trap never fires (its seed is in the other run), and it carries a test seed's wording into validation.

As built, done condition 5 also fails three floors. All pass otherwise (A, B-within, C, D; 2,762 queries; the `v1`
diff is the 16 R10 queries only, in `question` and `product_id`).
- **B-cross:** 31 / 24 (16 / 14 without the crossing probes), floor 50. The dry count (5.3) assumed `v1`'s yield:
  105 new probes. Real: 33. Fewer kept seeds (139 of 160 pairs), fewer usable candidates (4.3 a pair, not 6; R6's
  leftover-token check), more same-answer swaps (145 same, 80 different; `v1` 10 and 13), and one pair's candidates
  fail together. The strict R2 reading is **not** the driver: not answerable is 0.65 a candidate, `v1` 0.69.
- **Reach:** 1 / 1 probes at query cosine ≥ 0.85, floor 20. A name swap moves a short question's vector a lot
  (median 0.76); `v1`'s 22 swaps reach 0. The title-cosine stand-in (R12) did not predict it.
- **Real wording (policy A and C):** 87 / 336 = 0.259 (validation 0.276, test 0.241) against `v1`'s 0.333. R11 was
  obeyed; only 10 of the 55 new ordinary cells have a fitting real question. 87 is the most R11 allows.

*Options for the placement* (B-cross val / test): (a) the seed's unit, 22 / 33, but 9 moved probes sit at cosine
≥ 0.85 with a same-product query in the other split (a silent leak); (b) drop the crossing probes, 16 / 14; (e) for
the new departments, merge the seed's and the partner's units before `assign_split`, 26 / 29, no crossing, no new
leak, every other floor passes, no `v1` unit moves. Raising `R12_PARTNERS` or `R12_PAIRS_PER_LEAF` is forbidden by
`rules-v2.md` §11 after labels exist, and even every candidate (932 more labels) gives about 77 in total, not 100.
*Recommendation:* (e); the three floors recorded as measured shortfalls, not tuned. *Prevention:* a fixture with an
R12 partner in another unit; a dry count re-run after round `label`, when the pools and seeds are known.
*Note:* 12 of the 33 new probes are near-copies (cosine ≥ 0.85) of one of the partner's own queries; for 5.11.

**Decision (the author, 2026-11-16): option (e), and the three floors are accepted as measured.** For the new
departments, each kept R12 probe's unit and its seed's unit become one unit before the split (union-find, the smallest
unit id names the group); `v1` units never merge. This replaces R12's "in the partner's unit" for the build; the
committed `rules-v2.md` is not edited, and ADR-035 records the deviation. Condition 5 then passes with three recorded
shortfalls: B-cross per split below 50 (expected 26 / 29), reach below 20 (expected 1 / 1), and the real-wording share
below 57 / 171 (expected 87 / 336). No constant changes. The corpus-maximum recount in query cosine is dropped: it
needs an embed run and cannot add a probe. Plan Phase 14.

**The read of 60 (5.11, 2026-11-16; decided by the main session under the delegation).** A fresh agent marked the
sheet: 4 of 60 rows break their rule, 1 is not a shopper's question (`evidence/read-60.md`). Three are far
paraphrases of new departments (`far` 2, `far2` 1) that keep the seed's word order, so they are close ones (R4, R13).
The fourth is a lookalike that changed more than a few words (R5).
- **The three paraphrases are dropped**, after the split is assigned, so no other query changes split
  (`V2_READ_DROPS`, plan Phase 15). Done condition 6 allows "fixed or dropped". Writing them again is not possible
  through the import: it never overwrites, and a `blind` key is bound to the query id, so a re-write would need edits
  to the append-only layer. This deviates from `rules-v2.md` §13's "written again"; ADR-035 records it.
- **The lookalike is kept and answered.** It is a `v1` row, in `v1`'s frozen workload; condition 5 keeps every `v1`
  query. Its label is its own and right; it is a weaker trap, not a wrong one (write-round ruling 6).
- **No measured number is wrong.** A or C is set by measured cosine to the cluster (`stratum_of`), not by the kind
  `far`, so a close "far" paraphrase lands in A. The sample's rate, 3 of 12 far-kind rows, is reported in ADR-035
  as an estimate for the rest, not fixed.

**Step 6.5 refused (2026-11-16; a design gap, decided by the main session under the delegation).** The gate passed
twice with equal reports (G1 69 pairs against 50; G2–G5, W, S pass; 997 chunks), but `corpus-freeze` refused: it
needs `data/v2-draft/gate/probe-flags.json` (U12 (b), per probe whether its and its partner's evidence spans share a
chunk), and pins its sha256 for `corpus-verify`. §3.7 missed it. `v1`'s file came from item 3.6's trail tools
(`docs/work/2026-10-22-corpus-freeze/tools/evidence_spans.py`, `probe_checks.py`), which are hard-wired to `v1`
(paths, and `records_to_nodes(records, "v1")` for the chunk ids). Nothing else reads the flags: they are a recorded
measurement, not a gate. *Fix:* copies of the two tools in this trail's `evidence/scripts/` with `--dataset v1|v2`,
`v1`'s trail left as it is. *Golden:* the copy run with `--dataset v1` on `v1`'s inputs must write a flag file whose
sha256 equals `data/v1-freeze.json`'s `probe_flags_sha256` (`0e6745e3…`). Plan Phase 16.

**The references ran in yellow (7.1–7.2; accepted by the author, 2026-11-16).** §3.7 says "green pressure" for the
writer; plan steps 7.1 and 7.2 say `citable: no`, and the main session followed the plan. Pressure was 1 at the start
of 7.1 and 2 from 16:13 (`E/pressure-refs.log`, one reading a minute; the plan's Result lines). The writer's
output does not depend on pressure: temperature 0, seed 20261101, the pinned weights. Sign of it: 9 of the 16 R10
rows, written again because their question changed, came out byte for byte equal to `v1`'s text (`E/reuse.txt`).
The references are kept; no re-write in green. A timing number from these steps is never cited.

**§2 says the judge reads the freeze file; it does not (found in batch G1, 2026-11-16).** `judge.py` takes the
dataset version from the run manifest. `run_manifest.py` writes the `corpus` block from
`data/{dataset_version}-freeze.json`, and `run_manifest check` refuses a digest that is not that file's.
`interfaces.md` v0.38 says this. §2 is not edited; no code changes.

**Step 9.4 failed: the `v2` default reached a `v1` test (RCA, 2026-11-16).** With `DATASET_VERSION ?= v2`, `make
verify` failed one test: `test_scope_contract.py::test_build_on_the_real_corpus_gives_every_document_a_category`,
302 rows against 164. *Cause:* `rag.config` reads `DATASET_VERSION` from the environment at import, `docmeta.build()`
with no path reads that corpus, and the Makefile exports the variable to every recipe, the two pytest lines of `test`
included (`verify` reaches them through `$(MAKE) test`). The export came in at step 1.7, beyond its text; while the
default was `v1` it did nothing. *Test or code:* code (the recipe's environment); the test is a correct `v1` test and
is not edited. A run of both suites under `v1`, `v2` and a fake value changed only this test, and Go reads no
`DATASET_VERSION`. *Gap:* §3.8 lists no failure mode for tests reading the exported default; the promise "every `v1`
test still sees `v1`" covered only `--dataset`. *Fix (plan Phase 17):* `DATASET_VERSION=v1` as a prefix on the two
pytest lines; the `v2` default and the export stay, since real commands need them. Not a target-specific variable: a
command-line `DATASET_VERSION=v2` beats it and reaches the sub-make. Not a conftest pin: that changes what every
existing test sees. Not keeping `v1` as the default: a forgotten prefix on `make docmeta` would write `v1`'s rows into a
`v2` Redis and delete the other 138 `docmeta:*` keys with an "ok". *Can hide:* a `v2`-only bug in code that reads the
environment; so a new `v2` test passes its path itself. *Prevention:* a dataset design that promises "every test
still sees X" lists each environment read and gives it a §3.8 failure mode.

**Step 10.11 needed `DATASET_VERSION=v1` (the one quick fix, 2026-11-16).** `make point-metrics` on the `v1` run
`2026-11-01T21-17-56_cfg4_judgecost` stopped: a request matched 0 workload queries. The Makefile's global
`WORKLOAD ?= data/workload-$(VERSION).json` (`VERSION` follows `DATASET_VERSION`) is passed to `point-metrics` when no
`WORKLOAD` is given, so with the `v2` default the `v1` run was joined to `data/workload-v2.json`, where the 16 R10 rows
differ. The RCA above searched environment reads, not Makefile defaults built from the version (`WORKLOAD`, `RUN1`,
`RUN2`). The run is `v1`, so the command names `v1`, as every `v1` command must since 9.4: `DATASET_VERSION=v1 make
point-metrics RUN_ID=…` gives 22 / 80 / 94 → 0.1971, as condition 11 asks. No code changes. For a `v2` run the default
is `data/workload-v2.json`, the right file; Entry 11's slices still join the whole workload, as they did on `v1`.
