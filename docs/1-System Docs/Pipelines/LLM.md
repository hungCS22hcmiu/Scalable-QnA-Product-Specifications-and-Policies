# The LLM pipeline — one model, one slot, one fixed envelope

**For:** the author, as a blueprint for a generation figure and an envelope figure, and for the supervisor.
**Describes:** the code at commit `4c1affe` (14 Nov 2026); the prompt and the fallback (§1 step 5, §2) at `e1b06a9`
(29 Nov 2026). The decisions are ADR-003 (one slot), ADR-017 (no prompt cache), ADR-029 (the prompt and the
never-cached fallback, 13 Nov 2026) and ADR-038 (each case stated, refusals kept apart from answers, 29 Nov 2026).
**About the numbers:** speeds and memory are from functional runs on `v1` at pressure 1–2. **None is
citable**; μ_gen is re-measured in Phase 7.

**The message, in one sentence:** *every miss waits for the same single generation stream, on a model whose memory is
fixed when it loads.*

---

## 1. The generation call (a blueprint for Ch. 3)

```mermaid
flowchart LR
    G["gateway<br/>holds the one permit"]
    subgraph P["rag.server (Python)"]
        direction TB
        E1["read the epoch"] --> F1["fetch the 5 chunk texts"]
        F1 --> PR["build the prompt<br/>(system text + template, §2)"]
    end
    subgraph O["Ollama 0.40.19 (native on the host, with the GPU)"]
        direction TB
        SV["ollama server"] --> RN["llama-server runner<br/>Qwen 3.5 2B q4_K_M<br/>-np 1 (one slot) · -c 8192<br/>prompt cache OFF · checkpoints OFF"]
    end
    G -- "gRPC Answer<br/>(5 chunk IDs)" --> E1
    PR -- "HTTP POST /api/generate<br/>system · stream: false · think: false · num_ctx: 8192" --> SV
    RN -- "response text" --> PR
    PR -- "one terminal chunk:<br/>text (or the fallback) · source_chunk_ids · model · epoch · no_answer" --> G

    classDef miss fill:#fdeccc,stroke:#E69F00,color:#5a3d00
    class G,E1,F1,PR,SV,RN miss
```

**Step by step:**
1. The gateway already holds the **one permit** ([`whole Request.md`](whole%20Request.md) ⑦). It calls `Answer` with
   the 5 chunk IDs it retrieved.
2. `rag.server` reads the **epoch first**, fetches the 5 chunk texts by ID, and builds the prompt.
3. It posts to Ollama's `/api/generate` with the frozen settings: model `qwen3.5:2b-q4_K_M`, the **system text**,
   **`think: false`**, **`num_ctx: 8192`**, `stream: false`, 120 s timeout. No call can override them. Each call opens
   its own connection, so closing it stops the generation: if the gateway cancels `Answer` (the client left),
   `rag.server` closes the request and sends nothing (F-L, closed 10 Nov 2026). Ollama still frees the slot only
   after it has read the whole prompt, up to about 2 s.
4. Ollama hands the prompt to its **runner**, a `llama-server` process started with **one slot** (`-np 1`). A second
   request waits until the first one is finished.
5. `finalize()` removes every part of the text that refuses to answer. If no real answer is left, the text becomes the
   fixed fallback sentence and `no_answer` is set (§2).
6. The text comes back as **one** gRPC message, with the source chunk IDs, the epoch and `no_answer`, which the
   write-back uses.

## 2. The prompt (ADR-029; changed by ADR-038 on 29 Nov 2026)

The prompt has two parts. The **system text** (`generate._SYSTEM_PROMPT`) sets the rules:

```
You answer shoppers' questions about one product and the store's policies.
Use only the facts given with the question.

Rules:
- Answer in one or two short sentences.
- Start with the answer itself.
- Never mention the facts, the context, a document, or where the information comes from.
- Do not greet the shopper. Do not repeat the product's name.
- Use the exact numbers and terms from the facts.
- If the facts give different answers for different cases (for example new or renewed, opened or unopened), state each case briefly.
- If the facts do not answer the question, reply with exactly: NO_ANSWER

Example
Facts: Unopened items can be returned within 30 days of delivery for a full refund.
Question: I never opened the box. Can I still send it back?
Answer: Yes. Unopened items can be returned within 30 days of delivery for a full refund.

Example
Facts: New items can be returned within 15 days. Renewed items can be returned within 60 days.
Question: How long do I have to return it?
Answer: New items within 15 days; renewed items within 60 days.
```

The **user template** holds the chunks, in rank order, and the question:

