# `rag/src/rag/` — serving: the gRPC server, retrieval and generation

**Describes:** commit `e1b06a9` (29 Nov 2026). Since 30 Oct: retrieval keeps the product's category and own chunks
(ADR-020, ADR-021), a cancelled `Answer` stops its Ollama request (F-L), the server shuts down with a grace, the
prompt and the fallback changed (ADR-029, ADR-038), and a question is embedded once (ADR-037). **Files:** `server.py`
(182 lines), `retrieve.py` (347), `generate.py` (190), `cli.py` (38). Governing contract: `interfaces.md` §B; the schema is `contracts/rag/v1/rag.proto`.

## 1. Purpose

It answers the gateway's two gRPC calls: **`Retrieve`** (the top 5 chunks for a question, with their text, and no
generation) and **`Answer`** (generate an answer from chunks). It is the only place the LLM is called. It serves
**C1** (the evidence the reuse rule and the support gate read) and the miss path.

## 2. Boundaries

- It talks to Redis (the corpus index) and Ollama (embedding and generation), never to the cache.
- **`think: false` is frozen**; no call can override it.
- Generated code (`pb/`) is never edited by hand; the servicer wraps `retrieve.py` and `generate.py`.

## 3. Files

### `server.py`

**`RagServicer.Retrieve`**:
1. **Read the epoch first**, before any chunk text (order rule 1). This value is stamped on the response.
2. `retrieve.retrieve(query, top_k or TOP_K, product_id)`, with the gateway's query vector when the request carries one
   (`query_embedding`, ADR-037). **`_vector`** refuses a vector that is not 768 long with `INVALID_ARGUMENT`.
3. Return `chunk_ids`, `scores` and `texts` **built from one list**, so `texts[i]` is the text of `chunk_ids[i]`
   (proved against Redis by `make seam-check`).

**`RagServicer.Answer`**:
1. Read the epoch first.
2. If the gateway sent `retrieved_chunk_ids`, **fetch exactly those** (`fetch_by_ids`) instead of retrieving again;
   else retrieve, scoped by `product_id`, with the request's vector if there is one.
3. `generate.generate(query, chunks)`, inside `generate.stop_when(stop)`, where `stop` is the event
   **`_stop_on_rpc_end(context)`** sets when the RPC ends (`context.add_callback`). If the gateway cancels the call (its
   client left), `generate` closes its Ollama request and raises `Cancelled`, and **no chunk is sent**: there is no
   answer, not even a partial one (F-L, closed 10 Nov 2026).
4. **`generate.finalize(text)`** drops the parts of the text that refuse. If no real answer is left, the text becomes
   the fixed fallback sentence and `no_answer` is set (ADR-029, ADR-038).
5. Yield **one** terminal chunk (`done = true`) with the text, the source chunk IDs, the model ID, the epoch and
   `no_answer`. Streaming per token was dropped from scope.

**`build_server(addr)`** binds without starting, so tests bind exactly what production binds. **`SO_REUSEPORT` is
off**: grpcio turns it on by default, which let a second `rag.server` bind the same port and split the gateway's
connections between an old and a new server with no error. Off, the second bind fails.

**`serve()`** runs `epoch.check()` **before** binding: with no valid epoch file, every response would be stamped 0
and the gateway would discard every write-back. Then it starts and prints the epoch path and value.

**`_install_shutdown(server, grace)`**: on the first SIGTERM (or SIGINT, when not ignored) the server refuses new RPCs
and gives the ones in flight `RAG_SHUTDOWN_GRACE_S` (60 s). An `Answer` still running at the end is cancelled by gRPC,
which fires its callback, so its Ollama request is closed too. A second signal ends the process at once.

### `retrieve.py`

**`retrieve(query, top_k, product_id)`** returns `(chunks, epoch)`:
1. Reads the epoch first.
2. Opens the vector store (which waits for a complete index) and runs a top-k search with the query embedding.
3. **With a `product_id`**, three steps, in this order (the reasons are in [`Pipelines/RAG.md`](../../Pipelines/RAG.md) §2):
   - **`_ensure_own_chunks`** (ADR-021): `_drop_other_products` removes only chunks of a **different** product, **after**
     ranking; then, only when no policy chunk ranked and a slot was freed, `_refill_own` fills the freed product slots
     with this product's best unused chunks, in score order, from one search filtered on its `doc_id`. Policy slots
     and their order are never touched, so the lane cannot move (`_REFILL_POLICY_FREE_ONLY = True`, chosen because
     refilling every retrieval moved MIXED lane counts).
   - **`_ensure_own_chunk`**: if the product's own chunk is still missing, fetch it with one small scoped search and
     put it first, dropping the lowest-ranked survivor to keep 5. It can only lower the policy share.
   - **`_ensure_category_policies`** (ADR-020): if a policy chunk of **another category** is present
     (`_is_foreign_policy`, using `_product_category`), one search over this category's policy chunks, and
     `_swap_foreign_policies` replaces each foreign one with the best unused one of this category. The number of
     policy chunks stays the same.

   All these searches share **one `QueryBundle`**, so the question is embedded at most once, and not at all when the
   gateway sent its vector (ADR-037). A search given the bare text would embed it again, with no error.
   `RETRIEVAL_VERSION = "adr-021"` (`config.py`) names this behaviour in every run manifest.

