# Plan — Embed the query once per Tier-1 miss

Design: design.md (approved 2026-11-29)

Rules for every step: `.claude/rules/execution.md`. Before any step that says **pressure**, run
`sysctl -n kern.memorystatus_vm_pressure_level` and write the level in the step's Result. Every such
step here is `citable: no`: `1` and `2` proceed (a `2` is named in the Result), `4` stops and reports.
`E` below means `docs/work/2026-11-29-embed-once/evidence/`. Never commit.

## Phase 1 — The Python test first, on today's code

- [x] 1.1 Write `rag/tests/test_embed_once.py` (design.md §3 "Tests", done condition 2).
  - Files: `rag/tests/test_embed_once.py` (new)
  - Contents:
    - `CountingEmbedding(BaseEmbedding)`: counts every `_get_query_embedding`, `_aget_query_embedding`
      and `_get_text_embedding` call, returns a fixed 768-value vector `Q`.
    - An in-memory `VectorStoreIndex(nodes=..., embed_model=counter)` built from `TextNode`s that
      already carry an `embedding` (zero calls at build; assert it). Each node has metadata
      `chunk_id`, `doc_id`, `ordinal`, `kind` (`product` or `policy`), `category`, and a
      `NodeRelationship.SOURCE` of `RelatedNodeInfo(node_id=<doc_id>)` (without it the `doc_id`
      filter returns nothing; design.md §3).
    - A fixture that monkeypatches `retrieve.OllamaEmbedding` (returns the counter),
      `retrieve.VectorStoreIndex` (an object whose `from_vector_store(vs, embed_model)` returns the
      prebuilt index), `store.get_vector_store` (returns a dummy) and `epoch.read` (returns 7). It
      wraps the index's `as_retriever` to count searches.
    - **Case A** (`product_id` = own product, category `c1`): the natural top k (`top_k=3`) holds two
      other products' chunks and no policy chunk; the own product has chunks ranked below them.
      Assert the search count is 2 and an own chunk replaced another product's.
    - **Case B**: the natural top k holds a `c2` policy chunk and other products' chunks, no own chunk,
      and the own product (category `c1`) and a `c1` policy exist. Assert the search count is 3, the
      own chunk is at index 0, and the `c1` policy replaced the `c2` one.
    - For each case, two tests: `retrieve.retrieve(q, top_k=3, product_id=...)` makes **exactly one**
      embedding call; `retrieve.retrieve(q, top_k=3, product_id=..., query_embedding=Q)` makes
      **zero**. Both return the same chunk ids.
    - Server tests: a fake `retrieve.retrieve(query, **kwargs)` that records its keyword arguments;
      a fake context with `add_callback(cb) -> True` and `abort(code, details)` that raises; and
      `generate.generate` monkeypatched as in `test_server_epoch.py`. Show: (i) `Retrieve` with a
      768-value `query_embedding` passes it as `query_embedding=`; (ii) with none, the keywords are
      exactly `{top_k, product_id}`; (iii) `Answer` with no `retrieved_chunk_ids` does the same for
      its fallback; (iv) a 3-value vector on either RPC aborts with `grpc.StatusCode.INVALID_ARGUMENT`.
  - Run: nothing yet
  - Pass: the file exists; `ruff check rag/tests/test_embed_once.py` is clean
  - Result: wrote rag/tests/test_embed_once.py (5 retrieve tests, 6 server tests); ruff clean.
- [x] 1.2 Baseline: run the suite on today's code and save it. **Pressure.**
  - Run: `make test 2>&1 | tee docs/work/2026-11-29-embed-once/evidence/baseline-make-test.txt`
  - Pass: every pytest failure is in `tests/test_embed_once.py`. The no-vector tests fail on the count,
    with **2** calls (case A) and **3** (case B). The vector tests fail with a `TypeError` on
    `query_embedding`. The server vector tests fail because `RetrieveRequest`/`AnswerRequest` has no
    field `query_embedding`. The search-count assertions (2 and 3) pass. Anything else failing: stop.
  - Result: pressure 1; 9 failed (all in test_embed_once.py), 111 passed; no-vector counts 2 (case A) and 3 (case B), search-count asserts passed; saved in evidence/baseline-make-test.txt.

