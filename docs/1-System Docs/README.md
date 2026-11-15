# System docs — start here: the thesis, the platform, and how each claim is measured

> **Tóm tắt (VN).** Đây là trang bắt đầu của thư mục. Nó giải thích *luận văn muốn chứng minh điều gì* và *mỗi
> điều được đo bằng gì*; các file khác giải thích cơ chế.
> - **Vấn đề:** trong một môi trường phần cứng cố định, mô hình chỉ sinh được một câu trả lời mỗi lần (~0,19
>   câu/giây). Cách duy nhất để phục vụ nhiều hơn là trả lời từ cache. Nhưng cache chỉ được phép "trúng" khi câu
>   hỏi thật sự lặp lại; trúng nhiều hơn mức đó nghĩa là trả lời sai. Vì vậy **an toàn và thông lượng là cùng
>   một bài toán**.
> - **Câu hỏi nghiên cứu:** RQ1 (tải cao, admission control), RQ2 (luật tái sử dụng có tốt hơn ngưỡng
>   similarity cố định không), RQ2a (phần sai mà luật không chặn được), RQ3 (xoá cache khi tài liệu thay đổi).
> - **Đóng góp:** C1 luật tái sử dụng + frontier, C2 invalidation an toàn đa luồng, C3 giao thức đánh giá.
> - **Trạng thái (14/11):** hệ thống đã xây xong (Phase 1–4), bộ chấm điểm đã xong (Phase 5). Các lần chạy cho
>   kết quả chính (Phase 6–7) chưa chạy. Mọi con số hiện có đều `citable: no`.
> - **Cách đọc:** đọc hết trang này, rồi theo bảng đọc ở §12.

**For:** anyone who must understand, explain or defend the thesis: the author, the supervisor, an examiner, a
later work session. **Checked against:** `4c1affe` (2026-11-14), `decisions.md` up to ADR-031, `metrics.md`
`counting-v1`.

**What this folder is.** Files written to be read, not to define anything. The definitions live elsewhere, and
when a file here disagrees with them, the file here is out of date:
- the **contracts** the code must follow: `docs/contracts/interfaces.md` and `docs/contracts/metrics.md`;
- the **decisions** and why they were made: `docs/decisions.md` (an `ADR-NNN` here means an entry there);
- the **folder structure and module boundaries**: `docs/architecture.md`;
- the **plan** and its phases: `docs/super-plan.md`.

---

## 1. The problem in three sentences

- A local language model, running inside a **fixed hardware envelope**, answers **one question at a time**, at
  about 0.19 questions per second (a planning figure, ADR-003). Every repeated question pays that cost again.
- A cache can answer repeated questions in milliseconds, but **a semantic cache can be wrong**: two questions
  can look alike and still need different answers (another product, another condition).
- So the platform must serve more questions **and** stay correct **and** stay fresh when a document changes,
  inside that envelope, without swapping or running out of memory.

## 2. The claim

**In one paragraph.** A semantic cache that reuses an answer only when the new question is similar **within the
same namespace** (the product, the policy document, or both, read from what retrieval returned), and only when the
fresh evidence still **supports** the stored answer, gives more safe reuse than the best fixed similarity
threshold at a false-hit budget δ = 5 %, on a held-out split. Behind admission control at the envelope's one
generation slot, that safe reuse turns into more answered requests per second, with overload refused openly and
memory flat. What the rule cannot close (two questions with the same evidence and an opposite condition) is
measured and reported beside the claim, not hidden in it.

**What is not claimed as new.** Reuse gated on retrieval context (GroundedCache and FinCacheServe, both 2026).
The support gate (taken from GroundedCache at its published threshold 0.6). Dependency-based invalidation and
admission control (classic techniques). **What is new:** the namespace partition, the frontier that measures the
whole rule with each part separable, the residual reported as its own number, and a measured system that turns
safe reuse into capacity inside one fixed envelope.

**The served Tier-2 rule today** (ADR-019): `sim(q, e) ≥ τ` **and** `namespace(q) = namespace(e)` **and** the
support gate, where the gate is an on/off arm (ADR-010). Containment (θ, the overlap of retrieved chunks) is
**logged, not served**: inside one product it is about 1 whatever is asked. The full story of how the rule got
here is in [`Tier 2 history.md`](Tier%202%20history.md).

