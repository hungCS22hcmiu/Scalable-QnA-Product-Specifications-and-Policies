# Embed the query once per Tier-1 miss

Status: opened 2026-11-29 · spec approved 2026-11-29 · design approved 2026-11-29 · plan approved 2026-11-29
§3 changed §1–§2 (2026-11-29): at most three searches per Retrieve, not four (refill and swap exclude each other), so condition 2 tests two cases; the live vector check is a new target; conditions renumbered 1–6; §2 lists the new files.
Plan stage changed §1 and §3 (2026-11-29): condition 2 calls the real `retrieve.retrieve` with fakes in place of `_search`, so its baseline can run on today's code; conditions 3–4 follow execution.md for `citable: no` (yellow allowed and noted, red stops).
Re-check changed §1 (2026-11-29): condition 5 checks the stubs by md5, because both stub folders are gitignored and `git status` shows nothing (found by the executor at 2.3).
Super-plan item: 7.0 — Embed the query once per Tier-1 miss

## 1. Spec

**The change.** The gateway embeds the question once and sends that vector to `Retrieve` (and to
`Answer`'s fallback retrieval), and the RAG service uses a vector it is given, or embeds at most once
per RPC when it is given none, so every Tier-1 miss makes exactly one embedding call.

The item says the miss embeds twice today. It is worse. Since ADR-025 every request carries a
`product_id`, and a product-scoped `retrieve.retrieve` runs the natural search plus up to two more:
the refill (only when the natural top k holds no policy chunk) or the splice and the category swap
(the swap only when it holds a policy chunk). Each `as_retriever(...).retrieve(query)` builds a new
`QueryBundle` with no embedding, so each search embeds the query again (llama-index-core 0.14.23,
`VectorIndexRetriever._retrieve`). So a Tier-1 miss in configurations 3–5 embeds 2 to 4 times today,
and 1 to 3 times in configurations 1 and 2. Reasoned from the code; done condition 2 measures it.

**Done conditions.**

1. **Gateway.** A new `httpapi` test, on the rows of `TestConfigurationPaths`, shows: in
   configurations 3, 3′, 4 and 5 the fake embedder is called once per Tier-1 miss and never on a
   Tier-1 hit; every `Retrieve` and every `Answer` the fake RAG service receives carries the vector of
   **its own** question (768 values, each equal to the float32 of what the embedder returned); in
   configurations 1 and 2 none carries a vector. When `Retrieve` fails, `Answer` still carries the
   vector. When the embedder fails, the request is 200 `MISS`, `Retrieve` carries no vector, and the
   record still has `retrieved_chunk_ids` and `dataset_epoch`. Run: `make test-go` → PASS.
2. **RAG service.** A new `rag/tests/test_embed_once.py`, on an in-memory index with a counting fake
   embedding model, runs `retrieve.retrieve` (index and model replaced by the fakes) on two cases: (A) a policy-free top k that holds another
   product's chunks (natural + refill), (B) a top k with a foreign-category policy and no chunk of the
   asked product (natural + splice + swap). Each case first asserts the extra searches really fired.
   With a vector: **zero** embedding calls. Without: **exactly one**. Run once on today's code first,
   it must fail with counts 2 and 3, saved in `evidence/`. The same file shows `server.py` passes the
   request's vector to `retrieve.retrieve` (Retrieve and Answer's fallback), passes nothing for an
   empty one, and refuses a vector that is not 768 long with `INVALID_ARGUMENT`. Run: `make test` → PASS.
3. **Text path unchanged, live.** `make seam-check` prints PASS with no change to its test or target,
   after the Python refactor. `citable: no`: the pressure level is recorded, yellow is allowed and
   noted, red stops.
4. **Vector path, live.** `make seam-vector-check` prints PASS. For each of four cases (the power and
   policy questions of `seam_live_test.go`, each unscoped and scoped to `product-laptops-b07k238ls2`),
   `RetrieveWithVector` with the vector from the gateway's own `embed.Client` returns the same
   `chunk_ids` in the same order and the same `texts` as `Retrieve`, and every score within 1e-6. A
   crossed case (the power question's text with the policy question's vector) returns the policy
   question's chunks, so the service is shown to use the vector. `citable: no`, pressure as in 3.