## Phase 2 — Contract and stubs

- [x] 2.1 Add the two fields to the `.proto` (design.md §3 "Files").
  - Files: `contracts/rag/v1/rag.proto`
  - Change: `RetrieveRequest` gains `repeated float query_embedding = 4;`, `AnswerRequest` gains
    `repeated float query_embedding = 6;`. Comment on each: the query's `search_query: ` embedding
    from the frozen model, 768 values (interfaces.md §B v0.41, ADR-037); empty means the service
    embeds the query itself; on `AnswerRequest` it is used only by the fallback retrieval. The header
    line "Frozen: docs/interfaces.md §B (v0.8)" is left as it is.
  - Pass: `git diff contracts/` shows only these two fields and their comments
  - Result: git diff contracts/ shows only the two fields and comments (10 added lines).
- [x] 2.2 Regenerate both stubs.
  - Run: `make proto`
  - Pass: no SKIPPED line; `gateway/internal/ragpb/rag.pb.go` has `QueryEmbedding []float32` on both
    messages; `rag/src/rag/pb/rag/v1/rag_pb2.py` changed
  - Result: make proto ran, no SKIPPED; QueryEmbedding []float32 on both messages in rag.pb.go; rag_pb2.py regenerated. Both stub dirs are gitignored, so git status shows nothing.
- [x] 2.3 `make proto` is stable.
  - Run: `make proto && git status --short gateway/internal/ragpb rag/src/rag/pb`
  - Pass: the same files as after 2.2, and `git diff --stat` on them is identical to 2.2's
  - Result: second make proto: md5 of all 4 stub files identical to after 2.2 (git status cannot show it: stubs are gitignored).

## Phase 3 — RAG service

- [x] 3.1 `retrieve.py`: one `QueryBundle` per call.
  - Files: `rag/src/rag/retrieve.py`
  - Change: exactly design.md §3's `retrieve` and `_search` (signatures as written there). Import
    `QueryBundle` from `llama_index.core.schema`. The three helpers keep their signatures; widen the
    `query` hint to `str | QueryBundle` and pass `bundle`. Update the docstring of `fetch_by_ids` and
    any comment that says the gateway retrieves "concurrently with its embedding". `make_retriever`
    is untouched.
  - Pass: `ruff check rag` clean
  - Result: retrieve.py now builds one QueryBundle per call (new _search, query_embedding kwarg); ruff check clean.
- [x] 3.2 `server.py`: read, check and pass the vector.
  - Files: `rag/src/rag/server.py`
  - Change: `_vector(request, context) -> list[float] | None` as in design.md §3, using
    `config.EMBEDDING_DIM` and `context.abort(grpc.StatusCode.INVALID_ARGUMENT, ...)`. Called first in
    `Retrieve` and in `Answer` (after `epoch.read()`, before any chunk text). Both build
    `kwargs = {"top_k": top_k, "product_id": request.product_id}` and add `query_embedding=vec` only
    when `vec is not None`. Fix the `Answer` comment about the gateway retrieving "concurrently".
  - Pass: `ruff check rag` clean
  - Result: server.py: _vector helper (INVALID_ARGUMENT on wrong length), passed to Retrieve and Answer fallback only when present; ruff check clean.
- [x] 3.3 The Python tests pass. **Pressure.**
  - Run: `make test`
  - Pass: `tests/test_embed_once.py` all pass; every other test passes as before; exit 0
  - Result: pressure 1; make test exit 0: Go 120 passed, Python 1905 passed, test_embed_once.py 11 passed.

## Phase 4 — Gateway

- [x] 4.1 `ragclient`: the vector methods.
  - Files: `gateway/internal/ragclient/retrieve.go`, `gateway/internal/ragclient/answer.go`
  - Change: `RetrieveWithVector` and `AnswerWithVector` with design.md §3's signatures, holding
    today's bodies plus `QueryEmbedding: vec`. `Retrieve` and `Answer` become one-line delegates with
    `nil`. Doc comments name interfaces.md §B v0.41 and ADR-037; drop "concurrently with its
    embedding" from `Answer`'s comment.
  - Pass: `cd gateway && go build ./...` succeeds
  - Result: added RetrieveWithVector and AnswerWithVector; Retrieve and Answer delegate with nil; go build ./... ok.
