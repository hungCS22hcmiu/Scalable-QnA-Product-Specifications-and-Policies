# Deliverables — Embed the query once per Tier-1 miss

Closed 2026-11-29 · super-plan item 7.0 · ADR-037 · `interfaces.md` v0.41 · commit `ffa4bdb`

## What shipped

- In configurations 3, 3′, 4 and 5 the gateway embeds the question once, then calls `Retrieve` with the
  vector, and sends the same vector to `Answer` for its fallback retrieval. Embed and retrieve are now serial.
- The RAG service builds one `QueryBundle` per RPC and gives it to every search (the natural search, the
  refill or the splice, and the category swap). With a vector it embeds nothing; without one it embeds once.
  A vector that is not 768 long is refused with `INVALID_ARGUMENT`.
- Configurations 1 and 2 keep the text path (I16), and a failed gateway embedding retrieves by text.
- Contract: `query_embedding` on `RetrieveRequest` (field 4) and `AnswerRequest` (field 6); §B and §H at v0.41.
- A new live check, `make seam-vector-check`. 7.0's "Done when" names `make seam-check`, but its test file
  may not be edited, so the vector comparison has its own test and target. `make seam-check` still passes
  unchanged.

## Files changed

- Contract and stubs: `contracts/rag/v1/rag.proto`; the stubs from `make proto` (gitignored).
- Gateway: `ragclient/retrieve.go`, `ragclient/answer.go`, `httpapi/handler.go`, `httpapi/harness_test.go`
  (scaffolding: two `vector` fields).
- RAG service: `rag/src/rag/retrieve.py`, `rag/src/rag/server.py`.
- New tests: `httpapi/embed_once_test.go`, `ragclient/vector_test.go`, `ragclient/seam_vector_live_test.go`,
  `rag/tests/test_embed_once.py`.
- `Makefile` (`seam-vector-check`); `docs/decisions.md`, `docs/contracts/interfaces.md`, `docs/architecture.md`.

## How it was verified

The main session's own re-check, 2026-11-29, pressure 2 (yellow) throughout, all `citable: no`.

- `make verify` → exit 0. Lint clean; rag 120 passed, experiments 1905 passed; no SKIPPED target.
- DC1 → `make test-go`, plus the new tests re-run with `-count=1`. `TestEveryTier1MissEmbedsOnce` (10 rows),
  `TestAnswerFallbackCarriesTheVector`, `TestEmbedFailureRetrievesByText` and the four `ragclient` vector
  tests pass. `TestConfigurationPaths` and `TestEmbedFailureDegradesToMiss` pass unchanged.
- DC2 → `make test`. `test_embed_once.py` passes (11 tests); the baseline on the old code is in
  `evidence/baseline-make-test.txt`.
- DC3 → `make seam-check` → PASS (`evidence/recheck-seam-check.log`).
- DC4 → `make seam-vector-check` → PASS, five subtests (`evidence/recheck-seam-vector-check.log`).
- DC5 → ADR-037 row and entry; `interfaces.md` at v0.41; the md5 of the four stubs is unchanged by a second
  `make proto`.
- DC6 → `git diff --stat` over old test files lists only `harness_test.go` (4 insertions, 1 deletion).

## Numbers

- **Embedding calls inside the RAG service before this task:** 2 (case A: natural + refill) and 3 (case B:
  natural + splice + swap). From a unit test with an in-memory index and a fake embedder: no corpus, no
  configuration, pressure 1, functional, `citable: no`. After the task: 0 with a vector, 1 without.
- **Vector path against text path, live:** largest score difference 0 on four cases (power and policy
  questions, unscoped and scoped). The crossed case returned the policy question's chunks. Corpus `v2` (the
  one Redis holds), the retrieval service only, no gateway configuration, pressure 1 and 2, `citable: no`.
- **No latency number.** The latency effect belongs to Phase 7 (items 7.1 and 7.2).

## Deferred and follow-ups

- Phase 7 measures what serial embed-then-retrieve does to hit-path latency. No run before `ffa4bdb` may
  share a `t_embed_ms`, `t_overlap_ms` or `t_total_ms` figure with one after (ADR-037, `Invalidates:`).
- Re-run `make seam-vector-check` beside `make seam-check` after any retrieval or LlamaIndex change.
- Pre-existing, not this task: `ruff format --check` flags `rag/src/rag/config.py`. `seam_live_test.go` calls its
  pin "v1's", but the corpus in Redis is now `v2`, which also holds the pin.
- Item 6.2 resumes at plan step 3b. It is the active task again.