5. **Contract.** ADR-037 is in force in `docs/decisions.md`; `docs/contracts/interfaces.md` is at
   v0.41 with the new §B fields and the §H timing text; `make proto` has regenerated both stubs, and a
   second `make proto` leaves the md5 of the four stub files unchanged (the stub folders are
   gitignored, so `git status` cannot show them).
6. **No existing test edited.** `git diff --stat` over test files that existed before this task
   lists only `gateway/internal/httpapi/harness_test.go` (scaffolding, see §2), and `make verify`
   exits 0 with any SKIPPED target named.

**Out of scope.**

- The latency effect. It is a Phase 7 measurement (items 7.1 and 7.2), never a claim made here.
- Embedding in the gateway for configurations 1 and 2. I16 says `search_scope == "none"` ⇒ every
  `t_embed_ms` is null; those configurations keep the text path and get their one call from the RAG
  service.
- An embedding cache across requests, batching, or any change to the embedding model, its prefix or
  its width.
- The Tier-2 search, the reuse rule, the support gate, `make_retriever` and `cmd/gateprobe`.

## 2. Impact

**Files.**

- `contracts/rag/v1/rag.proto`, and the stubs `make proto` writes (`gateway/internal/ragpb/`,
  `rag/src/rag/pb/`).
- `gateway/internal/ragclient/` (`retrieve.go`, `answer.go`): new methods that send a vector. The
  existing `Retrieve` and `Answer` keep their signatures, because `retrieve_test.go`,
  `answer_test.go` and the live tests call them.
- `gateway/internal/httpapi/handler.go`: embed, then retrieve. Today the two run in parallel
  goroutines; with the vector as an input they become serial in configurations 3–5.
- `rag/src/rag/retrieve.py`, `rag/src/rag/server.py`: one `QueryBundle` per RPC, built from the given
  vector or from one embedding. `server.py` keeps calling `retrieve.retrieve(query, top_k=...,
  product_id=...)` on the text path, because `test_retrieve_texts.py` and `test_server_epoch.py` fake
  it with exactly that signature.
- `gateway/internal/httpapi/harness_test.go` gains a recorded vector on its fake `Retrieve` and
  `Answer`. Its header allows this: it is scaffolding and "may gain behaviour for a new seam, with a
  note in the task that adds it". This line is that note. No strict check is loosened.
- New tests: `httpapi/embed_once_test.go`, `ragclient/vector_test.go`,
  `ragclient/seam_vector_live_test.go`, `rag/tests/test_embed_once.py`. New Make target
  `seam-vector-check`. Docs: `interfaces.md`, `decisions.md`, and the Tier-2 flow line in
  `architecture.md` ("embed ∥ ragclient.Retrieve" becomes serial).

Boundaries hold. `ragclient` takes a `[]float32` and still imports only `ragpb`; `httpapi` stays the
only package that imports its siblings. The one new edge is test-only: the external test package
`ragclient_test` imports `embed` in `seam_vector_live_test.go`, because the check is only worth
anything if the vector comes from the gateway's own client. No production import changes.

**Frozen values touched.** None. The embedding model, `search_query: ` prefix, 768 dims, `top_k`, τ
and `τ_s` do not move. The corpus search should get the same float32 vector as today: both sides
narrow the same JSON float64 values to float32 (Go in `embed.Client`, Python in the Redis vector
store), and proto `float` carries float32 exactly. That is reasoned; done condition 4 checks it.

**Prior runs.** Seven runs exist under `experiments/results/`, all configuration 4:
`2026-11-01T21-17-56_cfg4_judgecost`, the four `2026-11-14T…_cfg4_scope-*` runs,
`2026-11-15T01-25-39_cfg4_gate-on-explore` (v1) and `2026-11-16T20-16-46_cfg4_v2-smoke-explore`
(v2). If done conditions 3 and 4 pass, none is invalidated in its hits, misses, causes or false hits.
Their `t_embed_ms`, `t_overlap_ms` and `t_total_ms` are not comparable with any run after this task
and must not share a figure with one. No Phase 6 or 7 cell has run: item 6.2 paused before its first
cell for this reason.

**Contract change.** Yes, §B. `RetrieveRequest` gains an optional query vector (field 4) and
`AnswerRequest` gains the same (field 6, for its fallback retrieval). Empty means today's text path,
exactly. Go sends it (`ragclient`); Python uses it (`server.py`, `retrieve.py`). `source_chunk_ids`,
`t1_key` and `dataset_epoch` do not change. New ADR-037, applying ADR-003's rule to the embedding
runner; `interfaces.md` v0.40 → v0.41.

