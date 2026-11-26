# `experiments/scripts/` — building the corpus and the workload

**Describes:** commit `7c36acb` (18 Nov 2026); the scripts last changed for `v2` in item 6.0b (`8cc631b`, `6a9dee4`).
**Files:** `build_pqa.py` (1,198 lines), `select_pqa.py` (1,354), `answerability_check.py` (237), `check_policies.py`
(444), `build_workload.py` (4,712), and `dataset_profile.py` (118, new in item 6.0b). The provenance, licences, schemas
and counts are in `docs/data-card.md`; the decisions are ADR-002, ADR-011 to ADR-015 and ADR-035.

## 1. Purpose

These scripts take raw Amazon-PQA files and our own policy texts to a **frozen corpus** and a **frozen workload**.
They built `v1` (152 products, 12 policies, 1,274 questions; 23 Oct 2026) and then `v2` (277 products, 25 policies,
2,759 questions; 16 Nov 2026), which holds `v1` unchanged. Every rule was written down before the data was looked
at, and every script **stops** rather than guess. They serve **C1** and **C3**: the reuse rule can only be tested
on a corpus that contains the trap it targets.

**One option chooses the version.** Every script that was bound to `v1` takes `--dataset v1|v2`. The scripts'
own default is `v1`, so a `v1` test sees exactly what it saw before. The **Makefile's** default is `v2`
(`DATASET_VERSION ?= v2`, since 2026-11-16), and it passes `--dataset $(DATASET_VERSION)` to each target. So
`make pqa-build` builds `v2`, and `DATASET_VERSION=v1 make …` rebuilds `v1`. `make test` pins `DATASET_VERSION=v1`.

## 2. Boundaries and shared rules

- **Amazon-PQA text is never published.** Its redistribution is not granted. Every PQA-derived file is gitignored
  (`data/raw/`, `data/v1-draft/`, `data/v1/`); the tracked files hold **hashes and counts only**, and the tests
  check them against an allow-list.
- **A stop writes nothing under a final name** and exits with code 2.
- They run in the order below. None of them loads the LLM.

## 3. The scripts, in pipeline order

### `dataset_profile.py` — item 6.0b: one place for every path of a version

`profile("v1")` or `profile("v2")` returns a `Profile`: the leaf files, the quota per leaf, and every path (corpus,
draft, policy folder, manifests, selection, workload stem, freeze record, references, rules file, condition axes).
`v1`'s profile is built **by reference** from the scripts' own constants, never typed again, so it cannot drift from
what `v1` was built with. `v2`'s profile adds the nine new leaves (`build_pqa.V2_NEW_LEAVES`), the quota of 25 per new
department (`select_pqa.v2_quota`), the `data/v2*` paths, `rules-v2.md` in the item 6.0b trail, and `v1_split_map`:
the `v1` workload file, from which every unit holding a `v1` question takes its split. An unknown version raises an
error that names the two.

### `build_pqa.py` — item 3.1: check and parse the raw PQA files

`make pqa-fetch` downloads (or resumes) the six pinned PQA leaf files, about 1.9 GB, into `data/raw/pqa/`. Then
`make pqa-build` checks and parses them, and `make pqa-verify` re-hashes them offline.

**Why it stops so often.** The dataset's readme names fields the data does not use; a builder written from it
returns empty records and raises no error. So there are four stops: the file's **size and SHA-256** (stop 0); **at
least one record** parsed (stop 1); **every real field non-empty at least once, and no unknown key** (stop 2); and
the **counts** of records, products, question types and aggregates equal the numbers pinned by an earlier,
separate probe, plus a check that every written line equals what the parser built (stops 3a–3c).

**Writes:** one gitignored interim file per leaf (`data/v1-draft/pqa/`), and the tracked hash manifest
`data/pqa-manifest.json`.

**For `v2`:** the nine new leaves are pinned by size and SHA-256 in `V2_NEW_LEAVES`. Their pinned counts come from a
separate counting script, so stop 3 compares two implementations. The fetcher resumes with byte ranges. The manifest
`data/pqa-manifest-v2.json` holds all 15 leaves; its six `v1` entries equal `v1`'s byte for byte.

### `select_pqa.py` — item 3.2: draw 152 products

`make pqa-select`, `make pqa-select-verify`, `make pqa-audit-sheet`, `make pqa-audit-score`.

It reads the interim files only through `build_pqa.iter_interim` and applies **one pre-registered rule**:
- each question is **dropped** (price, stock, carrier), tagged **`policy`** (returns and warranty, answered by our
  policy documents), or tagged **`spec`**, and a spec question is **answerable** by rule R2: at least half of its
  content words appear in the product's own record, after the words common to that leaf's titles are removed. R1,
  the same without that removal, is reported but never selects;
- a product is **eligible** if it passes a fixed funnel (`STEPS`);
- inside each leaf, eligible products are ranked by `sha256(seed:asin)` and the first `QUOTA[leaf]` are taken:
  **38 per department**, 152 in all. A short leaf stops the run; only the author may apply the fallback.

**Writes:** `data/v1-draft/products/product-{department}-{asin}.json` (the shape `rag.ingest` reads), the question
pool, the leaves' common title words (all gitignored), and the tracked `data/pqa-selection.json` (counts and digests).
The audit commands produce a blind sheet for the author and score it with a Wilson interval.

**For `v2`:** the six `v1` leaves keep `v1`'s quota and seed (`v1-item-3.2:`), so their 152 products are drawn again
exactly. Each new department takes 25, ranked by `sha256("v2-item-6.0b:" + asin)`: 13 from its first leaf and 12 from
its second. No new leaf was short. Output: `data/v2-draft/products/` and `data/pqa-selection-v2.json`.