## 3. The system in one picture

```mermaid
flowchart LR
    C["Client<br/>POST /ask"] --> G
    subgraph G["Go gateway"]
        T1["Tier 1<br/>exact match"]
        T2["Tier 2<br/>semantic + reuse rule"]
        AC["Admission control<br/>one permit"]
        DEP["Dependency map<br/>and purge"]
    end
    G <--> R[("Redis<br/>corpus, both tiers,<br/>dependency records")]
    G -- "gRPC: Retrieve / Answer" --> P["Python RAG service<br/>chunking, retrieval"]
    P <--> R
    G -- "embed the question" --> O["Ollama (on the host)<br/>Qwen 3.5 2B, nomic-embed-text"]
    P -- "embed, generate" --> O
    G --> L[("Evaluation log<br/>one record per request")]
```

- **The gateway** owns both cache tiers, the reuse decision, admission control and invalidation.
- **The RAG service** owns the corpus, retrieval and the call to the model.
- **Ollama** serves one generation at a time, inside the fixed envelope.
- **Redis** holds only copies: the corpus of record is the JSON files in `data/v1/`.

## 4. The research questions

| RQ | The question, short | Metrics (`metrics.md`) | Runs that answer it | Status, 14 Nov |
| :--- | :--- | :--- | :--- | :--- |
| **RQ1** | As load rises, how do goodput and latency behave with no cache, Tier 1 only, and the full system? Past saturation, does admission control keep goodput and p99 bounded, with overload refused openly and memory flat? | M01–M05, M17–M19 | Phase 7: the cache ladder 1 → 2 → 5 at three Zipf skews (7.1); governed against ungoverned (7.5) | not run |
| **RQ2** | Does the served rule give a better hit-rate against false-hit-rate frontier than the best fixed similarity threshold, at the same embedder and capacity, on the test split? | M07, M08 (headline), M09, M11, M15, M20 | Phase 6: configurations 3 and 4 swept on validation, the chosen points once on test (6.1, 6.2) | pre-registration in progress (6.1) |
| **RQ2a** | How often do false hits survive every check because both questions retrieve the same evidence and differ only in a condition? | M12 | the same runs, on the B-within stratum (6.4) | not run |
| **RQ3** | When a document changes, does the dependency purge remove exactly the affected answers from both tiers, with fewer stale answers than any time limit at the same hit rate, without stalling the hit path? | M06, M13, M14, M16 | `(3, on)` against `(5, on)` with the 20 edits applied (6.5); the hit path under purges (7.4) | functional checks pass (Phase 4); measured runs not run |

**RQ2 carries the research claim.** RQ2a is its boundary. RQ1 and RQ3 make sure the claim is measured under
real load and under source change. A null result is pre-registered and is still a result (§8).

## 5. The contributions, and the parts of the claim

| Tag | What it is | Explained in |
| :--- | :--- | :--- |
| **C1** | The reuse rule (similarity, namespace, support gate), computed in Go with no model on the hit path, and its **frontier** against configuration 3. Includes a negative finding: containment cannot separate a paraphrase from a same-product trap (ADR-019) | [`Tier 2.md`](Tier%202.md), [`Tier 2 history.md`](Tier%202%20history.md) |
| **C2** | Thread-safe, source-aware invalidation: the dependency map, blind purge of both tiers, the epoch guard | [`Cache_Invalidation/Invalidation.md`](Cache_Invalidation/Invalidation.md) |
| **C3** | The evaluation protocol: one write-once record per request, answers stored by hash, runs declared incomplete rather than analysed, validation for choices and test for results, every figure from raw files | [`Pipelines/Evaluation.md`](Pipelines/Evaluation.md) |
| **S1** Capacity | Measured load follows the model of §6; `h*` lies outside the reachable range of `h` | §6 below |
| **S2** Stability | Past saturation: goodput falls at most 10 % below its peak, p99 stays within 2× its earlier value, memory stays green, the excess gets `503` | [`Admission Control.md`](Admission%20Control/Admission%20Control.md) |
| **S3** Correctness | The gain holds at δ and under source change | [`Pipelines/Judge and noise floor.md`](Pipelines/Judge%20and%20noise%20floor.md) |
| **S4** Safety under mutation | Purges run under load without stalling the read path | [`Invalidation.md`](Cache_Invalidation/Invalidation.md) |

