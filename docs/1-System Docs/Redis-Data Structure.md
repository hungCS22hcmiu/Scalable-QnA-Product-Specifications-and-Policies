# Redis in this thesis — what is stored, and how

*Written 2026-10-15 from the code, the contract (`interfaces.md` §C–§E) and the live Redis server.
Where the code and the contract disagree, the code is described and the gap is listed in §9.*
*Updated 2026-10-25 after the `v1` freeze (ADR-015): the `v1` corpus (§1, §3), the frozen `K` (§6) and
how to empty the cache for a measured run (§11, run rule 11, ADR-010).*
*Updated 2026-10-30, against the code at `ff1c6ff`:*
- *Redis holds `v1`, because `dev-v0` was retired on 2026-10-29 (§1).*
- *The Tier-1 key includes `product_id` (ADR-018), and normalisation can merge some questions that mean
  different things (§4.1).*
- *The MIXED arm is pinned (ADR-016, §5.3), and containment is only logged (ADR-019, §9, §10).*
- *The purge uses `SREM` (`interfaces.md` v0.21, §8).*
- *Measured runs use `make cache-reset`, and `demo-reset` has a guard (§11).*
*Updated 2026-11-14, against the code at `4c1affe` (`decisions.md` up to ADR-031):*
- *Every request carries a `product_id` (ADR-025), so the "no product" cases are gone (§4.1, §5.3).*
- *A POLICY namespace is the vote's policy document plus the product, `{policy_doc}@{product_id}` (ADR-024,
  ADR-028, §5.3).*
- *Retrieval may run up to three extra filtered searches (ADR-020, ADR-021, §3.4).*
- *Tier-2 entries carry a `scope` field, and `docmeta:*` hashes exist for the scope arm, which is off (ADR-030,
  ADR-031; §1, §5.2).*
- *An answer the model could not give (NO_ANSWER) is served and never written (ADR-029, §7).*
*Updated 2026-11-21, against the code at `7c36acb` (`decisions.md` up to ADR-036):*
- *Redis holds `v2`, the second frozen corpus (ADR-035): 997 chunks and 302 `docmeta:*` keys (§1).*
- *Every Tier-2 record carries `product_id`, indexed as a TAG, for configuration 3′. The gateway stops at start
  on an `idx:cache` made before this field (ADR-036, §5.2, §5.4).*
- *The invalidation records are written in configuration 5 only (ADR-036, §8).*
- *The capacity on `v2` is 346 (validation) and 344 (test) entries (§6, §10).*

---

## 1. The big picture

Redis holds **only copies** (ADR-007). The real source is the JSON files in
`data/<dataset_version>/`. If Redis loses everything, `make ingest` rebuilds the corpus, and the cache
fills again on the next misses. No data is lost. But Redis down is still an **outage**: retrieval also
needs Redis, so every request fails until it is back.

Everything lives on **one** `redis-stack-server` (`localhost:6379`, database 0). The keys form three
areas, plus a small fourth one for the scope arm. Each area has its own key prefix.

```
                     ONE redis-stack-server  (localhost:6379, DB 0)
┌──────────────────────────────────────────────────────────────────────────────┐
│                                                                              │
│  AREA 1 — CORPUS          written by Python (make ingest)                    │
│  ┌──────────────────────────────────────────┐                                │
│  │ corpus::{chunk_id}      HASH   one/chunk │ ◄─── idx:corpus (search index) │
│  └──────────────────────────────────────────┘                                │
│                                                                              │
│  AREA 2 — CACHE           written by the Go gateway (on a MISS)              │
│  ┌──────────────────────────────────────────┐                                │
│  │ t1:{sha256}             HASH   Tier 1    │                                │
│  │ t2:{entry_id}           HASH   Tier 2    │ ◄─── idx:cache  (search index) │
│  │ lru:entries             ZSET   only one  │                                │
│  │ lru:t1keys:{entry_id}   SET    per entry │                                │
│  └──────────────────────────────────────────┘                                │
│                                                                              │
│  AREA 3 — DEPENDENCY      written by the gateway's one writer (item 4.1)     │
│  ┌──────────────────────────────────────────┐                                │
│  │ dep:{chunk_id}          SET    of entry_id│                                │
│  │ entry:{entry_id}        HASH   t1_key,    │                                │
│  │                                source_ids │                                │
│  └──────────────────────────────────────────┘                                │
└──────────────────────────────────────────────────────────────────────────────┘

AREA 4 — DOCUMENT METADATA   written by Python (make docmeta, since 13 Nov 2026), read by the gateway at start,
                             only when the scope arm is on
            docmeta:{doc_id}   HASH   one/document: category; for products also title_vec, bound_words
            Used only by the scope arm (ADR-030), which is off (ADR-031). make cache-reset leaves it alone.

NOT in Redis:  the source JSON files ......... data/dev-v0/*.json, data/v1/*.json
               the dataset epoch ............. outside Redis on purpose (ADR-008)
               the evaluation log + answers .. experiments/results/{run_id}/raw/ (ADR-005)
```

**What the live server holds (checked 2026-11-21):**
- **997 `corpus::*` keys:** the `v2` corpus, 897 product chunks and 100 policy chunks, and **302 `docmeta:*`
  keys**, one per document. (On 2026-10-30 it held `v1`: 539 chunks, and from 13 Nov 164 `docmeta:*` keys.)
- **Two indexes:** `idx:corpus`, and `idx:cache`. The gateway creates `idx:cache` when it starts
  (`EnsureCacheIndex`, `gateway/cmd/gateway/main.go`), and the index stays after the gateway stops.
- **No cache keys** between runs.

**`v1` is the working corpus.** It was frozen on 2026-10-23 (ADR-015, `data/v1-freeze.json`). On
2026-10-29 the author retired `dev-v0`, so `make ingest` now loads `v1` by default, and
`make corpus-index-check` checks that the index is the corpus on disk. `dev-v0` can still be loaded with
`DATASET_VERSION=dev-v0 make ingest`, but no work uses it.

**Since 2026-11-16, `v2` is the working corpus** (ADR-035, `Pipelines/Corpus.md` §5). It holds `v1` unchanged
and adds products and policies. The Makefile's default is now `DATASET_VERSION ?= v2`, so `make ingest` loads
`v2`; `DATASET_VERSION=v1 make ingest` loads `v1` again.