```
Facts:
<chunk 1 text>

<chunk 2 text>
...

Question: <question>
Answer:
```

There is no chat history: each answer depends only on the question and its chunks, which is what makes a cached
answer reusable at all.

**Why this prompt.**
- **Short answers that use the facts' own words.** The old prompt's answers often said "based on the context" or
  "according to the provided text". Those words tell a shopper nothing, and they lower the support gate's score on
  a right answer. On 120 seeded questions, such phrases fell from 88 answers to 23 (`make prompt-probe`, `citable:
  no`, Entry 8; measured on the ADR-029 prompt, before ADR-038).
- **No product name.** An answer that repeats the product's name cannot be reused for another product; this mattered
  for the scope arm (ADR-030), which is off.
- **State each case** (ADR-038). "What is the return window for this laptop?" retrieves two policies: new (30 days) and
  renewed (90 days). The model sometimes read two answers as no answer, and refused a question the facts do answer.
  The rule and the second example tell it to give both.
- **A sentinel instead of a free refusal.** `NO_ANSWER` is easy to find in the text; "I don't know" in the model's own
  words is not. The model still writes such refusals sometimes, so the check below looks for both.

**How a refusal is handled** (`finalize()`, ADR-038). The text is split into clauses, after `.`, `!`, `?`, `;` or a line
break. Every clause that refuses is dropped: one that holds the sentinel, in any case, or a refusal in the model's own
words ("the facts do not mention …", "is not provided"). Then:
- **Something real is left** (at least three words): it is served as the answer, and can be cached.
- **Nothing real is left:** the customer gets one fixed sentence, *"Sorry, I don't have that detail for this product.
  Please check the product page or contact our support team."* The gateway serves it and never caches it
  ([`write-back.md`](write-back.md) ⓪).

**How often it refuses** (functional checks, `citable: no`). On answerable questions, the ADR-029 prompt said `NO_ANSWER`
6 times in 100, against the old prompt's "don't know" 10 times in 100. ADR-038 was checked on small sets: on 20
questions with no answer in the facts, correct refusals rose from 8 to 13, so the model still answers some questions
it should refuse.

**Pinned.** `generate.prompt_sha256()` is the sha256 of the system text, a zero byte and the template
(`dd51a127…`; `7a6acf97…` before ADR-038). A test pins it, and every run manifest records it. Answers generated under
the two hashes do not pool. **The old one-part prompt lives on only in the
reference writer** (`experiments/judge/reference-prompt-v1.txt`, ADR-023), so the judge's references did not change
when the served prompt did ([`Judge and noise floor.md`](../Evaluation/Judge%20and%20noise%20floor.md)).

## 3. Why one slot, and what it means

- **Ollama 0.33.2 refused parallel requests for Qwen 3.5's architecture** (a hybrid with Gated DeltaNet in three of
  every four layers) and started the runner at one slot whatever `OLLAMA_NUM_PARALLEL` asked. The old frozen value of 4
  **was never served** (finding F1, ADR-003).
- **Ollama 0.40.19, used since 4 Dec 2026 (ADR-041), can serve more.** The study stays at one slot; item 7.0b decides
  Phase 7's count.
- So the gateway grants **one permit**, and `make env-check` checks the live runner's slot count.
- **Consequence:** capacity is set by this one stream and the hit rate (`λ_max = min(μ_gen/(1 − h), μ_hit/h)`). The
  cache is the only way to serve more questions on this machine.

## 4. The memory envelope (a blueprint for an envelope figure)

```mermaid
flowchart TB
    subgraph M["the fixed hardware envelope (one host)"]
        direction TB
        OA["other apps on this machine<br/>(their share is checked before every run)"]
        subgraph S["the system under test"]
            direction LR
            L["LLM runner<br/>footprint 3.03–3.07 GB at load<br/>(also loads a vision encoder, 855 MB, never used)"]
            EMB["embedding runner<br/>nomic-embed-text<br/>≈ 0.37 GB (Ollama's estimate)"]
            RD["Redis Stack"]
            GW["gateway (Go)"]
            RS["rag.server (Python)"]
            K6["k6 load generator<br/>(co-hosted, ADR-001)"]
        end
    end
    PL{"memory pressure<br/>1 green · 2 yellow · 4 red"} -. "a measured run needs green" .-> S
```