The weighting is about **60 % systems, 25 % applied LLM, 15 % semantic caching**. The platform is the thesis:
it stands even if the rule does not beat a well-chosen threshold.

## 6. The capacity model: why safety and throughput are one problem

**The model** (`Final_Proposal.md` §3). If a share `h` of requests are cache hits served at rate `μ_hit`, and the
rest are generated at rate `μ_gen`, the highest rate the system can sustain is

```
λ_max = min( μ_gen / (1 − h) ,  μ_hit / h )
```

- The first term: the misses must fit through the one generation slot.
- The second term: the hits must fit through the hit path.

**The numbers** (planning figures, `citable: no`): `μ_gen` ≈ 0.19 req/s (one slot, ADR-003); Tier-2 `μ_hit` ≈ 61
req/s, measured co-hosted; Tier-1 `μ_hit` ≈ 8000 req/s (a ceiling taken in urgent pressure, so not usable).

| Hit rate `h` | `μ_gen / (1 − h)` | `μ_hit / h` (Tier 2) | λ_max | Bound by |
| ---: | ---: | ---: | ---: | :--- |
| 0 | 0.19 | — | 0.19 | generation |
| 0.50 | 0.38 | 122 | 0.38 | generation |
| 0.90 | 1.9 | 68 | 1.9 | generation |
| 0.988 | 15.8 | 61.7 | 15.8 | generation |

**Three facts follow.**

1. **`h` is the only free variable.** `μ_gen` is fixed by the envelope and the frozen model. The first term is
   the smaller one at every reachable `h`, so raising `h` is the only way to raise capacity.
2. **`h ≤ ρ` for a cache that serves no false hit.** `ρ` is how much the workload truly repeats itself. A hit
   rate above `ρ` is reachable only by being wrong. So "serve more" and "serve no false hit" meet on one
   **frontier**: a rule that can stay safe at a lower τ raises `h` and so raises λ_max. The safety work *is* the
   throughput work. (`ρ` grows with run length, so it is always quoted with its request count.)
3. **The crossover `h* = μ_hit / (μ_gen + μ_hit)`** is the hit rate where the two terms are equal. At 61 and
   0.19, `h*` ≈ 0.9969. The workload reaches at most about 0.988, so the system is **generation-bound
   everywhere it operates**. A faster hit path would not raise capacity; only more safe hits do.

**Why measuring on one machine does not break this** (ADR-001). The load generator runs on the same machine as
the system. That slows the hit path, so a co-hosted `μ_hit` is a **lower bound**, and `h*` grows with `μ_hit`, so
the co-hosted `h*` is a lower bound too. The finding "`h*` > 0.988" can only get stronger with a separate load
machine. What co-hosting does **not** rescue: any number shown as a ceiling, p95 at high load, and `μ_gen`
(co-hosting lowers it, which would flatter `h*`), so `μ_gen` is measured with no load generator running (item 7.5).

**Admission control does not raise capacity; it protects it.** It sizes the generation pool to the one slot the
model server really serves (ADR-003), lets a small queue wait, and refuses the rest with `503 busy, retry`. It
bounds queueing delay and keeps goodput up past saturation. It does **not** bound memory: memory is fixed when
Ollama loads the model. Details: [`Admission Control.md`](Admission%20Control/Admission%20Control.md).

## 7. The configurations and arms

A run is identified by `(config_id, mutation)` and its arms, never by `config_id` alone.

| Config | What it serves | Role |
| :---: | :--- | :--- |
| 1 | No cache: every request generates | the floor for RQ1; the cleanest miss-path error (M20) |
| 2 | Tier 1 only (exact match on normalised question + `product_id`) | what exact matching alone gives |
| 3 | Similarity alone: the nearest Tier-2 entry overall and τ (ADR-019) | **the baseline**: the fixed-threshold practice of current semantic caches |
| 4 | The served rule: similarity, namespace, support gate | **the rule under test**, in three arms (ADR-016): (gate off, MIXED off), (gate on, MIXED off), (gate on, MIXED on) |
| 5 | The full system: configuration 4 plus invalidation | RQ1's full system; RQ3's `(5, on)` |

