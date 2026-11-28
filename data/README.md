# data/

Corpus snapshots. **The Amazon-derived contents are gitignored**, because redistribution of
Amazon-PQA is not granted (`docs/data-card.md` §1). Commit a download+build script and a hash
manifest, never the raw data.

**Tracked (the only exceptions):**

- `dev-v0/`, written by the author.
- `policies-v1/` and `policies-v2/`, the author-written policy documents (ADR-012, ADR-035).
- Hash and record files with no PQA text: `pqa-manifest*.json`, `pqa-selection*.json`,
  `v1-freeze.json`, `v2-freeze.json`, `workload-manifest.json`, `workload-v2-manifest.json` and
  `update-set-manifest.json`.

**Work runs on `v2`** (since 2026-11-16, ADR-035). `v2` holds all of `v1`'s files unchanged and adds
five departments. `v1` stays frozen, and **`v1` and `v2` numbers are never pooled.**

The Makefile and the RAG service use `v2` unless `DATASET_VERSION` says otherwise. A `v1` command
needs `DATASET_VERSION=v1`. `make test` pins `v1` by itself.

| | `v1` | `v2` |
| :--- | ---: | ---: |
| Departments | 4 | 9 |
| Corpus files (products + policies) | 164 (152 + 12) | 302 (277 + 25) |
| Chunks | 539 | 997 |
| Workload queries | 1,274 | 2,759 |
| Frozen | 2026-10-23, G1 recorded as failed (ADR-014, ADR-015) | 2026-11-16, all five gate criteria pass |

## Corpora

| Dir | Status |
| :--- | :--- |
| `v2/` | **Current frozen corpus.** Gated by `data-card.md` §7, results in §8. Checked by `make corpus-verify` (files) and `make corpus-index-check` (Redis). |
| `v1/` | **Earlier frozen corpus,** kept unchanged. Same two checks, with `DATASET_VERSION=v1`. |
| `policies-v2/` | Tracked source of `v2`'s 25 policy documents (`v1`'s 12 byte for byte, plus 13 new). Checked by `make policy-check`. Not a dataset version. |
| `policies-v1/` | Tracked source of `v1`'s 12 policy documents. Checked by `DATASET_VERSION=v1 make policy-check`. Not a dataset version. |
| `v1-draft/`, `v2-draft/` | Build inputs and working files (selected products, workload layers, gate outputs). **Gitignored.** `v1-draft/pqa/` is also where `make pqa-build` writes. |
| `raw/` | Downloaded PQA and ePQA source files. **Gitignored, never tracked.** |
| `dev-v0/` | **Retired 2026-10-29.** Kept for history, and because `make demo` and `make demo-reset` still use it (a follow-up). **Not citable in any result.** |

## Files

| File | What it is |
| :--- | :--- |
| `workload-v2.json`, `-validation`, `-test` | The current workload and its two splits. **Gitignored**; `workload-v2-manifest.json` holds their hashes. |
| `workload-v1.json`, `-validation`, `-test` | The `v1` workload. **Gitignored**; `workload-manifest.json` holds their hashes. |
| `update-set-v1.json` | The 20 labelled edits (10 `substantive`, 10 `cosmetic`, `data-card.md` §5). The name says `v1`, but the edited chunks exist unchanged in `v2`. **Gitignored**; `update-set-manifest.json` holds its hash. Checked by `make update-set-verify`. |
| `dataset-epoch`, `dataset-epoch.lock` | The dataset epoch (ADR-008) and its lock. **Gitignored**, local state. `make ingest` and every edit advance the epoch. |

See `docs/data-card.md` for sources, licensing, schemas and why there is more than one corpus.