**Redis never deletes a key by itself.** The server runs with `maxmemory 0` (no memory limit) and
`maxmemory-policy noeviction`. `make redis-check` fails if either is different. When the cache must
shrink, the **gateway** chooses what to delete (§6). The reason: Redis's own eviction works on bytes,
not on a number of entries, and it is one setting for the whole server, so it could also delete the
`dep:*` records that invalidation needs.

---

## 2. Redis words you need

Redis is one big map: **key → value**. The value has a type. This thesis uses three types, plus the
search module.

| Word | Meaning |
| :--- | :--- |
| **key** | The name of one record, e.g. `t2:06GKX34SBEKD749SN5JZKRYC10`. |
| **prefix** | The start of a key, e.g. `t2:`. We use prefixes like folders. Indexes and scripts find keys by prefix. |
| **HASH** | A value that is a small table of *field → value*, like a flat JSON object of strings. Write: `HSET`. Read: `HGETALL` (all fields), `HGET` (one), `HMGET` (several). `HINCRBY` adds to a number field. |
| **SET** | A bag of unique strings, with no order. `SADD`, `SMEMBERS`. |
| **ZSET** (sorted set) | A set where each member has a number called the *score*. Redis keeps it sorted by score. `ZADD`, `ZRANGE`, `ZCARD` (count), `ZREM`. |
| **RediSearch** | A module inside redis-stack that adds search indexes. `FT.CREATE` makes an index, `FT.SEARCH` queries it. |
| **index** | A search structure that **watches** every HASH whose key starts with a given prefix. When you `HSET` such a key, the index updates itself. It does not hold a second copy of the hash. |
| **field types** | **TAG** = an exact label, never split into words. **TEXT** = full text, split into words. **NUMERIC** = a number. **VECTOR** = a list of floats, searched by nearness. |
| **vector / embedding** | 768 numbers (`float32`) from `nomic-embed-text`. Texts with similar meaning get vectors that point in a similar direction. Stored as raw bytes: 768 × 4 = **3072 bytes**. |
| **cosine similarity / distance** | Similarity = how close two vectors point (1 = same direction). Redis returns **distance = 1 − similarity**. The Go code turns it back into similarity. |
| **KNN** | *k nearest neighbours*: "give me the k stored vectors closest to this one". |
| **FLAT vs HNSW** | FLAT compares the query with **every** vector: exact. HNSW is a faster, approximate search that can miss. FLAT is **frozen for the whole study**, because HNSW would make results change from run to run. |
| **hybrid query** | A filter and a KNN in one query: "the nearest vector, but only among keys whose tag is X". |
| **transaction** | `MULTI … EXEC`: several commands applied as one step. |
| **FLUSHALL** | Deletes every key **and** every index on the server. Only `make demo-reset` should run it. |

The four shapes, drawn:

```
HASH  — one key, many fields              SET  — one key, a bag of members
┌──────────────────────────────────┐      ┌──────────────────────────────────┐
│ key  t1:1f8fa611…350b            │      │ key  dep:policy-warranty#chunk-0 │
├──────────────────┬───────────────┤      ├──────────────────────────────────┤
│ field            │ value         │      │ 06GKX34SBEKD749SN5JZKRYC10       │
├──────────────────┼───────────────┤      │ 06GKX34SBFPX9NHGTGKEDQ3XJC       │
│ answer           │ "No. The …"   │      │ …                                │
│ model_used       │ qwen3.5-2b    │      │ (no order, no duplicates)        │
│ entry_id         │ 06GKX34SBE…   │      └──────────────────────────────────┘
└──────────────────┴───────────────┘

ZSET  — one key, members sorted by score
┌──────────────────────────────────────────────────────┐
│ key  lru:entries                                     │
├───────────────────────┬──────────────────────────────┤
│ score                 │ member                       │
├───────────────────────┼──────────────────────────────┤
│ 1792050764123456789   │ 06GKX34SBEKD749SN5JZKRYC10   │  ◄ lowest score first
│ 1792050799000000000   │ 06GKX34SBFPX9NHGTGKEDQ3XJC   │
└───────────────────────┴──────────────────────────────┘

VECTOR INDEX  — watches every HASH under one prefix
idx:cache   ON HASH   PREFIX "t2:"
┌──────────────────┬──────────────────────────┬────────────────────────┬────────┐
│ key              │ embedding   VECTOR       │ namespace   TAG        │ lane   │
├──────────────────┼──────────────────────────┼────────────────────────┼────────┤
│ t2:06GKX34SBE…   │ [0.012, -0.044, … ×768]  │ product-headphones-03  │ SPEC   │
│ t2:06GKX34SBF…   │ [0.031,  0.007, … ×768]  │ policy-warranty        │ POLICY │
└──────────────────┴──────────────────────────┴────────────────────────┴────────┘
  query: "the 1 nearest embedding to mine, only where namespace = X"
```

---

## 3. Area 1 — the corpus (`corpus::{chunk_id}`, `idx:corpus`)

The corpus is the product specs and store policies the RAG service searches. Python writes it, once,
with `make ingest` (`rag/src/rag/ingest.py`).

### 3.1 From a JSON file to a Redis hash

The example below is from `dev-v0`, the retired development corpus. A `v1` record goes through the same
steps, for example `data/v1/policy-return-phones-opened.json` → `corpus::policy-return-phones-opened#chunk-0`.

```
data/dev-v0/product-headphones-03.json
      │  load_records(): doc_id must equal the file name; doc_id must start
      │  with "product-" or "policy-" (record_kind() refuses anything else)
      ▼
Document   text     = "Product: EarBuds Pop 3\nCategory: headphones\nSpecs:\n- type: …"
           metadata = { doc_id, kind, category, title }
      │  SentenceSplitter(chunk_size=256, chunk_overlap=40)
      ▼
chunks     id = "{doc_id}#chunk-{ordinal}"   e.g. product-headphones-03#chunk-0
           metadata += { chunk_id, ordinal, dataset_version = "dev-v0" }
      │  OllamaEmbedding: "search_document: " + text ─► nomic-embed-text ─► 768 floats
      ▼
RedisVectorStore ──HSET──► corpus::product-headphones-03#chunk-0     (HASH)
                                     │  key starts with "corpus:"
                                     ▼
                           idx:corpus indexes it automatically
```

A **product** becomes text as `Product: …` / `Category: …` / `Specs:` plus one line per spec. A
**policy** becomes its title, a blank line, and its text. In `dev-v0` every document is short, so
every document is exactly one chunk (`#chunk-0`).