- **`mutation: off | on`.** Off: the corpus does not change. On: the 20 edits of the update set are applied
  during the run (RQ3). See [`Update set.md`](Cache_Invalidation/Update%20set.md).
- **The ladder 3 → 4 (gate off) → 4 (gate on)** reads the namespace's share and the gate's share apart. The
  namespace should matter most on B-cross (another product); the gate on B-within (same product).
- **The static-cache arm** (items 6.0, 6.3): the cache is filled once, then writes are turned off, so every
  configuration answers against the same state. Only then can configuration 3 and configuration 4 be joined
  request by request.
- **M15, decisions changed by provenance:** that join counts how often the rule changes the similarity-only
  decision. If it rarely does, a null frontier means "the signal is thin here", not "the rule is broken".
- **Not built yet:** item 6.0 gives each `CONFIG_ID` its own served path. Today `CONFIG_ID` only labels the
  record, and every run so far is configuration 4.
- **Proposed in item 6.1, not decided:** the support gate becomes an arm that validation chooses (H1); a
  baseline 3′ (similarity within the same `product_id`) beside configuration 3; configuration 5 takes the arm
  chosen for configuration 4. See [`Tier 2 history.md`](Tier%202%20history.md) §4.

## 8. How a claim becomes a number

The full path is in [`Pipelines/Evaluation.md`](Pipelines/Evaluation.md),
[`Pipelines/Judge and noise floor.md`](Pipelines/Judge%20and%20noise%20floor.md) and
[`Pipelines/Metrics explained.md`](Pipelines/Metrics%20explained.md). The rules that make it honest:

- **Choose on validation, report on test.** The workload is split by **seed-question cluster**, not by pair, so a
  paraphrase never sits on both sides (ADR-013). τ and the arm are chosen on validation; the chosen point runs
  once on test, and no test number informs a choice.
- **Pre-register before running.** Every choice that could bend a result (the τ grid, the objective, the metric,
  the reading of each result) is written, dated and hashed in `docs/preregistration.md` before the run.
- **A false hit is judged by a model, and the judge's own error is measured.** `judge-v1` (`gemma3:4b`) compares
  each served answer with a reference written from the question's gold documents. Against the author's labels it
  wrongly calls a right hit wrong 7 times in 52 and misses 7 wrong hits in 27. A corrected rate removes that error
  (Rogan–Gladen, ADR-026).
- **δ = 5 % is final**, read through the correction. A point **holds δ** when its corrected rate is ≤ 5 %. It is
  **certified** only when the whole interval is ≤ 5 %, which this judge cannot reach, so the thesis says "holds".
- **Every rate has an interval** (Wilson for a judged rate; a wider box interval for the corrected one).
- **Two nulls are registered in advance, in opposite directions:** the rule changes too few decisions to move the
  frontier; or the gate refuses so much that the hit rate at δ falls to the no-cache level. Either is a result.

## 9. Where things stand (14 Nov 2026)

| Phase | What it gives the thesis | State |
| :--- | :--- | :--- |
| 1–4 | The system: Tier 1, Tier 2 and the gate, admission and coalescing, invalidation (C2), the frozen `v1` corpus and workload | **closed** |
| 5 | The measuring tools: judge, labelling ablation, δ and the noise floor, the figure pipeline, the raw archive | **closed** 2026-11-12 |
| 6 | Headline B (RQ2, RQ2a) and RQ3 | **open.** 6.0a done (the scope arm stays off, ADR-031). 6.0 (configuration paths) not built; 6.1 (pre-registration) in design; 6.2–6.5 not run |
| 7 | Headline A (RQ1): capacity and stability | not started |
| 8 | Writing and the defence | chapter 1 at draft 1; chapters 2–4 still hold the Pre-Thesis text |

**What the numbers say so far** (validation, configuration 4, τ 0.85, MIXED off, all `citable: no`):

- Cost run `2026-11-01T21-17-56_cfg4_judgecost` (gate on): 94 Tier-2 hits of 622 requests; 31 of the 94 judged
  wrong; 132 of 528 misses judged wrong (M20 ≈ 25 %). The miss path is wrong about as often as the cache, so
  much of the absolute false-hit rate is the generator's error, not the rule's.