**The four facts to put on this figure:**
- **Memory is fixed when the runner loads**: about **3.03–3.07 GB** (read with macOS `footprint`, never RSS or
  Ollama's own `/api/ps`, which said 1.6 GB). Admitting requests adds none, **because the prompt cache is off**.
- **The prompt cache was a hidden leak** (ADR-017). Ollama starts `llama-server` with its prompt cache on, up to 8 GB.
  50 distinct prompts grew the footprint from 3,066 to 7,088 MB, and none of the saved entries was ever reused. RSS
  hid it, because macOS compresses those pages. Now `LLAMA_ARG_CACHE_RAM=0` and `LLAMA_ARG_CTX_CHECKPOINTS=0`; over 300
  distinct prompts the footprint rose 1 MB.
- **The context checkpoints are off too.** Left on, they gave a repeated prompt free prefill (0.05 s instead of 1.29 s),
  which would hand the no-cache baseline a hidden second cache under Zipf.
- **A run counts only in green pressure.** The machine also runs other projects, so the memory left for the system
  is less than the envelope's total. The pressure level is checked before every model load, every time.

## 5. Before any run: the checklist (a small figure, optional)

```mermaid
flowchart LR
    A["after every reboot:<br/>make ollama-env"] --> B["make env-check<br/>slots = 1 · num_ctx 8192 · Ollama 0.40.19<br/>weights blob · cache 0 · checkpoints 0"]
    B --> C{"pressure level"}
    C -- "1 green" --> D["run"]
    C -- "2 or 4" --> E["close apps, check again<br/>(a citable run is discarded)"]
```

`make ollama-env` sets the slot count and these two variables in Ollama.app's environment and restarts it. `make env-check` reads the
**live runner** (its command line and its own `/props`), never the requested values, and fails closed. The Ollama app
itself is not used during a run, and its auto-update stays off.

## 6. Key numbers

| Quantity | Value | Status |
| :--- | :--- | :--- |
| model | Qwen 3.5 2B, 4-bit `q4_K_M`, weights blob pinned | frozen |
| `num_ctx` · slots · `think` | 8192 · 1 · false | frozen |
| footprint at load | 3.03–3.07 GB | measured, `v1`, not citable |
| KV memory | 12 KiB per token (6 of 24 layers keep KV); 96 MiB at 8192 | measured (ADR-003) |
| prefill speed (median) | about 480–510 tokens/s | 50 prompts, ADR-017, not citable |
| decode speed (median) | about 36–37 tokens/s | 50 prompts, ADR-017, not citable |
| one answer | about 1.3 s reading the prompt + 2.0 s generating | `v1` update-set run, not citable |
| μ_gen | 28.2 tok/s ≈ 0.19 req/s | **planning figure** until Phase 7 (ADR-003) |

## 7. Why this model

The study first froze **Gemma 4 E4B**, which put the machine into yellow pressure even at its lightest setting; Gemma 4
E2B used 7.7 GB at one slot. **Qwen 3.5 2B** fits: its hybrid layers keep KV in only 6 of 24 layers, so its context
memory is small. The price is that Ollama serves it at one slot. Changing the model or the serving stack now would void
every comparison (frozen).

## 8. Open points

- **The runner's batch size is not fixed** (ADR-017 §F3): Ollama gives it `-b 512` or `-b 1024` for a reason not yet
  known, and `env-check` neither pins nor records it. It changes prefill speed. Decide before Phase 7.
- ✅ **A cancelled request kept generating** (finding F-L): closed on 10 Nov 2026 (`03a05a8`). `rag.server` now closes
  its Ollama request when the gRPC call ends. Residual: up to one prompt read (about 2 s) before the slot is free.
- **Shutdown has a grace on both sides.** `rag.server` waits up to `RAG_SHUTDOWN_GRACE_S` (60 s) for calls in flight
  on SIGTERM, and the gateway waits up to 60 s for its requests
  ([`cmd-gateway.md`](../Codebase/gateway/cmd-gateway.md)).

## 9. Drawing notes

- **The generation figure:** three boxes left to right (gateway, `rag.server`, Ollama), with the frozen settings
  written **on the arrow** to Ollama. The one-slot runner is the point: draw it as a single lane.
- **The envelope figure:** one big box (the fixed envelope, no size written on it) with the system's processes inside and the runner as the biggest block,
  labelled with its footprint. Put the pressure check outside, as a gate.
- Colours: the generation path in the miss orange `#E69F00`.
- Do **not** write "bounds memory" anywhere near admission control: ADR-003 withdrew it.

## 10. Sources

`rag/src/rag/generate.py`, `server.py`, `config.py`; `experiments/scripts/env_check.py`; ADR-003, ADR-017;
`docs/work/2026-10-29-ollama-prompt-cache/`; [`envelope-and-load.md`](../Codebase/experiments/envelope-and-load.md).