In `v1` this is no longer true. Its 164 documents give **539 chunks**. Each of the 12 policy
documents is exactly **4 chunks** (48 in all), and the 152 products split into a median of 2 – 5
chunks, depending on the PQA leaf (`data-card.md` §1, §7). `v1` names look like
`product-electronics-b000tnfaq2` and `policy-return-phones-opened`.

**The `search_document: ` prefix** is a rule of the nomic model: stored text gets
`search_document: `, questions get `search_query: `. Skipping it does not fail. It only makes the
search quietly worse. Python and Go both add it.

### 3.2 One corpus hash, field by field

This was the real record on the live server on 2026-10-15, when it held `dev-v0`. A `v1` record has the
same fields, with `dataset_version` = `v1`:

```
KEY  corpus::product-headphones-03#chunk-0                                  HASH
┌─────────────────────────────────────────────────────────────────────────────┐
│ OUR FIELDS — declared in store.build_schema(), indexed by idx:corpus        │
│   id               product-headphones-03#chunk-0                 TAG        │
│   doc_id           product-headphones-03                         TAG        │
│   chunk_id         product-headphones-03#chunk-0                 TAG        │
│   ordinal          0                                             NUMERIC    │
│   kind             product                                       TAG        │
│   category         headphones                                    TAG        │
│   dataset_version  dev-v0                                        TAG        │
│   text             "Product: EarBuds Pop 3\nCategory: …"         TEXT       │
│   vector           <3072 bytes = 768 × float32>                  VECTOR     │
├─────────────────────────────────────────────────────────────────────────────┤
│ OUR FIELD — stored, not indexed                                             │
│   title            EarBuds Pop 3                                            │
├─────────────────────────────────────────────────────────────────────────────┤
│ LLAMAINDEX'S OWN FIELDS — bookkeeping, our code never reads them            │
│   document_id      product-headphones-03                                    │
│   ref_doc_id       product-headphones-03                                    │
│   _node_type       TextNode                                                 │
│   _node_content    {"id_": …, "metadata": {…}, "relationships": …}  ~1 KB   │
└─────────────────────────────────────────────────────────────────────────────┘
```

| Field | Meaning |
| :--- | :--- |
| `id`, `chunk_id` | The chunk's stable name, `{doc_id}#chunk-{ordinal}` (`interfaces.md` §C). Both caches and invalidation refer to chunks by this name. |
| `doc_id` | The source document, e.g. `product-headphones-03`, `policy-warranty`. The prefix (`product-` / `policy-`) is the **only** place the kind is recorded, and the reuse rule reads it. |
| `ordinal` | The chunk's position in its document, from 0. |
| `kind` | `product` or `policy`, taken from the `doc_id` prefix. |
| `category` | In `dev-v0`: e.g. `headphones`, `laptops`, and empty for policies. In `v1`: the store department (`phones`, `laptops`, `electronics`, `furniture`), and a policy carries its department too (`policy-return-electronics` → `electronics`). |
| `dataset_version` | Which corpus build this is (`dev-v0` or `v1`). A re-chunk is a new version, never an in-place change. |
| `text` | The chunk text. This is what the LLM reads and what the support gate checks answers against. |
| `vector` | The chunk's embedding. Searched by KNN. |
| `title` | Display name. Stored, never searched. |
| `_node_content` etc. | LlamaIndex's own copy of the chunk, used when it rebuilds a chunk object after a search. |

### 3.3 The corpus index

```
INDEX  idx:corpus   ON HASH   PREFIX "corpus:"        (rag/src/rag/store.py)
  id               TAG
  doc_id           TAG
  text             TEXT
  vector           VECTOR   FLAT · FLOAT32 · DIM 768 · COSINE
  chunk_id         TAG
  ordinal          NUMERIC
  category         TAG
  kind             TAG      "product" | "policy"
  dataset_version  TAG
```

**The double colon.** The config says the prefix is `corpus:` (`config.py`), but LlamaIndex adds its
own `:` after it, so the real keys are `corpus::{chunk_id}`. The index prefix `corpus:` still matches
them. Any code that builds a corpus key by hand must use two colons, or it finds nothing and reports
no error (`retrieve.fetch_by_ids` does this correctly). The Go side writes `t2:` itself, with one
colon.

### 3.4 How the corpus is read

The corpus is read in two ways.

1. **Search (`Retrieve`).** The question becomes a vector (`search_query: ` prefix), then a KNN search
   on `idx:corpus` returns the **top 5** chunks (`TOP_K = 5`). Every request has a `product_id`
   (ADR-025), and retrieval then changes the five **after** ranking: other products' chunks are dropped,
   this product's own chunk is added if missing, other products' places are refilled with this product's
   chunks when no policy chunk ranked (ADR-021), and a policy chunk of another category is swapped for
   one of this product's category (ADR-020). A change that needs a chunk runs one more KNN search,
   filtered by `doc_id` or by category, and each such search embeds the question again. In practice a
   request costs one to three searches: the refill runs only when no policy chunk ranked, and then the
   own chunk is already there. The steps are in
   [`Pipelines/RAG.md`](Pipelines/RAG.md).
2. **Fetch by ID (`Answer`, on a miss).** The gateway already has the 5 chunk IDs from step 1, so
   Python does not search again. It reads each chunk with
   `HMGET corpus::{chunk_id} text doc_id ordinal` (`retrieve.fetch_by_ids`). A missing chunk is
   dropped, never replaced.

---

## 4. Area 2a — Tier 1, the exact-match cache (`t1:{sha256}`)

Tier 1 answers a question that was **already asked in the same words**, for the same product. It is
one hash lookup: no vector, no similarity, no reuse rule.

### 4.1 How the key is built

```
question  "Does the EarBuds Pop 3 have ANC?"          product_id  "product-headphones-03"
      │                                                     │
      │ Normalize():  lowercase                             │
      │               remove punctuation and symbols        │
      │               collapse spaces, trim                 │
      ▼                                                     │
"does the earbuds pop 3 have anc"                           │
      │                                                     │
      └──────────────► join with one zero byte \x00 ◄───────┘

      "does the earbuds pop 3 have anc" + \x00 + "product-headphones-03"
                                  │
                                  │ sha256, written as 64 hex characters
                                  ▼
      t1:1f8fa611c1ed1e4df9715196eb6655811dc94a774927dded7a5c00767b76350b
```

(This key is real: it is what the code computes for this question and product.)

- `Normalize()` is `gateway/internal/cache/normalize.go`; the key is `cache.Key` in `key.go`. The
  same function runs when reading and when writing, so the two always agree.