- 6.0a trial (gate off, new prompt): 180 hits of 606 requests with the scope arm off. The scope arm added too few
  correct POLICY hits to be adopted.
- 12 Nov finding (cost run): under product-scoped retrieval, the new question almost always retrieves the same
  evidence as the stored entry (103 of 105 same-product refusals), so the support gate mostly grades how the
  stored answer is worded, not whether the reuse is safe. It passed 45 % of candidates on the same question,
  35 % on a wrong entry and 52 % on another question. This is why item 6.1 proposes to run the gate as an arm
  and let validation choose (H1).

## 10. Related work, in short

- **Semantic caches (GPTCache and others):** serve the nearest stored answer above a similarity threshold. This is
  configuration 3. Their known failure is the lookalike question that needs a different answer.
- **GroundedCache (2026):** gates reuse on the overlap of retrieved context and on answer–evidence support. This
  thesis borrows its support gate and threshold, measures its overlap gate and shows it collapses to product
  identity under product-scoped retrieval (ADR-019), and adds the namespace.
- **FinCacheServe (2026):** binds each answer to fingerprints of its source chunks and purges dependents when a
  document version changes. It reports completeness, not precision, and its guarantee rests on a lock. This
  thesis measures both completeness and precision (M14), and reads the dependency map without a lock on the
  hit path (C2).
- **Overload control (SEDA, DAGOR and others):** shed load explicitly instead of queueing it. Admission control
  here follows that line, sized to one slot.

The review itself is chapter 2 of the report.

## 11. Threats and limitations

