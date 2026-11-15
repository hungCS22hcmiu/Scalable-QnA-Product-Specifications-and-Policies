# Codebase docs — the code, folder by folder

**For:** a reader who has the code open and wants the logic of each package, file and function.
**Checked against:** `4c1affe` (14 Nov 2026); every doc below names it in its header.
**Read after:** the system docs (`../README.md`, reading-map rows 1–15). They explain *why* a mechanism exists;
these files explain the code that does it, and link back for the reason.

One doc per **Go package**, and one per **group of Python modules or scripts** with one job. Inside each doc,
**one section per source file**, and in it a short explanation of the logic of each important type and function.
Each doc's header names the commit it describes.

```
Codebase/
├── gateway/        one doc per package in gateway/cmd and gateway/internal
├── rag/            the Python RAG service, rag/src/rag/, in three groups
├── experiments/    experiments/scripts/ and experiments/k6/, in six groups
├── contracts.md    contracts/: the gRPC schema and the shared test cases
└── ui.md           ui/: the demo page
```

## 1. `gateway/` — the Go gateway (`gateway/cmd/`, `gateway/internal/`)

| Doc | Source files | Explain especially |
| :--- | :--- | :--- |
| [`cmd-gateway.md`](gateway/cmd-gateway.md) | `cmd/gateway/main.go` | How the parts are wired. Every environment variable, its default and its refusal rule (`REUSE_TAU`, `REUSE_THETA`, `SUPPORT_GATE`, `LANE_SIGMA`/`LANE_SIGMA_HI`, `SCOPE_ARM`/`REUSE_TAU_P`, `CACHE_CAPACITY`, `CONFIG_ID`, `MUTATION`, `OLLAMA_NUM_PARALLEL`, `DATASET_EPOCH_FILE`). The wait for `idx:cache`. Shutdown order, the 60 s wait for requests in flight, and the last line `gateway: run ended cleanly` |
| [`httpapi.md`](gateway/httpapi.md) | `handler.go`, `cascade.go`, `invalidate.go`, `browse.go`, `types.go` | `Ask` step by step, with **every exit path** (413, 400, hit, miss, shed). The cascade is Tier 2's plumbing, while `reuse/` makes the decision. Write-back, the NO_ANSWER return and the epoch check. `POST /invalidate`. The demo endpoints. The request and response types |
| [`reuse.md`](gateway/reuse.md) | `lane.go`, `rule.go`, `gate.go`, `support.go`, `support_numeric.go`, `cause.go`, `scope.go` | The decision itself: the lane and the namespace (the vote, ADR-028), `DecideNamespace`, the logged containment (`Decide`, ADR-019), `Judge` and the order of causes, the lexical and numeric arms, the scope arm (off). Why the package has no I/O |
| [`cache.md`](gateway/cache.md) | `key.go`, `normalize.go`, `store.go`, `tier2.go`, `capacity.go`, `purge.go`, `entry.go`, `entry_id.go`, `docmeta.go` | The Tier-1 key and `Normalize`, including the collision note. Reads and writes of both tiers. The namespace-scoped KNN. The LRU trim and the purge scripts. Entry IDs. Document metadata. It never decides reuse |
| [`deps.md`](gateway/deps.md) | `deps.go`, `epoch.go` | The one writer goroutine. Registration. The copy-on-write tombstone set. `Invalidate` and `InvalidateWait`, and the purge steps. The epoch reader and the late check |
| [`admission.md`](gateway/admission.md) | `pool.go` | The permit pool and its bounded queue. When it sheds. What its numbers mean (ADR-003) |
| [`coalesce.md`](gateway/coalesce.md) | `coalesce.go` | How identical questions in flight share one generation, and what is not shared |
| [`embed.md`](gateway/embed.md) | `client.go` | The query embedding over `/api/embed`, and the `search_query:` prefix |
| [`ragclient.md`](gateway/ragclient.md) | `client.go`, `retrieve.go`, `answer.go`; the generated `ragpb/` | The gRPC client. `Retrieve` and `Answer` (with `no_answer`). `texts` aligned with `chunk_ids`. The two live tests (`make seam-check`, `make support-check`) |
| [`telemetry.md`](gateway/telemetry.md) | `evallog.go` | The evaluation record, field by field (`interfaces.md` §H). Why no field uses `omitempty`. How it is written |
| [`catalog.md`](gateway/catalog.md) | `catalog.go` | A read-only product list for the demo page. Never on a measured path |
| [`testredis.md`](gateway/testredis.md) | `testredis.go` | The throwaway Redis that Go tests use (port 6390), and why the live server is never touched |