**Measurement change.** Yes, in timing only. In configurations 3–5, `t_overlap_ms` (the `Retrieve`
span) will no longer contain any embedding, and `t_embed_ms` and `t_overlap_ms` will no longer
overlap in wall-clock. In configurations 1 and 2, `t_overlap_ms` will contain the RAG service's one
embedding. So `t_overlap_ms` will mean different things across configurations, and §H's caveat that
`t_total − Σ t_*` is understated "because `t_embed_ms` and `t_overlap_ms` run concurrently" becomes
false for 3–5. Both go into §H at v0.41. Hit, miss and cause counts do not change meaning.

**New dependency.** None.

**Cut scope reinstated.** No.

## 3. Design

### Approach

Make the vector an **input** to retrieval. The gateway embeds first, then calls `Retrieve` with the
question and its vector. The RAG service builds one `QueryBundle` per RPC, with `embedding` set, and
hands that same bundle to every search it runs. When no vector arrives (configurations 1 and 2, a
failed embedding, `rag ask`), the service embeds once itself and builds the same bundle.

The alternative it beat: keep the parallel goroutines and only fix Python's repeated embedding.
Simpler in Go, but every Tier-1 miss in configurations 3–5 would still embed twice, and Ollama serves
that runner with one slot, so the second call always waits behind the first (measured 2026-10-31,
super-plan 7.0). The parallel code only hid the wait inside Ollama.

```mermaid
sequenceDiagram
    participant H as httpapi (config 3–5)
    participant E as Ollama /api/embed
    participant R as rag.server
    participant X as Redis
    H->>E: embed(question)  — the only call
    E-->>H: vec (768 float32)
    H->>R: Retrieve(question, vec, product_id)
    R->>X: natural search(bundle)
    R->>X: refill, or splice + swap (same bundle, 0 embeds)
    R-->>H: chunk_ids, texts, epoch
    H->>X: Tier-2 search(vec)
    alt miss
        H->>R: Answer(question, vec, chunk_ids)
        Note over R: chunk_ids given → fetch_by_ids, vec unused<br/>chunk_ids empty → retrieve(bundle from vec)
    end
```

### Files

**`contracts/rag/v1/rag.proto`.** `RetrieveRequest` gains `repeated float query_embedding = 4;` and
`AnswerRequest` gains `repeated float query_embedding = 6;`. The comment says: the query's
`search_query: ` embedding from the frozen model, 768 values; empty means "embed the query yourself";
`Answer` uses it only for its fallback retrieval. Stubs from `make proto`, never by hand.

**`gateway/internal/ragclient/retrieve.go`.**
`func (c *Client) RetrieveWithVector(ctx context.Context, query string, vec []float32, topK uint32, productID string) (*RetrieveResult, error)`
holds today's body and sets `QueryEmbedding: vec`. `Retrieve` becomes one line:
`return c.RetrieveWithVector(ctx, query, nil, topK, productID)`.

**`gateway/internal/ragclient/answer.go`.**
`func (c *Client) AnswerWithVector(ctx context.Context, query string, vec []float32, topK uint32, retrievedChunkIDs []string, productID string) (*AnswerResult, error)`,
same pattern; `Answer` delegates with `nil`.

**`gateway/internal/httpapi/handler.go`.** The block "Embed and retrieve CONCURRENTLY" becomes serial:

```go
var vec []float32
if h.embeds() {
    embedStart := time.Now()
    v, err := h.Embed.Query(ctx, req.Question)
    timings.Embed = time.Since(embedStart)
    if err != nil { log.Printf(... "embed failed, degrading to MISS; retrieving by text" ...) } else { vec = v }
}
retrieveStart := time.Now()
retrieved, err := h.RAG.RetrieveWithVector(ctx, req.Question, vec, topKServerDefault, req.ProductID)
timings.Overlap = time.Since(retrieveStart)
if err != nil { log.Printf(... "retrieve failed, degrading to MISS" ...); retrieved = nil }
```