| Threat | How it is handled | Where |
| :--- | :--- | :--- |
| The load generator shares the machine | Capacity figures are lower bounds; `μ_gen` is measured with no load generator; p95 at high load is indicative only | ADR-001 |
| One generation stream | Stated: the gains are against a server that generates one answer at a time, not a batching server | ADR-003 |
| The judge makes mistakes | Its error is measured against the author's labels and removed by a correction; the thesis says "holds δ", never "certified" | ADR-026, Entry 7 |
| The judge's error was measured at one point (configuration 4, τ 0.85) and by one labeller | Stated as an assumption: the correction assumes the same error at every point | ADR-026, Entries 5–7 |
| The generator's own errors inflate the false-hit rate | M20 (the miss-path error) is printed beside every false-hit rate; a cache-added metric (a′) is proposed in item 6.1 | `metrics.md` M08, M20 |
| Tuning on the numbers you report | Validation for choices, test once; pre-registration, dated and hashed | `preregistration.md` |
| A paraphrase leaking across the split | Split by seed-question cluster, never by pair | ADR-013 |
| Too few same-product traps | The corpus gate asked for about 50 and found 21 (re-measured 26 under today's retrieval); recorded as a finding that limits C1's power on those traps | ADR-014 |
| A workload written by a model | Written under fixed rules; mostly literal wording, so conditions said in other words are rare and such errors are likely understated | ADR-013 |
| B-cross is small (22 records) | Its intervals will be wide; the namespace's effect there rests mostly on `product_id`, not on provenance | ADR-024, `data-card.md` |
| Memory pressure | A citable run needs green pressure; a yellow or red run is discarded and repeated | CLAUDE.md, ADR-017 |
| One run per arm | No repetitions; intervals cover sampling of questions, not run-to-run noise | item 6.1 (proposed) |
| Frozen models | Swapping the generator or the embedder would void every comparison, so both are pinned and checked | ADR-003, `make env-check` |

Out of scope by design: scale-out, a learned reuse predictor, any model on the hit path, dynamic content (price,
stock), authentication and per-client rate limits.

## 12. Reading map

**The order.** Read this page first. Then the cache, because it is the contribution. Then the request that joins
the parts, then the data and the Python side. Read the measurement last, because it uses everything before it.
Each file links back to files earlier in the list, so this order means few jumps forward.

**How to read one file.** Read the idea part first, then the diagrams, then the worked examples. Keep the code
open beside the mechanism parts. Look up a term in `Redis-Data Structure.md` §10.

**A short path for the defence:** this page → rows 3, 4, 6, 8, 14, 15, 16 → the private defence Q&A.

| # | File | What you learn | Checked against |
| :---: | :--- | :--- | :--- |
| 1 | [`Redis-Data Structure.md`](Redis-Data%20Structure.md) | Every key and field; the words the other files use (§2, §10) | `4c1affe` |
| 2 | [`Tier 1.md`](Tier%201.md) | The exact-match cache: the key, how a record is written and how it leaves | `4c1affe` |
| 3 | [`Tier 2.md`](Tier%202.md) | The semantic cache, the reuse rule, the support gate, the scope arm, every known trap | `4c1affe` |
| 4 | [`Tier 2 history.md`](Tier%202%20history.md) | How the rule got its form: each change, the measured failure behind it, and what is still open (H1) | `4c1affe` |
| 5 | [`Admission Control.md`](Admission%20Control/Admission%20Control.md) | One permit, the queue budget, `503 busy, retry`, coalescing | `4c1affe` |
| 6 | [`Pipelines/whole Request.md`](Pipelines/whole%20Request.md) | Rows 1–5 joined into one request, step by step; the 400 and 413 refusals | `4c1affe` |
| 7 | [`Pipelines/write-back.md`](Pipelines/write-back.md) | What a miss leaves behind; the epoch guard; the never-cached fallback | `4c1affe` |
| 8 | [`Cache_Invalidation/Invalidation.md`](Cache_Invalidation/Invalidation.md) | The dependency map, blind purge, the three invariants | `4c1affe` |
| 9 | [`Cache_Invalidation/Update set.md`](Cache_Invalidation/Update%20set.md) | The 20 edits that measure invalidation (RQ3) | `4c1affe` |
| 10 | [`Pipelines/Corpus.md`](Pipelines/Corpus.md) | Where the corpus comes from; the gate G1–G5 | `4c1affe` |
| 11 | [`Pipelines/RAG.md`](Pipelines/RAG.md) | Chunking, the index, retrieval and its product scoping | `4c1affe` |
| 12 | [`Pipelines/LLM.md`](Pipelines/LLM.md) | The model, its prompt, one slot, the memory envelope | `4c1affe` |
| 13 | [`Pipelines/Workload.md`](Pipelines/Workload.md) | The questions, the strata, the split by cluster | `4c1affe` |
| 14 | [`Pipelines/Evaluation.md`](Pipelines/Evaluation.md) | How a run becomes a number and a figure | `4c1affe` |
| 15 | [`Pipelines/Judge and noise floor.md`](Pipelines/Judge%20and%20noise%20floor.md) | The judge, its references, its measured error, the correction and δ | `4c1affe` |
| 16 | [`Pipelines/Metrics explained.md`](Pipelines/Metrics%20explained.md) | The 21 metrics in plain words, and how capacity is measured in Phase 7 | `4c1affe` |
| 17 | [`Codebase/`](Codebase/README.md) | One doc per package, to read beside the code | `4c1affe` |
| — | `docs/learning/defence-qa.md` | Likely examiner questions with short answers. **Private:** gitignored, so it is not linked here | written 14 Nov; update as results arrive |

## 13. Rules for writing these files

- **Plain English**, short sentences, one idea per paragraph (`CLAUDE.md`, "How to write"). A new file starts with
  a short Vietnamese summary.
- **Link, do not copy.** If one file already explains something, point to its section. Two copies of one fact
  drift apart.
- **Check against the code before writing**, and name the commit in the file's header.
- **Every number names its corpus, and whether it is citable.** `dev-v0` is never citable. Numbers from the
  `v1` validation split, functional runs and probes are not citable either. Only Phase 6 and Phase 7 runs
  on the test split are.
- **Never name the machine or its memory size.** Say "the fixed hardware envelope" and describe it by its
  measured limits (one generation slot, the model's footprint, green memory pressure). Model sizes are fine.
- **Never quote Amazon-PQA text**: questions or product descriptions. Its redistribution is not granted.
  Write examples of your own and say so.
- **Diagrams in mermaid**, so they render in the editor and on GitHub.
- **Terms** are defined once, in `Redis-Data Structure.md` §10.
- **Codebase docs** follow the template in [`Codebase/README.md`](Codebase/README.md) §5.