- [x] 4.2 `handler.go`: embed, then retrieve.
  - Files: `gateway/internal/httpapi/handler.go`
  - Change: replace the "Embed and retrieve CONCURRENTLY" block with design.md §3's serial code:
    remove the `sync.WaitGroup`, both goroutines and the `sync` import. The comment says the two are
    serial because the embedding runner serves one slot (ADR-037), that `t_embed_ms` and
    `t_overlap_ms` no longer overlap, and that an embed failure retrieves by text. In the coalesced
    closure, `h.RAG.Answer(...)` becomes `h.RAG.AnswerWithVector(ctx, req.Question, vec, topKServerDefault, retrievedIDs, req.ProductID)`.
    Nothing else in the file changes.
  - Pass: `cd gateway && go build ./... && go vet ./internal/httpapi/` succeed
  - Result: handler.go embeds then retrieves serially, sync import and goroutines gone, Answer closure uses AnswerWithVector; build and vet ok (renamed locals got/retrieveErr because r is the http request).
- [x] 4.3 `harness_test.go` (scaffolding, design.md §2 note): record the vector.
  - Files: `gateway/internal/httpapi/harness_test.go`
  - Change: `retrieveCall` and `answerCall` gain `vector []float32`, filled with a copy of
    `req.GetQueryEmbedding()` in the fake `Retrieve` and `Answer`. No check is added, removed or
    loosened.
  - Pass: `git diff gateway/internal/httpapi/harness_test.go` shows only the two fields and the two
    fills
  - Result: harness_test.go diff: two vector fields and two fills only; go vet ok.
- [x] 4.4 `ragclient/vector_test.go`.
  - Files: `gateway/internal/ragclient/vector_test.go` (new, package `ragclient`)
  - Tests, using `fakeRagServiceClient` and `fakeAnswerClient` as they are:
    `TestRetrieveWithVectorSendsTheVector`, `TestRetrieveSendsNoVector`,
    `TestAnswerWithVectorSendsTheVector`, `TestAnswerSendsNoVector`. The vector is compared value by
    value; a `nil` vector gives `len(GetQueryEmbedding()) == 0`.
  - Pass: written
  - Result: added ragclient/vector_test.go with the four named tests; go vet ok.
- [x] 4.5 `httpapi/embed_once_test.go`.
  - Files: `gateway/internal/httpapi/embed_once_test.go` (new)
  - Tests (done condition 1):
    - `TestEveryTier1MissEmbedsOnce`: the ten rows of `TestConfigurationPaths` (copied as a new
      table; nothing in `config_paths_test.go` changes), with its set-up: `seedConfigPathEntries`,
      `embedFresh(cpFresh)`, the three `learn` calls and the five questions. For each row: the
      embedder's call count equals the number of records whose `cache` is not `TIER1_HIT` in
      configurations 3, 3′, 4 and 5, and is 0 in 1 and 2. Every `retrieveCalls()` and `answerCalls()`
      entry in 3–5 carries 768 values, each equal to `float32(v)` of the vector the fake embedder
      holds for **that call's own question**; in 1 and 2 none carries a vector.
    - `TestAnswerFallbackCarriesTheVector`: `hs.rag.failRetrieve(...)`, a fresh question; the one
      `answerCalls()` entry has no `retrievedIDs` and carries that question's vector.
    - `TestEmbedFailureRetrievesByText`: `hs.embedder.failEverything()`; 200 `MISS`; the one
      `retrieveCalls()` entry has the question and no vector; the record's `retrieved_chunk_ids` is
      non-null and `dataset_epoch` equals `testEpoch`.
  - Pass: written
  - Result: added httpapi/embed_once_test.go (TestEveryTier1MissEmbedsOnce over the ten rows, TestAnswerFallbackCarriesTheVector, TestEmbedFailureRetrievesByText); go vet ok.