`cmd/gateprobe`, an offline Tier-2 probe, is explained with the other trial tools in
[`experiments/tier2-trial-tools.md`](experiments/tier2-trial-tools.md).

## 2. `rag/` — the Python RAG service (`rag/src/rag/`)

| Doc | Source files | Explain especially |
| :--- | :--- | :--- |
| [`ingestion.md`](rag/ingestion.md) | `config.py`, `chunkid.py`, `embedding.py`, `store.py`, `ingest.py`, `docmeta.py` | JSON → chunks → vectors → `idx:corpus`. The chunk-ID scheme. The index schema. The `search_document:` prefix. The wait until the index is complete. `make docmeta` |
| [`serving.md`](rag/serving.md) | `server.py`, `retrieve.py`, `generate.py`, `cli.py` | The gRPC server, its cancel and shutdown paths. `retrieve()` with product scoping in three steps (ADR-020, ADR-021). `fetch_by_ids`. `Answer`, the prompt and the NO_ANSWER fallback (ADR-029). The `rag ask` CLI |
| [`edit-and-epoch.md`](rag/edit-and-epoch.md) | `edit.py`, `epoch.py` | The order of an edit: embed, write, advance the epoch, post. The epoch file and its lock (ADR-008) |

## 3. `experiments/` — scripts that build data, run the system and score it

| Doc | Source files | Explain especially |
| :--- | :--- | :--- |
| [`data-build.md`](experiments/data-build.md) | `build_pqa.py`, `select_pqa.py`, `answerability_check.py`, `check_policies.py`, `build_workload.py` | From raw PQA to the frozen JSON corpus and workload; what each script checks; which `make` target runs it |
| [`gate-and-freeze.md`](experiments/gate-and-freeze.md) | `corpus_gate.py`, `freeze_corpus.py` | G1–G5, one by one. How the freeze records hashes and refuses a mismatch |
| [`envelope-and-load.md`](experiments/envelope-and-load.md) | `env_check.py`, `loadgen_footprint.py`, `load_burst.py`, `verify_admission.sh`, `k6/ask.js`, `k6/mu_hit.js` | How `env-check` reads the live runner (argv, `/props`, its environment). The load generator and its own footprint. The μ_hit probe |
| [`invalidation-tools.md`](experiments/invalidation-tools.md) | `update_set.py`, `update_set_check.py`, `score_update_set.py`, `epoch_race_check.py`, `cache_reset.py` | The update set, the live check, the completeness and precision score, the epoch race check, and the measured-run reset |
| [`runs-and-judge.md`](experiments/runs-and-judge.md) | `replay.py`, `run_manifest.py`, `judge.py`, `judge_references.py`, `label_ablation.py`, `noise_floor.py`, `raw_archive.py`, `make_figures.py`, `figures_clean_check.sh`, `experiments/judge/` | How a run is sent, checked, judged, archived and drawn (Phase 5). Which `make` target runs each step |
| [`tier2-trial-tools.md`](experiments/tier2-trial-tools.md) | `scope_trial.py`, `scope_calibrate.py`, `prompt_probe.py`, `gateway/cmd/gateprobe` | The 6.0a trial's tools: the adoption verdict, τ_P's calibration, the prompt probe, and the offline routing and embedding checks |

## 4. Shared files and the demo page

| Doc | Source files | Explain especially |
| :--- | :--- | :--- |
| [`contracts.md`](contracts.md) | `contracts/rag/v1/rag.proto`, `contracts/normalize/cases.json`, `contracts/scope/cases.json` | The gRPC messages (§B). The test cases that Go and Python both read, so both languages normalise and tokenise alike |
| [`ui.md`](ui.md) | `ui/src/` (`main.jsx`, `api.js`, `Counters.jsx`, `pages/`) | The demo page: which endpoints it calls (`/products`, `/stats`, `/ask`), and what it shows |

## 5. A template for every codebase doc

1. **Purpose.** What the package is for, and which part of the thesis it serves (C1, C2, S1/S2, or none).
2. **Boundaries.** What it may import and what it must not do (`docs/architecture.md` §2).
3. **Files.** One section per source file. For each important type or function:
   - what it does, with its inputs and outputs;
   - its logic, step by step;
   - what happens on an edge case or an error;
   - why it is written that way, with the ADR or trail that decided it.
4. **Callers and callees.** Who calls it, and what it calls.
5. **Tests that pin it.** The test names, and what each one guarantees.
6. **Silent failures to watch.** What could go wrong with no error. This project's typical bug is a
   plausible wrong number.
7. **The commit** the doc describes.

Do not repeat a system doc. If `Tier 2.md` already explains why a check exists, the codebase doc explains
the code that does it and links to the reason.