The `sync.WaitGroup`, both goroutines and the `sync` import go. The comment says why it is serial
(ADR-037) and that the two spans no longer overlap. Inside the coalesced closure,
`h.RAG.Answer(...)` becomes `h.RAG.AnswerWithVector(ctx, req.Question, vec, ...)`. The vector is
always sent; the service ignores it when `retrievedIDs` is non-empty. A follower never runs the
closure, and the leader's key includes the question and the product, so the vector is always the
question's own.

**`rag/src/rag/retrieve.py`.**

```python
def retrieve(query: str, top_k: int = config.TOP_K, product_id: str | None = None,
             query_embedding: list[float] | None = None) -> tuple[list[RetrievedChunk], int]:
    ep = epoch.read()                                   # still first (interfaces.md §E)
    vector_store = store.get_vector_store(overwrite=False)
    embed_model = OllamaEmbedding()
    index = VectorStoreIndex.from_vector_store(vector_store, embed_model=embed_model)
    return _to_chunks(_search(index, embed_model, query, top_k, product_id, query_embedding)), ep

def _search(index, embed_model, query: str, top_k: int, product_id: str | None,
            query_embedding: list[float] | None) -> list:
    vec = list(query_embedding) if query_embedding else embed_model.get_query_embedding(query)
    bundle = QueryBundle(query_str=query, embedding=vec)
    nodes = index.as_retriever(similarity_top_k=top_k).retrieve(bundle)
    if product_id:
        nodes = _ensure_own_chunks(index, nodes, bundle, product_id, top_k)
        nodes = _ensure_own_chunk(index, nodes, bundle, product_id, top_k)
        nodes = _ensure_category_policies(index, nodes, bundle, product_id, top_k)
    return nodes
```

The three helpers keep their signatures; their `query` argument now receives the bundle (LlamaIndex's
`retrieve` takes a `str` or a `QueryBundle`), and the type hint widens to `str | QueryBundle`.
`get_query_embedding(q)` gives the same vector the retriever made before: for one query,
`get_agg_embedding_from_queries([q])` equals it (checked 2026-11-29 in the scratchpad probe).
`make_retriever` and `fetch_by_ids` are unchanged.

**`rag/src/rag/server.py`.** A helper `_vector(request, context) -> list[float] | None` returns `None`
for an empty field and the list otherwise. A list whose length is not `config.EMBEDDING_DIM` aborts the
RPC with `INVALID_ARGUMENT` (an error, never a search over a wrong-size vector). `Retrieve` and
`Answer`'s fallback build their keyword arguments as today and add `query_embedding=vec` only when
`vec` is not `None`, so a text-path call is exactly today's call.

**`gateway/internal/httpapi/harness_test.go` (scaffolding).** `retrieveCall` and `answerCall` gain
`vector []float32`, filled from `req.GetQueryEmbedding()`. Nothing else changes.

### Tests

- **`httpapi/embed_once_test.go`.** `TestEveryTier1MissEmbedsOnce` re-uses `TestConfigurationPaths`'s
  rows and seeding helpers (same package, nothing edited) and asserts done condition 1's counts and
  vectors. The expected vector for a question is `float32(v)` of what `hs.embedder.learn` stored
  under it. `TestAnswerFallbackCarriesTheVector` uses `hs.rag.failRetrieve`.
  `TestEmbedFailureRetrievesByText` uses `hs.embedder.failEverything`.
- **`ragclient/vector_test.go`.** `RetrieveWithVector` and `AnswerWithVector` put `vec` on the wire
  unchanged; `nil` sends an empty field; `Retrieve` and `Answer` send no vector. Uses the existing
  `fakeRagServiceClient` and `fakeAnswerClient` as they are.
- **`rag/tests/test_embed_once.py`.** A `BaseEmbedding` subclass that counts calls and returns a fixed
  vector; an in-memory `VectorStoreIndex` built from `TextNode`s that already carry embeddings (0 calls
  at build). Each node gets a `SOURCE` relationship naming its `doc_id`: without it LlamaIndex
  overwrites the `doc_id` metadata with `None` and every `doc_id` filter returns nothing (seen in the
  scratchpad probe). Cases A and B as in done condition 2, with the node vectors placed so that the
  natural top k has the shape each case needs. The test monkeypatches `retrieve.OllamaEmbedding`,
  `retrieve.VectorStoreIndex`, `store.get_vector_store` and `epoch.read`, so it calls the real
  `retrieve.retrieve`; on today's code the no-vector cases fail on the count and the vector cases on
  the unknown keyword. It counts searches by wrapping the index's `as_retriever`. Server tests use a fake `retrieve.retrieve` that
  records its keyword arguments, and a fake context whose `abort` raises.
