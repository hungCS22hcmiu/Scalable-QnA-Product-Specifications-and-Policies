# The RAG pipeline — from documents to five ranked chunks

**For:** the author, as a blueprint for the ingestion figure (D5) and a new retrieval figure, and for the supervisor.
**Describes:** the code at commit `4c1affe` (14 Nov 2026). Retrieval changed twice after 30 Oct: ADR-020 (keep only
the product's category of policy) and ADR-021 (refill other products' places with this product's chunks); its
version string is `adr-021`. **About the numbers:** corpus counts are from the frozen
`v1` (ADR-015). The routing measurements in §5 are from the `v1` validation split and are **not citable**.

**The message, in one sentence:** *the corpus is chunked and embedded once, offline; online, retrieval returns five
ranked chunks scoped to the product, and those chunk IDs decide both the cache partition and the evidence the cached
answer is checked against.*

RAG here has two halves that never run at the same time: **offline** (build the index) and **online** (answer a
retrieval call).

---

## 1. Offline: ingestion (the blueprint for D5)

```mermaid
flowchart LR
    F["data/v1/*.json<br/>152 products + 12 policies<br/>(164 files)"] --> T["one text per document<br/>product: title, category, specs<br/>policy: title + text"]
    T --> S["SentenceSplitter<br/>256 tokens, overlap 40"]
    S --> C["539 chunks<br/>491 product + 48 policy<br/>ID = {doc_id}#chunk-{n}"]
    C --> E["nomic-embed-text<br/>'search_document: ' + text<br/>768 numbers"]
    E --> R[("Redis corpus::{chunk_id}<br/>idx:corpus · FLAT · cosine · 768")]
    R --> EP["advance the dataset epoch<br/>(only after every chunk is written)"]
```

**Step by step** (`make ingest`, `rag/src/rag/ingest.py`):
1. **Load** every JSON file in `data/v1/`. Each file's `doc_id` must equal its name and start with `product-` or
   `policy-`; anything else stops the ingest, because the reuse rule reads the kind from that prefix.
2. **Make one text per document.** A product becomes `Product: … / Category: … / Specs: - key: value` lines; a policy
   becomes its title and its text.
3. **Split** with LlamaIndex's `SentenceSplitter` at **256 tokens with 40 overlapping** (frozen). Products are short and
   give about 3.2 chunks each on average; each policy gives 4.
4. **Name each chunk** `{doc_id}#chunk-{n}`, numbered from 0 inside its document. This ID is used everywhere after:
   in the reuse rule, the dependency map and every log record. Metadata (`doc_id`, `kind`, `category`, ...) is stored
   but **kept out of the embedded text**.
5. **Embed** each chunk with `nomic-embed-text` (served by Ollama), with the **`search_document:` prefix**.
6. **Write** to Redis as `corpus::{chunk_id}` hashes, indexed by `idx:corpus`: a **FLAT** index (exact search, frozen;
   never HNSW), cosine distance, 768 float32. The store waits until the index is complete before anything searches it.
7. **Advance the dataset epoch**, last. A generation in flight during a rebuild then carries the old epoch, and its
   write-back is discarded.

**One more offline step, for the scope arm only** (`make docmeta`, `rag/src/rag/docmeta.py`, ADR-030). It writes one
`docmeta:{doc_id}` hash per document: the category of every document, and for each product its title vector and its
product-bound words. The gateway reads them at start only when the scope arm is on. The arm is off (ADR-031), so the
served path never reads them.

## 2. Online: one `Retrieve` call (a new figure, suggested for Ch. 3 §3.4)

```mermaid
flowchart TD
    Q["Retrieve(query, top_k = 0 → 5, product_id)"] --> EP["read the dataset epoch FIRST"]
    EP --> EM["embed the query<br/>'search_query: ' + question"]
    EM --> KNN["KNN over idx:corpus<br/>top 5, whole corpus"]
    KNN --> PID{"product_id given?"}
    PID -- "no (offline tools only;<br/>/ask always has one)" --> OUT
    PID -- "yes" --> DROP["(a) drop chunks of OTHER products<br/>(after ranking; policy chunks stay)"]
    DROP --> REF{"(b) no policy chunk ranked,<br/>and slots were freed?"}
    REF -- "yes" --> FILL["refill those slots with this product's<br/>best unused chunks (one search<br/>inside the product, ADR-021)"]
    REF -- "no" --> OWN
    FILL --> OWN{"(c) this product's own chunk<br/>present?"}
    OWN -- "no" --> SPL["one small search inside this product,<br/>put its best chunk first,<br/>drop the lowest survivor"]
    OWN -- "yes" --> CAT
    SPL --> CAT{"(d) a policy chunk of<br/>ANOTHER category?"}
    CAT -- "yes" --> SWP["one search over this category's policies;<br/>swap each foreign policy chunk for the<br/>best unused one (ADR-020)"]
    CAT -- "no" --> OUT
    SWP --> OUT["response:<br/>chunk_ids (ranked) · scores · texts (aligned) · epoch"]

    classDef t2 fill:#d6e9f8,stroke:#0072B2,color:#00315a
    class Q,EP,EM,KNN,PID,DROP,REF,FILL,OWN,SPL,CAT,SWP,OUT t2
```

**Step by step** (`rag/src/rag/server.py` and `retrieve.py`):
1. **Read the epoch first**, before any chunk text (order rule 1, `interfaces.md` §E). Read after, a retrieval that
   overlapped an edit would carry the new epoch over the old text.
2. **Embed the query** with the `search_query:` prefix. The two prefixes differ on purpose; omitting one makes every
   similarity worse with no error.
3. **Search** the whole corpus for the top 5 chunks.
4. **Scope to the product.** Every `/ask` carries a `product_id` (ADR-025). Four steps, in this order:
   - **(a) Drop chunks of other products, after ranking.** Policy chunks stay only because they ranked. An earlier
     version filtered **before** ranking to "this product or any policy"; in a small corpus that filled the five places
     with policy chunks, pushed plain spec questions into the POLICY lane, and served one product's answer for another
     (a real false hit, 10 Sep 2026).
   - **(b) Refill a pure spec retrieval** (ADR-021, 31 Oct 2026). The top five come from the whole corpus, so for a spec
     question most of them are other products' chunks, and dropping them often left a single chunk: 231 of 431
     validation spec questions kept only one chunk of their own product. An answer in another chunk was then "not in
     the context", and two paraphrases kept two different single chunks, so the gate refused a correct reuse. Now, when
     no policy chunk ranked, the freed places are refilled with this product's best other chunks, by score. When a
     policy chunk did rank, nothing is refilled, so the policy share, and so the lane, cannot move.
   - **(c) Make sure the product's own chunk is there.** If it did not rank, one small search inside the product finds
     its best chunk, which goes first and pushes out the lowest survivor. This can only lower the policy share.
   - **(d) Keep only the product's category of policy** (ADR-020, 31 Oct 2026). Policy documents are per category (a
     laptop's return window differs from a phone's), but nothing in the ranking knew the product's category: 13 of 170
     validation policy questions ranked another category's policy first. Now each policy chunk of another category is
     swapped for the best unused policy chunk of this category, so the number of policy chunks, and the lane, stay the
     same.

   Steps (b), (c) and (d) each run one more filtered search only when needed, and each such search embeds the question
   again. In practice a call makes one to three searches.