- Punctuation is **removed**, not replaced by a space. So `Model A-1` and `Model A1` give the same
  key, and so do `don't` and `dont`.
- ⚠️ **This also merges questions that mean different things.** A decimal point, a minus sign or a unit
  sign is removed too, so `1.5 m` and `15 m`, `-10°C` and `10°C`, and `15%` and `$15` give the same key
  (checked on 2026-10-30). Tier 1 runs no rule, so such a pair would be a false hit. No `v1` workload
  question collides (G3), so no measured number is affected. A real deployment would need a normaliser
  that keeps these signs next to digits (`Tier 2.md` §12a, row 2).
- **`product_id` is part of the key** (ADR-018, `interfaces.md` v0.23). The same question about two
  products gives two keys. Every request must carry one (ADR-025: otherwise `400`, before any lookup),
  so the empty group that the code still allows never occurs through `/ask`.
- **The `\x00` byte** separates the two parts. Without it, `"ab" + "c"` and `"a" + "bc"` would hash the
  same.

### 4.2 The Tier-1 hash

| Field | Example | Meaning |
| :--- | :--- | :--- |
| `answer` | `"No. The EarBuds Pop 3 do not have active noise cancellation."` | The generated answer text. |
| `source_chunk_ids` | `["product-headphones-03#chunk-0", …]` | A JSON array as one string: the chunks the answer was generated from. |
| `model_used` | `qwen3.5-2b` | The LLM id. |
| `created_at` | `2026-10-15T09:12:44Z` | Write time, RFC 3339, UTC. |
| `entry_id` | `06GKX34SBEKD749SN5JZKRYC10` | Links this record to its Tier-2 twin and to `lru:entries`. |

**Who writes it:** the miss write-back (`handler.go`, after generation), and the *promotion* after a
Tier-2 hit (§5.5). Every write also adds the key to the SET `lru:t1keys:{entry_id}`, in the same
atomic step (§6). **Who reads it:** the first step of every request, with `HGETALL`.

**Tier 1 runs no rule, so its safety comes from the corpus.** Two questions with different correct
answers must never normalise to the same string. The corpus gate checks this before the corpus is
frozen (`interfaces.md` §D, `data-card.md` §7).

---

## 5. Area 2b — Tier 2, the semantic cache (`t2:{entry_id}`, `idx:cache`)

Tier 2 answers a question that **means** the same as an earlier one, even in other words. It finds the
nearest stored question by vector, and then the `reuse/` package decides whether its answer is safe to
serve. The `cache/` package only stores and finds candidates. It **never** decides reuse.

### 5.1 The `entry_id`

Each miss creates one new `entry_id`, a **ULID**: 26 characters, a millisecond timestamp followed by
random bits, e.g. `06GKX34SBEKD749SN5JZKRYC10` (`cache/entry_id.go`). The same id is used for the
Tier-1 record, the Tier-2 key, and the `lru:entries` member. Sharing one id is what lets eviction and
purge find both tiers.

### 5.2 The Tier-2 hash

| Field | Stored as | Indexed in `idx:cache` | Meaning |
| :--- | :--- | :--- | :--- |
| `embedding` | 3072 bytes | VECTOR | The vector of the question that caused the miss (`search_query: ` prefix). |
| `query_text` | string | TEXT | That question, as the user typed it (not normalised). |
| `answer` | string | — | The answer, same text as in Tier 1. |
| `source_chunk_ids` | JSON array string | — | **Provenance**: the chunks the answer was built from. The reuse rule compares them with what the *new* question retrieves. |
| `t1_key` | string | TAG | The full Tier-1 key written in the same miss, e.g. `t1:1f8fa611…`. |
| `dataset_epoch` | integer | NUMERIC | The corpus version when the answer was made: the epoch file's value (≥ 1) since item 4.2. |
| `namespace` | string | TAG | The partition this entry belongs to (§5.3). |
| `lane` | `SPEC` / `POLICY` / `MIXED` | TAG | The kind of question (§5.3). |
| `source_overlap` | float | — | Written as `0` and never updated (see §9). The real overlap is a logged counterfactual, in the evaluation log (ADR-019). |
| `hit_count` | integer | — | Starts at 0, +1 on every Tier-2 hit (`HINCRBY`). Feeds the demo's "generations avoided" counter. |
| `scope` | `product` / `shared` | — (stored, not indexed) | Where the entry may be served (ADR-030). Always `product` while the scope arm is off; an entry without the field reads as `product`. |
| `product_id` | string | TAG | The `product_id` of the request that caused the miss (ADR-036). Only configuration 3′ searches by it (§5.4). |
| `created_at` | RFC 3339 | — | Write time, UTC. |

**Why `t1_key` matters.** The Tier-1 key is a hash of the question, so it **cannot be computed** from an
`entry_id`. Without this back-pointer, deleting an entry would remove `t2:` but leave its Tier-1 copy
serving the old answer. This is correctness invariant 2.

### 5.3 `lane` and `namespace` — how the cache is split into groups

Both values come from the **chunk IDs that retrieval returned**, never from the question text.

**Lane.** Count the share of retrieved chunk IDs that start with `policy-` (the *policy fraction*):

```
policy fraction = 0              ─► SPEC
policy fraction = 1              ─► POLICY
policy fraction ≥ Hi             ─► POLICY
Lo ≤ policy fraction < Hi        ─► MIXED
otherwise                        ─► SPEC
```

`Lo` and `Hi` default to `0.20` and `0.20`, so the MIXED band is empty and switched off by default
(`LANE_SIGMA`, `LANE_SIGMA_HI` in `main.go`). ADR-016 pins the **on** arm at `LANE_SIGMA_HI=0.60`, the
band [0.20, 0.60). No other band is allowed: the gateway stops at start. Every record names the arm in
`mixed_lane`.

**Namespace.** The group a question is searched in:

| Lane | Namespace | Example |
| :--- | :--- | :--- |
| SPEC | the request's `product_id` | `product-electronics-b07zj7qg33` |
| POLICY | the policy document with the **most** retrieved chunks (a vote; a tie goes to the better rank, ADR-028), then `@` and the `product_id` (ADR-024) | `policy-return-electronics@product-electronics-b07zj7qg33` |
| MIXED | `{product}\|{policy}`, the policy half by the same vote; both needed | `product-electronics-b07zj7qg33\|policy-warranty-electronics` |
| *shared* (scope arm only, off) | the policy document alone | `policy-return-electronics` |

An **empty** namespace never matches anything. It is not a wildcard.