### `answerability_check.py` — item 3.2: check rule R2 against human labels

`make epqa-fetch` (three ePQA CSVs, 46 MB, CDLA-Sharing-1.0), then `make pqa-answerability`. It matches PQA questions
to ePQA's human labels by `(asin, lower-cased question)` and reports how often R2 and R1 agree with them. **Descriptive
only**: no number from it decides anything. Output: counts only, into the task trail.

### `check_policies.py` — item 3.3: check the policy documents (12 in `v1`, 25 in `v2`)

`make policy-check` (`POLICY_DIR=` to point elsewhere); offline, so it is the loop to run while writing. It checks
the rules fixed before the first document was written:
- **schema**: seven fields; the `doc_id` derived from department, policy kind and condition; every department has a
  return and a warranty family; ASCII only;
- **terms and numbers**: the only numbers in a text are its declared `terms`, written with the unit attached (what the
  support gate's numeric arm reads); siblings' terms differ;
- **chunks**: through the real ingest path, at least 3 chunks, chunk 0 holds the main term, no two chunks identical
  (identical text embeds identically, and the index's tie order would then pick the namespace);
- **G5**: `corpus_gate.check_g5`, the one implementation of the condition scan.

`make policy-sources` reports brand and risky-title counts of the selection (counts only).

### `build_workload.py` — item 3.4: the workload (1,274 questions in `v1`, 2,759 in `v2`)

**The model layer** (`data/v1-draft/workload/model-layer.jsonl`, gitignored) is written by Claude, task by task, under
`docs/work/2026-10-21-workload-generator/rules.md`. This script does the mechanical half:
- `make workload-status`: open tasks per round (counts only);
- `make workload-sheets ROUND=… OUT=<dir>`: sheets for the next tasks, written **outside the repository**;
- `make workload-import IN=…`: checks a rows file and appends only valid rows. **A failed row is re-done by the
  writer, never repaired by a script**;
- three rounds in order: `label` (names, answerability labels, policy assignments, natural pairs), `write`
  (rewrites, paraphrases, lookalike traps, stratum-D questions), `check` (each written question labelled again
  without its seed, and the name-swap traps);
- `make workload-labels`, `workload-author-sheet` and `workload-author-score`: reports and the author's 30-row read;
- `make workload-embed` (loads `nomic-embed-text`), then `make workload-build` writes `data/workload-v1*.json` (the
  whole file and the two split files) and `data/workload-manifest.json`; `make workload-verify` re-checks them.

**`sheets` and `import` refuse to run while `rules.md` is uncommitted or changed**: the rules came before the data.

**For `v2`** (the rules file is `rules-v2.md`, the same check applies):
- **R10 (v2)** (`R10_RETARGET_SALT = "v2-R10:"`): each department-level laptops wording gets one product by hash.
- **R12** (`r12_candidates`, `r12_partner`, `r12_pairs`, `r12_tasks`): name-swap partners from the same leaf, closest
  title first, `R12_PARTNERS` 6 tried per seed, `R12_PAIRS_PER_LEAF` 30.
- **R13:** `V2_FAR_PARAPHRASES_PER_SEED` 3 and `V2_D_PER_PRODUCT` 2. All these constants came from a dry count
  before any label (`V2_CONSTANTS`).
- **The split:** `load_v1_split_map` gives every unit holding a `v1` question its `v1` split. `merge_swap_units`
  joins each new name swap's unit with its seed's unit before the split (union-find; ADR-035's recorded deviation).
- **The read of 60:** `drop_read_queries` removes the three rows in `V2_READ_DROPS` **after** the split, so no other
  question changes side.
- Output: `data/workload-v2.json`, `-validation.json` (1,385), `-test.json` (1,374) and the tracked
  `data/workload-v2-manifest.json`.

## 4. Callers and callees

- Run by hand through `make`, in the order above; the result feeds [`gate-and-freeze.md`](gate-and-freeze.md).
- `check_policies.py` imports `corpus_gate.check_g5` and `rag.ingest`; `select_pqa.py` and `build_workload.py` read
  earlier stages only through their `iter_*` functions.

## 5. Tests that pin them

`experiments/tests/`: `test_build_pqa.py`, `test_select_pqa.py`, `test_answerability_check.py`,
`test_check_policies.py`, `test_build_workload.py`. They pin each field's slot with hand-written values (a parser
that reads a field into the wrong slot would pass the count checks), the selection rule, the policy rules, and the
import checks. They run in `make test`.

**For `v2`:** `test_dataset_profile.py` (the two profiles, and that `v1`'s is the scripts' own constants),
`test_dataset_option.py` (every script's `--dataset` option, and that the default still means `v1`),
`test_select_pqa_v2.py`, `test_build_workload_v2.py` (R10 (v2) to R13, the unit merge, the read drops) and
`test_judge_references_v2.py`.

## 6. Silent failures to watch

- **A wrong field name** returns empty records with no error; that is why stop 2 exists.
- **PQA text in a tracked file** would break the licence. Keep every text-bearing output gitignored.
- **A row repaired by a script** would bypass the pre-registered rules; re-do it instead.
- **Both corpora are frozen** (`v1` 23 Oct, `v2` 16 Nov 2026). Re-running a build makes a new dataset version, not a
  fix, and needs an ADR.
- **The wrong version by default.** A script run by hand defaults to `v1`; a `make` target defaults to `v2`. Name the
  version when it matters.

## 7. Commit

`7c36acb` (checked 20 Nov 2026).