5. **Return** the ranked `chunk_ids`, their `scores`, their `texts` (built from the same list, so `texts[i]` belongs to
   `chunk_ids[i]`), and the epoch.

**What the gateway does with it** ([`whole Request.md`](whole%20Request.md) ④–⑥): the chunk IDs give the **lane and
namespace**, and the texts are the **evidence** the support gate checks the cached answer against.

## 3. Online: the `Answer` call reuses the same chunks

```mermaid
flowchart LR
    A["Answer(query, retrieved_chunk_ids, product_id)"] --> EP["read the epoch first"]
    EP --> D{"chunk IDs sent?"}
    D -- "yes (normal)" --> F["fetch exactly those chunks by ID<br/>keep their rank order<br/>a missing one is dropped, never replaced"]
    D -- "no (fallback)" --> R["retrieve again,<br/>scoped by product_id"]
    F --> G["generate (LLM.md)"]
    R --> G
    G -- "client cancelled" --> X["stop the Ollama request,<br/>send nothing (F-L)"]
    G --> O["one terminal chunk:<br/>text · source_chunk_ids · model · epoch · no_answer"]

    classDef miss fill:#fdeccc,stroke:#E69F00,color:#5a3d00
    class A,EP,D,F,R,G,O,X miss
```

The gateway already retrieved for this question, so it sends the chunk IDs and Python **does not search again**. This
saves the second query embedding. **Rank order is kept**: generation reads the chunks in order, and the POLICY
namespace takes a vote over these policy chunks (ADR-028); the SPEC namespace is the `product_id`. A chunk that no
longer exists is dropped rather than replaced, because an invented chunk would put text into the answer that no
provenance record accounts for.