The stored entry's lane and namespace come from **its own** `source_chunk_ids`, the chunks its answer
was built from. The incoming question's lane and namespace come from **its** retrieval. A hit needs
the two namespaces to be equal.

### 5.4 The cache index and the search

```
INDEX  idx:cache   ON HASH   PREFIX "t2:"          (gateway/internal/cache/tier2.go)
  embedding       VECTOR   FLAT · FLOAT32 · DIM 768 · COSINE
  query_text      TEXT
  t1_key          TAG
  dataset_epoch   NUMERIC
  namespace       TAG
  lane            TAG
  product_id      TAG      (since item 6.0, ADR-036)
```

**An old index stops the gateway.** `FT.CREATE` cannot add a field to an index that exists, and an index made
before item 6.0 would answer every configuration-3′ search with nothing, and no error. So the gateway checks
for `product_id` at start (`CheckCacheIndex`) and stops if it is missing. The fix is
`redis-cli FT.DROPINDEX idx:cache` (without `DD`, so no entry is deleted), then a restart.

**The search depends on the configuration** (ADR-036). Configurations 1 and 2 run no Tier-2 search.
Configuration 3 searches the whole cache, with no filter. Configuration 3′ filters on `@product_id`. Configurations
4 and 5 filter on the namespace, as below.

In configurations 4 and 5, each Tier-2 lookup is **one** hybrid query, the nearest entry **inside the question's namespace**:

```
FT.SEARCH idx:cache
    "(@namespace:{product\-headphones\-03})=>[KNN 1 @embedding $vec AS dist]"
    PARAMS 2 vec <3072 bytes>   SORTBY dist ASC   LIMIT 0 1   DIALECT 2
    RETURN  every field except embedding
```

- **k = 1.** Only the single nearest entry in that namespace is judged.
- **Every character that is not a letter, a digit or `_` is escaped** with `\` (`escapeTag`), so `-`,
  `|` and `@` all are. Unescaped, `product-headphones-03` is read as a negation and matches nothing,
  with no error.
- **`embedding` is not returned.** It would add ~3 KB to every lookup for nothing.
- The result's `dist` is cosine **distance**. Go computes **similarity = 1 − dist** and hands the
  candidate to `reuse/`, which decides.
- `namespace` and `lane` are **TAG**, not TEXT. TEXT would split `policy-return-electronics` into
  words, and two different namespaces could match each other.

**Three things about this server that the tests and the gateway rely on** (search 2.10.20; bugfix
`2026-10-29-redis-index-lifecycle`):

- **`FLUSHDB` and `FLUSHALL` drop every search index, in every DB, even on an empty DB.** `SWAPDB`,
  `DEL`, `UNLINK`, `RENAME` and `MOVE` do not.
- **An index covers every DB.** Index names and indexed keys are global. An index can only be created
  from DB 0, but a `t2:*` hash written in DB 15 still enters DB 0's `idx:cache` (a search then returns
  it as a ghost entry with empty fields). So a logical DB isolates keys, not indexes.
- **The test server.** Because of the two facts above, the Go Redis tests never run on :6379. `make test`
  starts a throwaway `redis-server` on port 6390 (the search module, no disk persistence), runs the Go
  tests there one package at a time (`go test -p 1`), and stops it. The tests read its address from
  `GATEWAY_TEST_REDIS`; with the variable unset (plain `go test`) they skip, with a message naming it.
  `make test-isolation-check` creates a sentinel index on :6379 and fails if it is gone afterwards. The
  RAG Python tests still use :6379, because they need the ingested corpus.

**The gateway waits for the index at start (`interfaces.md` v0.20).** `FT.CREATE` returns in well under a
millisecond and indexes the existing `t2:*` hashes in the background (44 entries took about 42 ms, 1274
about 210 ms). A search before that scan ends returns nothing, or another entry from the same
namespace, with no error. So `EnsureCacheIndex` waits until `FT.INFO` shows `indexing` 0 and
`percent_indexed` 1 (10 s at most) before the gateway serves. If `idx:cache` vanishes during a run, the
Tier-2 search fails and the request degrades to a MISS; that request's record carries
`tier2_search_failed`, and run rule 12 makes the run inadmissible.

### 5.5 The two tiers together

Both tiers are written by **one** miss, with the **same** `entry_id` and the **same** answer:

```
┌─ t1:1f8fa611…350b ──────────────────────────── HASH ─┐
│ answer            "No. The EarBuds Pop 3 …"          │
│ source_chunk_ids  ["product-headphones-03#chunk-0"]  │
│ model_used        qwen3.5-2b                         │
│ created_at        2026-10-15T09:12:44Z               │
│ entry_id          06GKX34SBEKD749SN5JZKRYC10 ────────┼───┐
└──────────────────────────────────────────────────────┘   │
                         ▲                                 │ same entry_id
                         │ t1_key points back here         │
                         │                                 │
┌─ t2:06GKX34SBEKD749SN5JZKRYC10 ─────────────── HASH ─┐   │
│ (key = t2: + entry_id)                               │◄──┘
│ embedding         <768 × float32>              [VEC] │
│ query_text        "Does the EarBuds Pop 3…"    [TXT] │
│ answer            "No. The EarBuds Pop 3 …"          │
│ source_chunk_ids  ["product-headphones-03#chunk-0"] ─┼──► corpus::{chunk_id}
│ t1_key            t1:1f8fa611…350b             [TAG] │
│ dataset_epoch     1                            [NUM] │
│ namespace         product-headphones-03        [TAG] │
│ lane              SPEC                         [TAG] │
│ source_overlap    0                                  │
│ scope             product                            │
│ hit_count         0                                  │
│ created_at        2026-10-15T09:12:44Z               │
└──────────────────────────────────────────────────────┘
  [VEC] [TXT] [TAG] [NUM] = indexed by idx:cache