**`fetch_by_ids(chunk_ids)`** loads chunks the gateway already retrieved, **keeping its rank order** (generation is
order-sensitive, and the entry's namespace is computed from these IDs: the vote for POLICY, ADR-028). It reads the schema's `text`
field. **A missing ID is dropped, never replaced**: an invented chunk would put text in the answer that no
provenance record accounts for.

**`make_retriever(top_k)`** binds a retriever once, for scripts that issue hundreds of queries (the corpus gate). The
search itself is the same as `retrieve()`.

### `generate.py`

**`generate(query, chunks)`** posts to Ollama's `/api/generate` the body of **`_request_body`**: `LLM_MODEL`, the
**system text** `_SYSTEM_PROMPT`, the prompt, `stream: false`, `think: false` and `num_ctx: 8192`, and returns
`response`. **`_post_until_stop`** runs the POST as an asyncio task with a **new `httpx.AsyncClient` per call** (120 s
timeout) and polls the stop event; when it is set, it cancels the task, which closes this call's TCP connection, so
Ollama stops generating, and raises **`Cancelled`**. **`stop_when(event)`** hands the event to `generate` through a
context variable.

**The prompt** (ADR-029, ADR-038) is two parts: `_SYSTEM_PROMPT` (one or two short sentences, start with the answer, never
mention the facts or the context, no greeting, do not repeat the product's name, use the exact numbers and terms,
state each case when the facts give several, and reply exactly `NO_ANSWER` when the facts do not answer; two examples)
and `_PROMPT_TEMPLATE`
(`"Facts:\n{context}\n\nQuestion: {query}\nAnswer:"`, the chunks joined by blank lines). The full text is in
[`Pipelines/LLM.md`](../../Pipelines/LLM.md) §2. **`prompt_sha256()`** hashes the system text, a NUL byte and the
template; every run manifest records it.

**`finalize(text)`** returns the text unchanged when nothing in it refuses. Otherwise it drops every clause that matches
`_NO_ANSWER_RE` (the sentinel, `\bno[ _]?answer\b`, any case) or `_SELF_REFUSAL_RE` (a refusal in the model's own words).
If at least three words are left, it returns `(what is left, False)`; if not, `(FALLBACK_ANSWER, True)`. So the sentinel
never reaches a customer. `_SELF_REFUSAL_RE` is wide on purpose: a real answer caught by it costs one fallback sentence,
and a missed refusal costs a cache entry. The old one-part template lives on only in `experiments/judge/reference-prompt-v1.txt`,
for the reference writer.

### `cli.py`

`rag ask "<question>"` prints the top-k chunks with their IDs: retrieval only, no generation. A developer tool from
the early weeks.

## 4. Callers and callees

- **Started by** `make dev` (`python -m rag.server`), by `make seam-check` on port 50052, and by the live check
  scripts on their own ports.
- **Called by** the gateway's `ragclient` ([`ragclient.md`](../gateway/ragclient.md)).
- **Calls** `epoch.read`, `store.get_vector_store`, `OllamaEmbedding`, and Ollama's `/api/generate`.
- **Tests run against a fake Ollama** (`tests/conftest.py`) and a server started with fakes (`tests/serve_with_fakes.py`),
  so the cancel and shutdown tests need no model.

## 5. Tests that pin it

| File | Guarantees |
| :--- | :--- |
| `test_server_epoch.py` (6 tests) | `Retrieve`, `Answer` (with and without IDs) and `fetch_by_ids` read the epoch **before** any text |
| `test_retrieve_texts.py` (3) | texts aligned with chunk IDs; an empty retrieval sends no texts; the raw text, not metadata |
| `test_retrieve_scoping.py` (5) | other products dropped, policy kept; no change without a `product_id`; no cross-product contamination; no policy flood for a plain spec question (three need Redis with `v1` ingested, and skip without it) |
| `test_server_bind.py` (2) | a second server cannot share the port; a stopped one can rebind |
| `test_epoch.py::test_serve_refuses_before_binding` | no epoch file, no server |
| `test_retrieve_own_chunks.py` (7) | ADR-021: the refill runs only for a policy-free retrieval, in score order, and never moves a policy slot |
| `test_retrieve_category.py` (9) | ADR-020: a foreign-category policy chunk is swapped for one of this category; the policy count stays the same |
| `test_generate_prompt.py` (6) | ADR-029: the pinned prompt hash, the request body, the sentinel in any form becomes the fallback |
| `test_generate_refusals.py` (4) | ADR-038: a real answer survives a refusing clause; an own-words refusal becomes the fallback; a plain "No, …" answer is kept |
| `test_embed_once.py` (11) | ADR-037: one embedding without a vector, none with it; both paths return the same chunks; a vector of the wrong length is refused |
| `test_server_cancel.py` (6) | F-L: a cancelled `Answer` closes its Ollama request and sends no chunk; the request itself is unchanged |
| `test_server_shutdown.py` (4) | SIGTERM and SIGINT: calls in flight finish, new RPCs are refused, the process exits 0 |

## 6. Silent failures to watch

- **A cancelled `Answer`** used to keep running (finding F-L); closed on 10 Nov 2026. Residual: Ollama frees its one
  slot only after it has read the whole prompt (up to about 2 s), out of the gateway's sight.
- **An unknown `product_id`** is not rejected: the scoped search returns nothing, or only policy chunks.
- **Changing `_SYSTEM_PROMPT` or the template** changes every answer and the prompt hash, which every manifest
  records. The judge records it but does not compare it (ADR-029): the references use the writer's own prompt. So
  nothing refuses a run under a changed prompt; only the manifest shows it. A change is an ADR.
- **Sorting or de-duplicating in `fetch_by_ids`** would repartition the cache with no error.
- **Two `rag.server`s on one port** were possible before `SO_REUSEPORT` was turned off; `make dev` also refuses to
  start when the port is held.

## 7. Commit

`e1b06a9`.