- **`ragclient/seam_vector_live_test.go`.** `TestSeamVector`, skipped unless `RAG_SEAM_ADDR` is set,
  then strict like `TestSeam`. It embeds with `embed.New(OLLAMA_BASE_URL, embed.Model)` and re-uses
  `seam_live_test.go`'s constants and `checkAligned`. Subtests: `power`, `power-scoped`, `policy`,
  `policy-scoped`, `crossed`. `crossed` first asserts that the two questions' text-path `chunk_ids`
  differ, so it cannot pass by accident.
- **`Makefile` `seam-vector-check`.** The start-up block is **copied** from `seam-check`, not shared
  (same reason as `support-check`). It runs `-run '^TestSeamVector$'` and fails unless every subtest
  prints `--- PASS`, and on any skip or cached result. It records the pressure level.

### Failure modes, silent ones first

1. **The service ignores the vector and embeds anyway.** A wrong field name, or `server.py` dropping
   the keyword. Results stay correct, nothing fails, and the cost this task removes stays. Caught by
   done condition 2 (`server.py` passes it; `_search` makes zero calls) and 4 (`crossed`).
2. **A vector from the wrong question.** For example a closure capturing another request's `vec`.
   The answer would be grounded on plausible but wrong chunks, and the entry's provenance and `dep:*`
   keys would be wrong with no error. Caught by done condition 1 (each call carries its own
   question's vector) and 4.
3. **A vector made differently from the service's own.** No prefix, the document prefix, or a lossy
   conversion. Rankings shift a little, a plausible wrong number. Caught by done condition 4 (same
   ids, order and scores within 1e-6).
4. **One search still embeds from the string.** A helper left on `query` instead of the bundle, or a
   search added later. Extra calls, no error. Caught by done condition 2, both cases.
5. **The refactor changes the text path.** Configurations 1 and 2, the fallback and `rag ask` would
   get different chunks. Caught by done condition 3, by the live retrieval tests already in
   `make test` (when Redis is up), and by done condition 4's comparison.
6. **An empty vector read as a vector.** Every failed embedding would become a failed retrieval.
   Caught by done conditions 1 (embed failure still retrieves) and 2 (empty field → today's call).
7. **Loud: a wrong-length vector.** `INVALID_ARGUMENT`; the gateway logs a failed retrieval and
   degrades to MISS, and `Answer`'s fallback fails the same way (GENERATION_FAILED). `embed.Client`
   already refuses anything not 768 long, so this needs a bug in both places.

### Edge cases

- The client leaves during the embed: the embed fails, the text-path `Retrieve` fails at once on the
  dead context, and the request ends as ABANDONED, as today.
- Embedding and `Retrieve` both fail: `Answer` gets no vector and no ids, and the service retrieves
  by text, embedding once.
- `Retrieve` fails but the embed worked: `Answer` gets the vector, so its fallback embeds zero times.
- Configuration 3′ uses `vec` for its product search exactly as configuration 3 does.
- An unknown `product_id`: natural + refill + splice, all from the one bundle.

### Unknowns

- **U1. Is Ollama's embedding identical across calls?** Done condition 4 compares a vector the
  gateway asked for with one the service asks for. `TestSeam/L1` already requires two unscoped
  text-path calls to give the same `chunk_ids`, which suggests yes. If 4 fails on a near-tie only,
  that is an RCA, not a loosened tolerance.
- **U2. Do both sides send Redis the same float32 bytes?** Reasoned in §2. Settled by 4's scores.
- **U3. Today's count.** Settled by done condition 2's first run on today's code (expected 2 and 3).
- **U4. The latency effect.** Ollama queued the parallel calls anyway, so serial should cost nothing
  and save one to three embeddings per miss. Not measured here; Phase 7 measures it.

### Verification

Conditions 1, 2 and 6 are unit tests under `make test-go`, `make test` and `make verify`; 2's baseline
run is saved in `evidence/`. Conditions 3 and 4 are live seam checks: each loads the embedding model,
so check the pressure level before each one (`citable: no`: yellow allowed and noted, red stops).
`make test` can load it too, through the live retrieval tests, so it gets the same check. Condition 5 is `grep` on the
two docs plus a second `make proto` and `git status`.