lru:entries (ZSET) also gets the member 06GKX34SBEKD749SN5JZKRYC10
lru:t1keys:06GKX34SBEKD749SN5JZKRYC10 (SET) holds the key t1:1f8fa611…350b
```

**Promotion.** When Tier 2 serves a hit, the gateway also writes a **new Tier-1 record** for the exact
words of *this* question, pointing to the same `entry_id`. The next identical question then stops at
Tier 1 and skips the embed and the search. It runs in the background and never slows the hit.

The promoted key is **tracked and conditional** (item 4.3). The write adds the key to
`lru:t1keys:{entry_id}` in the same step (§6), so eviction and purge can find it. It is written **only
while `t2:{entry_id}` still exists**. The check and the write are one Lua script. If the entry was
evicted or purged just before, the script finds no `t2:` record and writes nothing. Without the check, a
promotion could land after the removal and leave a Tier-1 key that serves an answer from outside the
cache.

---

## 6. Area 2c — `lru:entries`, the eviction order

The cache has a fixed size: **`round(0.25 × K)` entries**, where `K` is the number of distinct
questions in the **run file**, the workload split the run uses (`interfaces.md` v0.15). The gateway
keeps this limit, not Redis.

- **What it is:** one ZSET. Member = `entry_id`. Score = time of the last access, in Unix
  **nanoseconds**. Lowest score = least recently used.
- **When it is written (`ZADD`):** on a Tier-1 hit, a Tier-2 hit, and a miss write-back.
- **When it exists:** **only if `CACHE_CAPACITY` is set above 0.** The default is `0`, which means
  "no limit". Then the gateway skips every `ZADD` and never trims, so you will **not see this key** in a
  normal `make dev` run.
- **The frozen values on `v2`** (2026-11-16, ADR-035, `data/v2-freeze.json`): `K` is 1,385 for the validation
  file and 1,374 for the test file, so the capacity is **346** and **344** entries. On `v1` (2026-10-23) they
  were 622 and 652, so 156 and 163. The whole workload file is the corpus gate's input, not a run file.
- **Who sets it.** The gateway still defaults to `0`, unbounded. A measured run must set `CACHE_CAPACITY` from
  its run file, and the manifest records it. The 6.2 sweep driver (planned, not built on 21 Nov) reads it from
  `data/v2-freeze.json`. An unbounded run is still admissible, but its hit rate is too high.
- Its name has no `t1:`/`t2:` prefix on purpose: those prefixes are what the index and the purge scan.

**`lru:t1keys:{entry_id}`** sits beside it in the same region (item 4.3). It is a SET of every Tier-1
key written for that entry: the miss key, the promoted keys, and the key of a Tier-1-only entry. Every
Tier-1 write adds to it in the same atomic step as the `t1:` hash, whether or not `CACHE_CAPACITY` is
set, because the purge needs it too. It is in the `lru:` region and not in `entry:{entry_id}` because
eviction lives in `cache/`, and `cache/` never reads the dependency records. It is deleted with its entry.
It is not a dependency record, so the rule that `dep:*` and `entry:*` are never evicted is not touched.

**Trim**, after each miss write-back (`cache/capacity.go:TrimToCapacity`):

```
lru:entries   (ZSET, sorted by score = last access, Unix nanoseconds)

   score                    member (entry_id)
   1792050764123456789      06GKX34SBEKD749SN5JZKRYC10   ◄ oldest  ┐ victims
   1792050799000000000      06GKX34SBFPX9NHGTGKEDQ3XJC             ┘ (count − capacity)
   ──────────────────────────────────────────────────── cut here ────
   1792050812000000000      06GKX3B0…                              kept
   …
   1792062461314392064      06GKX9QZ…                    ◄ newest

1. ZCARD lru:entries                     how many entries?
2. ZRANGE lru:entries 0 (excess−1)       the oldest ones are the victims
3. for each victim, one Lua script:
     SMEMBERS lru:t1keys:{id}            every Tier-1 key written for it
     HGET t2:{id} t1_key                 the older single pointer (entries with no SET)
     for each such key:
       DEL t1:{…}  only if its entry_id field is still {id}      both tiers die together
     DEL  t2:{id}
     DEL  lru:t1keys:{id}
     ZREM lru:entries {id}
```

Both tiers must go together. If only `t2:` were deleted, Tier 1 would keep serving the answer from a
plain hash lookup, and the capacity limit would measure nothing. A promoted key or a Tier-1-only key is
a Tier-1 key too, so it goes with the rest. The delete is conditional for the reason given in §8: a
newer entry may have reused the key. The trim never touches `dep:*` or `entry:*`.

---

## 7. How one request touches Redis

Every `/ask` request goes down this path. Each arrow is labelled with the Redis command it sends.

```
POST /ask { question, product_id }
  │   body over 8 KiB ──► 413;  empty question or blank product_id ──► 400
  │   (both before any Redis command and before any record)
  ▼
① TIER 1 ─── HGETALL t1:{sha256(normalize(q) \x00 product_id)}
  │      found ──► TIER1_HIT: return the stored answer
  │                ZADD lru:entries               (only if capacity is set)
  │ not found
  ▼
② IN PARALLEL
     embed the question       Ollama, "search_query: …"            no Redis
     Retrieve (Python)        FT.SEARCH idx:corpus  KNN 5   ─► up to 5 chunk IDs + texts
                              (+ up to 2 filtered KNN searches: this product's chunks, its category's policy; §3.4)
  │
  ▼
③ lane + namespace from the 5 chunk IDs                            no Redis, pure Go
  │
  ▼