- [x] 4.6 The Go tests pass.
  - Run: `make test-go`
  - Pass: exit 0; the seven new tests ran and passed (`go test -v` lines or the package summary);
    `TestConfigurationPaths` and `TestEmbedFailureDegradesToMiss` pass unchanged
  - Result: make test-go all ok; the seven new tests pass (verbose run), TestConfigurationPaths (10 rows) and TestEmbedFailureDegradesToMiss pass unchanged.

## Phase 5 — The live vector check

- [x] 5.1 `ragclient/seam_vector_live_test.go`.
  - Files: `gateway/internal/ragclient/seam_vector_live_test.go` (new, package `ragclient_test`)
  - Contents: `TestSeamVector`, skipped unless `RAG_SEAM_ADDR` is set, then strict like `TestSeam`
    (a missing Redis, Ollama or pin is a failure). Same read-only Redis oracle and preflight as
    `TestSeam`. It embeds with `embed.New(getenv("OLLAMA_BASE_URL", "http://localhost:11434"), embed.Model)`
    and re-uses `powerQuery`, `policyQuery`, `spliceDoc` and `checkAligned` from `seam_live_test.go`.
    Subtests `power`, `power-scoped`, `policy`, `policy-scoped`: `Retrieve` and `RetrieveWithVector`
    (same question, the gateway's vector) give equal `ChunkIDs` and `Texts`, both pass
    `checkAligned`, and every `|score_text − score_vector| ≤ 1e-6`; log the largest difference.
    `crossed`: first require `Retrieve(powerQuery)` and `Retrieve(policyQuery)` to differ in
    `ChunkIDs`, then `RetrieveWithVector(powerQuery, vec(policyQuery))` must equal
    `Retrieve(policyQuery)` in `ChunkIDs`.
  - Pass: `cd gateway && go vet ./internal/ragclient/` succeeds, and `make test-go` shows it skipped
  - Result: added ragclient/seam_vector_live_test.go (power, power-scoped, policy, policy-scoped, crossed); go vet ok, shows SKIP without RAG_SEAM_ADDR.
- [x] 5.2 Makefile target `seam-vector-check`.
  - Files: `Makefile`
  - Change: a new target after `seam-check`, with a `##` help line ("Item 7.0: Retrieve with the
    gateway's vector returns the text path's chunks, oracle = Redis (NOT a measurement)"), added to
    `.PHONY`. Its start-up block is **copied** from `seam-check` (same `SEAM_*` variables, port
    guard, own `rag.server`, trap), not shared. It runs
    `go test -count=1 -v -run '^TestSeamVector$$' ./internal/ragclient/` with `RAG_SEAM_ADDR` and
    `REDIS_URL`, requires `--- PASS` for `TestSeamVector` and each of its five subtests, and fails on
    `--- SKIP`, `no tests to run` or `(cached)`. `seam-check` itself is not edited.
  - Pass: `make help` lists it; `git diff Makefile` touches no existing target
  - Result: added seam-vector-check after seam-check (startup block copied) and to .PHONY; make help lists it; only the .PHONY line changed among existing lines.
- [x] 5.3 Done condition 3, first run. **Pressure.**
  - Run: `SEAM_LOG=docs/work/2026-11-29-embed-once/evidence/seam-check.log make seam-check`
  - Pass: `PASS — texts aligned with chunk_ids on L1-L3, splice fired, shift rejected`
  - Result: pressure 1; make seam-check PASS (L1-L3 aligned, splice fired, shift rejected); log in evidence/seam-check.log.
- [x] 5.4 Done condition 4, first run. **Pressure.**
  - Run: `SEAM_LOG=docs/work/2026-11-29-embed-once/evidence/seam-vector-check.log make seam-vector-check`
  - Pass: the target prints PASS; the log shows all five subtests passing and the largest score
    difference
  - Result: pressure 1; make seam-vector-check PASS, five subtests pass, largest score difference 0 in all four equality cases; log in evidence/seam-vector-check.log.

## Phase 6 — Docs

- [x] 6.1 ADR-037.
  - Files: `docs/decisions.md`
  - Change: an index-table row after ADR-036, and an entry after ADR-036's, in its format.
    Title: "The gateway embeds each question once and passes the vector to retrieval".
    Line 2: `**Decided (method)** · 2026-11-29 · the author, by approving the design of the trail
    docs/work/2026-11-29-embed-once/ · super-plan item 7.0; ADR-003, ADR-025, ADR-036;
    contracts/interfaces.md §B, §H (v0.41)`. Bullets, from design.md §1–§3: the embedding runner
    serves one slot (measured 2026-10-31), so the gateway sends less work instead of more in
    parallel; today a miss embeds 2–4 times (evidence/baseline-make-test.txt: 2 and 3 in the
    service); the gateway embeds once in configurations 3, 3′, 4 and 5 and sends the vector to
    `Retrieve` and `Answer`; the service builds one `QueryBundle` per RPC and embeds at most once
    when given none; configurations 1 and 2 keep the text path (I16); a failed embedding retrieves by
    text; a vector not 768 long is refused. Last bullet: `**Invalidates:** none — no run_id. The
    hits, misses, causes and false hits of the seven runs in experiments/results/ stand (done
    conditions 3 and 4); their t_embed_ms, t_overlap_ms and t_total_ms do not pool with any run after
    this change.`
  - Pass: `grep -n "ADR-037" docs/decisions.md` shows the row and the heading
  - Result: ADR-037 row (line 79) and entry (line 2910) added to docs/decisions.md.
- [x] 6.2 `interfaces.md` v0.41.
  - Files: `docs/contracts/interfaces.md`
  - Change: (a) line 3: `Draft v0.41`, revised 2026-11-29; (b) §B proto block: the two fields with
    `// v0.41 — see below`; (c) §B, after the `retrieved_chunk_ids (v0.7)` rule, a
    `**query_embedding (v0.41).**` rule: what it is, empty means the text path exactly, used by
    every search of the RPC, `Answer` uses it only for the fallback, wrong length is
    `INVALID_ARGUMENT`, configurations 1 and 2 never send it; (d) §H `t_*_ms` row: from v0.41
    `t_embed_ms` and `t_overlap_ms` are serial in configurations 3–5 and `t_overlap_ms` holds no
    embedding there, while in 1 and 2 it holds the service's one embedding; (e) in the
    `t_generate_ms` row item (v) and the `entered_band` row, mark the "run concurrently" wording as
    true before v0.41 only; (f) Versioning: `Current version: v0.41`, and a v0.41 row placed above
    the v0.40 row (where v0.40 was placed), naming ADR-037, item 7.0 and this trail, and saying that
    a log from before v0.41 must not share a latency figure with one after.
  - Pass: `grep -n "v0.41" docs/contracts/interfaces.md` shows (a)–(f)
  - Result: interfaces.md at v0.41: header, both proto fields, query_embedding rule, t_*_ms row, entered_band and t_generate_ms wording, version line and v0.41 row above v0.40.
- [x] 6.3 `architecture.md`: the Tier-2 flow line.
  - Files: `docs/architecture.md`
  - Change: `httpapi → embed ∥ ragclient.Retrieve → …` becomes `httpapi → embed → ragclient.Retrieve(vec) → …`;
    change any other "concurrently with the embedding" in the file the same way.
  - Pass: `grep -n "∥" docs/architecture.md` no longer shows the embed line
  - Result: architecture.md: both Tier-2 flow lines now read embed -> ragclient.Retrieve(vec); no remaining ∥.

## Phase 7 — Run and verify

- [x] 7.1 `make verify`. **Pressure.**
  - Run: `make verify`
  - Pass: no FAIL; any SKIPPED target listed by name
  - Result: pressure 2 (yellow, citable: no); make verify exit 0, no FAIL, no SKIPPED (Go ok, rag 120 passed, 1905 passed); log in evidence/verify.txt.
- [x] 7.2 Done condition 1 — gateway, one call.
  - Run: `make test-go`
  - Pass: exit 0, with `TestEveryTier1MissEmbedsOnce` (all ten rows),
    `TestAnswerFallbackCarriesTheVector` and `TestEmbedFailureRetrievesByText` passing
  - Result: make test-go exit 0; TestEveryTier1MissEmbedsOnce (10 rows), TestAnswerFallbackCarriesTheVector and TestEmbedFailureRetrievesByText pass (13 PASS lines).
- [x] 7.3 Done condition 2 — RAG service. **Pressure.**
  - Run: `make test`
  - Pass: `tests/test_embed_once.py` passes; `E/baseline-make-test.txt` exists and shows counts 2 and 3
  - Result: pressure 2 (yellow, citable: no); make test exit 0 (120 and 1905 passed); test_embed_once.py 11 passed; baseline shows counts 2 and 3.
- [x] 7.4 Done condition 3 — text path unchanged, live. **Pressure.**
  - Run: `SEAM_LOG=docs/work/2026-11-29-embed-once/evidence/seam-check-final.log make seam-check`
  - Pass: PASS line as in 5.3
  - Result: pressure 2 (yellow, citable: no); make seam-check PASS; evidence/seam-check-final.log.
- [x] 7.5 Done condition 4 — vector path, live. **Pressure.**
  - Run: `SEAM_LOG=docs/work/2026-11-29-embed-once/evidence/seam-vector-check-final.log make seam-vector-check`
  - Pass: PASS, five subtests, largest score difference ≤ 1e-6
  - Result: pressure 2 (yellow, citable: no); make seam-vector-check PASS, five subtests, largest score difference 0; evidence/seam-vector-check-final.log.
- [x] 7.6 Done condition 5 — contract.
  - Run: `grep -n "ADR-037" docs/decisions.md; grep -n "Draft v0.41\|Current version: v0.41" docs/contracts/interfaces.md; make proto && git status --short gateway/internal/ragpb rag/src/rag/pb`
  - Pass: both greps print; the status lists the same files as in 2.2, and `git diff --stat` on
    them is unchanged by this second `make proto`
  - Result: both greps print; second make proto leaves all four stub files byte-identical (md5); git status on them is empty because the stub dirs are gitignored.
- [x] 7.7 Done condition 6 — no existing test edited.
  - Run: `git diff --stat -- $(git ls-files 'gateway/*_test.go' 'rag/tests/*.py' 'experiments/tests/*.py')`
  - Pass: lists only `gateway/internal/httpapi/harness_test.go` (new files are untracked, so they
    do not appear); 7.1 already showed `make verify` exits 0
  - Result: git diff --stat over pre-existing test files lists only gateway/internal/httpapi/harness_test.go (4 insertions, 1 deletion).
- [x] 7.8 **STOP.** The executor reports. The main session re-runs `make verify` and done conditions
  1–6 itself. The author commits.
  - Result: STOP: all steps 1.1 to 7.7 done; main session re-runs make verify and conditions 1-6, the author commits.

## Phase 8 — The main session's re-check (2026-11-29)

- [x] 8.1 Re-run `make verify` and done conditions 1–6 (execution.md). **Pressure.**
  - Result: pressure 2 throughout (citable: no). make verify exit 0 (rag 120 passed, experiments 1905 passed; Go cached, so the 7 new tests and TestConfigurationPaths / TestEmbedFailureDegradesToMiss re-run with -count=1: all PASS). seam-check PASS; seam-vector-check PASS, 5 subtests, largest score difference 0, crossed followed the vector. ADR-037 and v0.41 present; the 4 stubs md5-identical after a second make proto. Only harness_test.go among old tests changed. Logs: evidence/recheck-*.
- [x] 8.2 Fix the Tier-2 latency wording in `docs/architecture.md` (line 228): "the slower of embed and retrieve" became "embed plus retrieve (serial since ADR-037; the retrieve no longer embeds)".
  - Result: done; found in the re-check, the executor had changed the flow column of that row but not its latency column.
- [x] 8.3 Reword done condition 5 in `design.md` §1: the stubs are checked by md5, because both stub folders are gitignored.
  - Result: done, with a line under Status:.