**Two things the terminal chunk can carry** (ADR-029, F-L):
- `no_answer: true` when the model wrote `NO_ANSWER`; then the text is one fixed sentence, and the gateway serves it
  without caching it ([`write-back.md`](write-back.md) ⓪, [`LLM.md`](LLM.md)).
- Nothing at all, when the gateway cancelled the call (the client left). `rag.server` then closes its Ollama request
  ([`Admission Control.md`](../Admission%20Control/Admission%20Control.md) §11).

## 4. Key numbers

| Quantity | Value | Source |
| :--- | :--- | :--- |
| documents | 164 (152 products, 12 policies) | ADR-015 |
| chunks | 539 (491 product, 48 policy) | ADR-015, `data-card.md` |
| chunk size / overlap | 256 / 40 tokens | frozen, `rag/src/rag/config.py` |
| top_k | 5 | frozen |
| embedding | `nomic-embed-text`, 768 dimensions, FLAT, cosine | frozen |
| chunks per product | about 3.2 on average | ADR-019 |
| retrieval version | `adr-021` (`RETRIEVAL_VERSION`, `config.py`), written into every run manifest | ADR-021 |
| retrieval time | about 18 ms | `handler.go` comment, `dev-v0`, not citable |

## 5. What retrieval cannot do (measured limits)

These matter because the namespace and the support gate inherit every retrieval error.
- **Overlap is about 1 inside a product.** A product has about 3.2 chunks and retrieval returns 5, so two questions
  about one product retrieve nearly the same chunks, whatever they ask. That is why containment (θ) is logged but not
  served (ADR-019).
- **Condition routing** (which of two sibling policy documents ranks first), on the workload's own questions: **99 of
  121 right (82 %)** with the condition word in the question (98 before ADR-020), 9 of 13 (69 %) without it. When
  wrong, retrieval often picks **the opposite condition**. Since ADR-028 the namespace reads a vote over all retrieved
  policy chunks, not only the first: on the cost run's 158 policy questions the vote picked the gold document 143
  times and the first chunk 131 (offline, not citable).
- **Conditions said in other words:** only **24 of 43** synonym rewrites are routed right (56 %). "Still sealed" goes
  to the *opened* document; "used" goes to the *unopened* one.
- **An unknown `product_id` is not rejected.** A scoped search for it returns nothing, or policy chunks only.

All four are from the `v1` validation split and not citable (`Tier 2.md` §12a; trail
`docs/work/2026-10-30-condition-routing-probe/`).

## 6. Drawing notes

- **D5 (offline)** is a left-to-right line of six boxes. Must show: the chunk-ID scheme, FLAT, the
  `search_document:` prefix, and the epoch advancing **last**.
- **The online figure** is new. Its message: *the product scoping filters after ranking, keeps the product's own
  chunks, and keeps only the product's category of policy.* Draw the four scoping steps as the centre of the figure;
  the rest is context.
- Keep both **separate from D2**: D2 shows retrieval as one box.
- Colours: online retrieval in the Tier-2 blue (it serves the Tier-2 decision); `Answer` in the miss orange.

## 7. Sources

`rag/src/rag/ingest.py`, `retrieve.py`, `server.py`, `store.py`, `embedding.py`; `interfaces.md` §B, §C and §E;
`Redis-Data Structure.md` §3; [`ingestion.md`](../Codebase/rag/ingestion.md), [`serving.md`](../Codebase/rag/serving.md);
`Tier 2.md` §8 and §12a.