④ TIER 2 ─── FT.SEARCH idx:cache "(@namespace:{ns})=>[KNN 1 …]"
  │      candidate passes the reuse rule ──► TIER2_HIT: return its answer
  │                HINCRBY t2:{id} hit_count 1        (background)
  │                ZADD lru:entries                   (only if capacity is set)
  │                HSET t1:{this question's key} + SADD lru:t1keys:{id}
  │                                                   (promotion, background, only if t2:{id} exists)
  │ no candidate, or refused
  ▼
⑤ MISS ─── wait for the one generation slot (admission);
           identical questions share one generation (coalescing)
     Python Answer:  HMGET corpus::{chunk_id} text doc_id ordinal  × 5
                     (reads by ID, no second search)
     the LLM writes the answer; if it writes NO_ANSWER, Python returns one fixed sentence
     with no_answer = true, and the gateway serves it and STOPS: nothing below runs (ADR-029)
  │
  ▼
⑥ WRITE-BACK  (new entry_id)  — only if the dataset epoch did not move during generation (§8)
     HSET t1:{key}        answer, source_chunk_ids, model_used, created_at, entry_id
     SADD lru:t1keys:{entry_id} t1:{key}      (one MULTI with the HSET above)
     HSET t2:{entry_id}   embedding, query_text, answer, source_chunk_ids, t1_key,
                          dataset_epoch, source_overlap, hit_count, created_at,
                          namespace, lane, scope, product_id
     ZADD lru:entries     (if capacity set)
     trim                 ZCARD → ZRANGE → one Lua script per victim (§6)
     register             dep:{chunk_id} and entry:{entry_id}, by the one writer (§8; configuration 5 only)
  │
  ▼
MISS: return the new answer
```

Some details that matter:

- **A failed cache write never fails the request.** The answer is already generated, so it is served
  and the error is only logged. The same holds for `HINCRBY`, `ZADD` and promotion.
- **If the embedding or the retrieval fails, or retrieval returns no chunk,** Tier 2 is skipped and
  the request goes to the miss path.
- **If the embedding failed,** the write-back has no vector, so no `t2:` record is written. Tier 1
  still is.
- **If retrieval failed,** Python searches the corpus itself during `Answer`.
- **If the namespace is empty,** Tier 2 is not searched at all.

---

## 8. Area 3 — invalidation (built in item 4.1)

`gateway/internal/deps/` is the only code that writes `dep:*` and `entry:*`. One writer goroutine does
it, fed by one channel. What follows is what `interfaces.md` §E and ADR-008 require, as built. The epoch
guard is built in item 4.2 (below).

**These records exist in configuration 5 only** (ADR-036, 18 Nov 2026). In configurations 1 to 4, the gateway
has no dependency map. A write-back registers nothing, so no `dep:*` or `entry:*` key is written. The hit path
skips the tombstone check, and there is no epoch guard. `POST /invalidate` answers `503`. This is on purpose:
`(3, on)` must keep its stale answers, as a cache without invalidation would, so that RQ3 can compare it with
`(5, on)`.

**`dep:{chunk_id}`** is a SET of every `entry_id` whose answer used that chunk — the
`source_chunk_ids` field, turned around. It is the "reverse index" that lets a chunk edit find every
answer built on it. After each write-back the gateway sends the entry to the writer, which adds the
`entry_id` to the SET of each of its source chunks.

**`entry:{entry_id}`** is a HASH with two fields: `t1_key` and `source_chunk_ids` (a JSON array). The
writer creates it in the same transaction as the `dep:` entries. It exists because a write-back with no
vector (the embedding failed) writes Tier 1 only. That entry has no `t2:` record to read `t1_key`
from, so without `entry:` its Tier-1 copy could not be purged. The Makefile counts it as a thesis key
(`demo-reset`), `make footprint` refuses to delete it, and a test checks that the trim never deletes
`dep:*` or `entry:*` keys (`capacity_test.go:TestEvictionLeavesDependencyRecordsAlone`). Only the purge
deletes them, so an evicted entry can stay listed in a `dep:` SET. Purging it later does nothing to the
tiers and removes its `entry:` record.

```
a chunk is edited:  policy-warranty#chunk-0        (rag.edit posts it to POST /invalidate, item 4.4)
      │
      ▼
SMEMBERS dep:policy-warranty#chunk-0  ─►  { 06GKX34SBE…, 06GKX34SBF…, … }
      │
      ▼
the in-process snapshot now lists these entry_ids  ──  Invalidate returns here;
                                                       a hit on any of them is refused from now on
      │ for each entry_id
      ▼
HGET entry:{entry_id} t1_key  ─►  t1:1f8fa611…
      │
      ▼
one Lua script:  DEL each Tier-1 key listed in lru:t1keys:{entry_id}, in t2:{entry_id}'s t1_key
                 and in entry:'s t1_key  --  only if its entry_id field is still this entry
                 DEL t2:{entry_id}
                 DEL lru:t1keys:{entry_id}
                 ZREM lru:entries {entry_id}
      │
      ▼
DEL entry:{entry_id}          then, after all entries:  SREM dep:policy-warranty#chunk-0 <purged ids>
                              only the entries that were purged (v0.21); an entry whose purge
                              failed stays listed, so a second call finds it again. Redis deletes
                              the set when it is empty.
                              "blind purge": every entry, no judgement

the epoch advances  —  one integer in a file outside Redis, NOT a Redis key (ADR-008)
a write-back whose dataset_epoch differs from the current epoch is discarded   (item 4.2)
```

**Why the Tier-1 delete is conditional.** Tier 1 is keyed by the normalised question. A newer entry for
the same question writes the same `t1:` key. A plain `DEL` from the older entry's purge would remove
the newer entry too. The Lua script compares the `entry_id` field and deletes only on a match, in one
step, so nothing can overwrite the key between the check and the delete. The trim (§6) runs the same
script, so a purge and an eviction agree on what an entry owns.

**The in-process snapshot.** The writer keeps a copy-on-write set of invalidated `entry_id`s and swaps
it in **before** it deletes anything in Redis. A hit reads Redis first and checks the set second, so a
hit that could still see a purged entry also sees its tombstone. If a Redis call fails during a purge,
the failure is counted and logged and the tombstone stays: this process still refuses the entry, but a
restarted process would serve the leftover Redis copy.

**Why the epoch is not in Redis (ADR-008).** If Redis restarts from an old snapshot, the purged entries
come back **and** a Redis epoch counter goes back with them. The check then compares old with old,
agrees, and serves stale data. An epoch in a file outside Redis does not go back, so the mismatch
is seen. The epoch is one integer in the file named by `DATASET_EPOCH_FILE`. The RAG service reads it
first in each call and stamps it. The gateway reads it again at write-back, and discards the write-back on
any difference or read error. The dependency map's writer reads it once more at registration, so an edit
that lands between the write-back and the registration is caught too (item 4.2).

**The three correctness invariants**, all about Redis:

1. **`dep:*` and `entry:*` must never be evicted.** That is why Redis runs `noeviction` and the gateway
   does LRU itself (§1, §6).
2. **Every `t2:` record carries `t1_key`.** Otherwise purge and trim cannot find Tier 1 (§5.2).
   `entry:` carries it too, for the Tier-1-only entry. Every Tier-1 key, promoted ones included, is also
   in `lru:t1keys:{entry_id}` (item 4.3).
3. **Write-back is guarded by the epoch.** Otherwise a generation still running during an edit writes
   the old answer back after the purge. Built in item 4.2.

---

## 9. Known gaps — where the code and the contract differ

1. **Resolved in `interfaces.md` v0.23 (ADR-018).** The Tier-1 key includes `product_id`, as
   `t1:{sha256(normalized_query "\x00" product_id)}`. It was built on 2026-09-09 without a decision.
   ADR-018 keeps it and records why: on `v1` no normalised question is shared across products, so it
   changes no hit.
2. **Resolved in `interfaces.md` v0.32 and v0.37.** §D now lists `namespace` and `lane` (both indexed)
   and `scope` (stored, not indexed).
3. **`source_overlap` is always 0.** §D calls it "last overlap score computed for this entry". The
   write-back never sets it and nothing updates it. The real overlap is in the evaluation log, as a
   counterfactual: no decision reads it (ADR-019).
4. **Resolved in `interfaces.md` v0.18.** §E used to name a Redis key `dataset:epoch`, which ADR-008
   forbids. §E now names the epoch file (`DATASET_EPOCH_FILE`).
5. **Resolved in `interfaces.md` v0.19 (item 4.3).** `t1_key` used to be the only record of a Tier-1
   key, so a promoted key (§5.5) was not found by trim or purge, and a Tier-1-only entry left an orphan
   when evicted. Now every Tier-1 key is recorded in `lru:t1keys:{entry_id}` (§6), the promotion is
   written only while `t2:` exists, and the trim and the purge delete every listed key that still names
   the entry. Keys promoted before this change are not cleaned up: a measured run starts on a cache it
   wrote itself (run rule 11).

---

## 10. Glossary of thesis terms

| Term | Meaning |
| :--- | :--- |
| **chunk** | A piece of a source document. The unit that is embedded, searched and cited. |
| **`chunk_id`** | `{doc_id}#chunk-{ordinal}`, e.g. `policy-warranty#chunk-0`. Stable inside one dataset version. |
| **`doc_id`** | The source document's name. Starts with `product-` or `policy-`. Equals the JSON file name. |
| **`ordinal`** | A chunk's position in its document, from 0. |
| **`dataset_version`** | The corpus build: the frozen `v1`, or `dev-v0`, which was retired on 2026-10-29. Changing the chunking means a new version. |
| **embedding** | A 768-number vector of a text, from `nomic-embed-text` via Ollama. |
| **`entry_id`** | The ULID of one cached answer. Shared by its `t1:` record, its `t2:` key and `lru:entries`. |
| **`t1_key`** | The Tier-1 key stored inside the Tier-2 record, so Tier 1 can be found from an `entry_id`. |
| **provenance / `source_chunk_ids`** | The chunks an answer was generated from. The core of the reuse rule and of invalidation. |
| **lane** | SPEC, POLICY or MIXED: the kind of question, from the policy fraction of its retrieved chunks. |
| **namespace** | The cache group a question is searched in: a product (SPEC), a policy document plus the product, `{policy}@{product}` (POLICY), or the pair `{product}\|{policy}` (MIXED). |
| **vote** | How the POLICY namespace picks its policy document: the one with the most retrieved chunks (ADR-028). |
| **fallback answer** | The fixed sentence served when the model writes `NO_ANSWER`. Never cached (ADR-029). |
| **scope arm** | A built, switched-off option that shares a policy answer across the products of a category (ADR-030, ADR-031). |
| **`dataset_epoch`** | The corpus version an answer was made under. Used to reject stale write-backs. The epoch file's value (≥ 1) since item 4.2. |
| **write-back** | Writing a new answer into both tiers after a miss. |
| **promotion** | After a Tier-2 hit, also writing a Tier-1 record for the exact words of that question. |
| **capacity, K** | Cache size = `round(0.25 × K)` entries; `K` = distinct questions in the run file. On `v2`: 1,385 (validation) or 1,374 (test), so 346 or 344 entries. On `v1`: 156 or 163. |
| **τ (tau)** | The similarity threshold for Tier 2. Swept, never hand-set (demo default 0.85). |
| **θ (theta)** | The source-overlap threshold. **Not served and not swept** (ADR-019): the overlap is logged as a counterfactual only. `REUSE_THETA` (default 0.60) sets the threshold of that logged verdict. |
| **support gate** | The check that a cached answer is supported by the new question's retrieved text (`τ_s = 0.6`). |
| **TIER1_HIT / TIER2_HIT / MISS** | Which path served the request. |

---

## 11. Look for yourself (read-only commands)

```sh
redis-cli CONFIG GET maxmemory-policy            # must say noeviction
make redis-check                                 # checks noeviction and maxmemory 0
redis-cli FT._LIST                               # which indexes exist
redis-cli FT.INFO idx:corpus                     # schema and num_docs
redis-cli --scan --pattern 'corpus::*' | wc -l   # how many chunks
redis-cli HMGET 'corpus::policy-warranty#chunk-0' doc_id kind text
redis-cli --scan --pattern 't1:*'                # Tier-1 keys
redis-cli --scan --pattern 't2:*'                # Tier-2 keys
redis-cli HMGET t2:<entry_id> query_text answer namespace lane t1_key hit_count
redis-cli ZRANGE lru:entries 0 -1 WITHSCORES     # empty unless CACHE_CAPACITY > 0
make corpus-index-check                          # is the index in Redis the corpus on disk? (DATASET_VERSION, default v2)
```

`HGETALL` on a `corpus::` or `t2:` key prints the vector as unreadable bytes. Use `HMGET` with field
names instead.

**Two ways to empty the cache, for two purposes** (run rule 11, `interfaces.md` §H v0.14, ADR-010):

| Purpose | Command | What it deletes |
| :--- | :--- | :--- |
| A measured run | `make cache-reset` (item 4.4) | `t1:`, `t2:`, `lru:`, `dep:` and `entry:` keys, found with `SCAN` and deleted with `UNLINK`. Never `corpus:` or `docmeta:`, never `FLUSHDB`. It refuses while a gateway is running. |
| A demo | `make demo-reset` | Everything (`FLUSHALL`). Then it restores `data/dev-v0/` from git and re-ingests `dev-v0`. **It refuses while Redis holds any corpus chunk that is not `dev-v0`** (a guard added on 2026-10-29), so with `v1` loaded it changes nothing. The demo moves to `v1` in Phase 8. |

A measured run must **start with an empty cache**. Entries left by an earlier process (for example, one
that ran the gate-off arm) would otherwise be served under the wrong label. Invariant I9 checks this from
`raw/` alone, and a run that breaks it is not admissible. Phase 4 defined the reset: `make cache-reset`,
named by run rule 11 (`interfaces.md` v0.21). The older `loadgen_footprint.py flush-cache` refuses
whenever any `dep:` or `entry:` key exists.

**Do not run `FLUSHALL` or `FT.DROPINDEX` by hand.** For a demo, use `make demo-reset`, and stop the
gateway first. `FT.DROPINDEX` alone keeps the `t2:` hashes; when the gateway restarts it re-creates `idx:cache`,
which picks them up again, so a warm cache looks cold. `FLUSHALL` under a running gateway deletes
`idx:cache`, and new `t2:` records are then written into no index, so Tier 2 never hits and nothing
reports an error.
