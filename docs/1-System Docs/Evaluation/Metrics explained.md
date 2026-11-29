# Metrics explained — what each number measures, why it exists, and how capacity is measured

> **Tóm tắt (VN).** `docs/contracts/metrics.md` định nghĩa 22 metric (M01–M22) như một hợp đồng: công thức, bộ
> lọc, mẫu số. File này giải thích chúng bằng lời thường: **mỗi metric đo gì, vì sao cần, đọc nó thế nào, và bẫy
> nào cần tránh**. Nhóm theo câu hỏi nghiên cứu: Headline A (capacity, RQ1), Headline B (an toàn khi tái sử dụng,
> RQ2/RQ2a), RQ3 (invalidation), và các metric đo chính công cụ đo (judge). Phần cuối (§5) gom lại **cách đo
> capacity ở Phase 7**: μ_gen, μ_hit, 3 mức Zipf, governed với ungoverned, queue budget q, và vì sao chạy chung một
> máy vẫn cho cận dưới hợp lệ. Định nghĩa chính xác luôn là `metrics.md`; file này không thay thế nó.

**For:** anyone who must explain what a number in Chapter 6 means. **Describes:** `docs/contracts/metrics.md`
(`counting-v3`; a′ since `counting-v2`) and `docs/super-plan.md` Phases 6–7, checked at `be8efbe` (26 Nov 2026). **The contract
wins:** if this file and `metrics.md` disagree, `metrics.md` is right and this file is out of date. **About the
numbers:** the few numbers here are from the validation split and are `citable: no`.

---

## 0. How to read any metric

Every metric in `metrics.md` has the same six parts. Read them in this order:

| Part | The question it answers |
| :--- | :--- |
| **Claim** | Which part of the thesis does this number support or disprove? |
| **Formula** | What is counted, exactly? |
| **Filter** | Which records, which configuration, which split? |
| **Denominator** | Out of what? (A rate without its denominator means nothing.) |
| **Interval** | How uncertain is it? |
| **Cells** | Which runs produce it, and which item builds the data? |

**Eight shared rules** (`metrics.md` R1–R8), in plain words:

1. **One run is one cell, never pooled.** A run is one configuration with its arms. Only an admissible run counts
   ([`Run pipeline.md`](Run%20pipeline.md) ⑥).
2. **Choose on validation, report on test.** A rate whose threshold was chosen on the split it reports is not a result.
3. **The served decision is what counts.** Containment (θ) is a logged counterfactual; no metric explains a served
   outcome by it.
4. **Served, hit, miss.** *Served* means an answer was given. A shed, an abandoned request or a failed generation is
   counted beside, never inside a hit-rate denominator. A *hit* is Tier 1 or Tier 2.
5. **`UNPARSED` is a broken instrument, not a label.** It leaves both sides of a rate. Above 2 % of a run's verdicts,
   that run's verdict-based rates are not reported.
6. **Questions the record cannot answer count like any other**, and always get their own row: a "don't know" is
   right for them.
7. **Every wrong answer gets one error layer** (retrieval, generation, inherited, reuse), and the layers are never
   added into one number ([`Judge and noise floor.md`](Judge%20and%20noise%20floor.md) §4).
8. **Intervals.** A rate gets a Wilson interval. A non-rate (goodput, a latency, a service rate) gets none: every
   repetition is shown, with its minimum and maximum. Percentiles are nearest-rank.

## 1. The map: 22 metrics on one page

| # | Metric | In one line | Serves | Data from |
| :---: | :--- | :--- | :--- | :--- |
| M01 | Goodput and latency | answered requests per second, and p50/p95/p99, as offered load rises | RQ1, S1 | Phase 7 (7.1) |
| M02 | Saturation point, load-conversion ratio | where generation becomes the bottleneck; the share of requests that never reached the model | RQ1, S1 | 7.1, 7.5 |
| M03 | Memory-pressure stability | the share of time in green pressure; a validity gate | RQ1, S2, every run | every run |
| M04 | CPU and RAM flatlining | whether resource use stays flat under overload | RQ1, S2 | 7.5 |
| M05 | Admission-control behaviour | shed rate and queue depth at saturation | RQ1, S2 | 7.5 |
| M06 | Invalidation under load | hit-path p99 while purges run | RQ3, S4 | 7.4 |
| M07 | Cache hit ratio | how much was reused | RQ2 | 6.2 |
| M08 | False-hit rate (headline) | how much of the reuse was wrong | RQ2, S3 | 6.2 (configuration 4 now) |
| M09 | Hit-path p95 | what the rule's checks cost in latency | RQ2, C1 | 6.2 |
| M10 | % reaching the provenance check | an invariant: every Tier-2 decision used the rule | C1 | now |
| M11 | Support-gate refusal rate | what the gate refuses, by arm | RQ2, C1 | now |
| M12 | Residual false-hit rate | false hits with the same evidence and an opposite condition | RQ2a | 6.4 |
| M13 | Staleness rate | answers served after their source changed and now wrong | RQ3, S3 | 6.5 |
| M14 | Invalidation completeness, precision | every affected entry purged; how many unaffected ones went too | RQ3, C2 | 4.4 (functional), 6.5 |
| M15 | Decisions changed by provenance | how often the rule decides differently from similarity alone | RQ2, C1 | 6.0, 6.3 |
| M16 | False hits by cause | stale, retrieval, inherited, reuse | RQ2, RQ3 | 6.5 |
| M17 | Generations and embeddings saved | load conversion, by tier | RQ1 | 6.2 |
| M18 | μ_gen | the miss path's service rate | RQ1, S1 | 7.5 |
| M19 | μ_hit | the hit path's service rate, Tier 1 and Tier 2 apart | RQ1, S1 | 7.2 |
| M20 | Miss-path error rate | how often the system is wrong when it generates | RQ2 (baseline) | now |
| M21 | Judge agreement | how far the judge can be trusted | method | 5.2, done |
| M22 | Reuse against the label oracle | each hit checked against the workload's labels (same product, same cluster), with no judge | RQ2 | 6.1; 6.2 |

## 2. Headline A — capacity and stability (RQ1)

**M01, goodput and latency.** Goodput is the number of **served** requests per second inside the load window. A shed
(`503`) is never goodput: counting it would reward refusing work. Latency p50, p95 and p99 are the gateway's own
`t_total_ms`; the client's time (from k6) is reported beside it and named. *Read it as:* a curve against offered load,
one curve per configuration. *The claim it tests:* with the cache, goodput is higher at bounded latency; if not, S1
fails.

**M02, saturation and load conversion.**
- The **load-conversion ratio** is `1 − G/S`: of the served requests, the share that did not generate (hits, and
  coalesced followers of a generation). It is the thesis's "turn compute into memory" in one number.
- The **saturation point** is the lowest offered rate where goodput falls below 95 % of what was offered (the 0.95 was
  fixed on 1 Nov, before any Phase 7 run).
- **`h*`** is **computed** from M18 and M19, never searched for in the data: the hit rate at which the two terms of
  `λ_max` are equal. If it lies above every hit rate the workload reaches, the system is generation-bound everywhere:
  that is the finding ([`README.md`](../README.md) §6).

**M03, memory-pressure stability.** The share of 1-second samples in green, and the swap growth over the run. It is a
**gate**, not a result: a citable run has green share 1.0 and swap growth 0, or it is discarded and repeated. Swapping
would make every latency meaningless.

**M04, CPU and RAM flatlining.** Per process, CPU and memory at 1 Hz; the saturated window is cut in three and each
third's median is shown. *Read it as:* governed degradation looks flat; collapse climbs. It is the picture beside M05.

**M05, admission-control behaviour.** The shed rate (with a Wilson interval), the permit-queue depth (maximum and p95)
and the permit wait, for the governed arm (one permit, queue budget `q`) against the ungoverned arm (more permits than
the one slot Ollama serves). *Read it as:* governed should shed openly and keep p99 bounded; ungoverned should queue
inside Ollama, where waiting grows without limit. If goodput falls or p99 explodes in the governed arm, the pool is
mis-sized. Yellow pressure voids the run (M03); it does not indict the pool.

**M17, generations and embeddings saved.** Generations avoided by hits; embedding calls saved by Tier 1 (a Tier-1 hit
needs no embedding). Coalesced followers also avoid a generation, but that is counted as coalescing's saving, never the
cache's. It is the only number that justifies Tier 1 as its own tier.

**M18, μ_gen.** The miss path's rate: `1 / mean(generation time)` over the MISS records that generated, from a run with
**no load generator** and one stream, so nothing queues. Also tokens per second from Ollama's own counters. The planning
figure (28.2 tok/s, about 0.19 req/s) has no surviving log, so M18 is its first written definition. It is measured
without co-hosting because a co-hosted μ_gen would be too low and would flatter `h*` (ADR-001).

**M19, μ_hit.** The hit path's rate: pre-warm the cache, replay only cached questions, push to saturation, take the
highest goodput. **Tier 1 and Tier 2 separately**: they are different ceilings (about 8,000 against 61 req/s in early
probes, neither citable). The hit time is split into Tier-1 lookup, embedding, search and the rule, reported apart. A
co-hosted μ_hit is a **lower bound**, never a ceiling.

## 3. Headline B — reuse safety (RQ2, RQ2a)

**M07, hit ratio.** Hits over served requests, per stratum and over all, with Wilson. Also the Tier-1 and Tier-2
shares. *It means nothing alone:* a cache that serves everything has a hit ratio of 1. Always read it with M08.

**M08, false-hit rate — the headline.** Of the judged hits, the share judged wrong. Two numbers, always together:
- the **judged** rate `k/n`, with Wilson;
- the **corrected** rate, which removes the judge's measured error (Rogan–Gladen), with a wider box interval.

A point **holds δ** when the corrected rate is ≤ 5 %; it is never "certified" with this judge. Printed beside it,
always: the count in each error layer, the `UNPARSED` count, and M20. *Why the layers matter:* absolute M08 counts the
generator's own errors that the cache only repeats. So since 15 Nov 2026 (ADR-032, `counting-v2`) the headline counts
only the error the cache adds (a′: a hit judged wrong whose entry was judged right), with absolute M08 kept beside it.
→ [Judge and noise floor.md](Judge%20and%20noise%20floor.md) §6

**M09, hit-path p95.** The cost side of the rule: configuration 4 retrieves and checks before it serves, so its hits are
slower than configuration 3's. Reported **at every frontier point**, and for Tier-2 hits alone (Tier 1 would hide it).
*The claim it can disprove:* if the rule buys reuse with latency the budget cannot afford, it loses. Co-hosted, a p95
is indicative only.

**M10, % reaching the provenance check.** Among requests with a Tier-2 candidate, the share decided by the namespace
rule. It is **1.0 by construction**; it exists as an alarm: a short-cut added before the rule would drop it below 1.

**M11, support-gate refusal rate.** Of the candidates that reached the gate, the share refused by the word arm and by
the number arm, apart. *Read it as:* near zero on both arms means the gate is inert on this corpus and its two arms
coincide, which is itself a finding. A gate refusal is never confused with a namespace refusal (one cause per
candidate).

**M12, residual false-hit rate (RQ2a).** Of the judged Tier-2 hits on the B-within stratum, the share that is wrong
**and** retrieved exactly the entry's evidence. These are the cases no check can see (same evidence, opposite
condition). It is expected to be above zero; zero would mean the corpus lacks the case, not that the rule closed it.
Reported **beside** the headline, with its own interval, never inside it.

**M15, decisions changed by provenance.** Join configuration 3's and configuration 4's records on the same question
(on the static-cache arm, so both saw the same cache) and count the questions where the decision differs. *Why it
exists:* if the rule rarely changes a decision, a null frontier means "the signal is thin here", not "the rule is
broken". It does not say which decision was right: M08 does that for each side.

**M20, miss-path error rate.** Of the judged MISS records, the share judged wrong, with Wilson and its two layers
(retrieval, generation). *The baseline for M08:* the cache is charged only for what it adds to this. Configuration 1
(no cache) gives the cleanest value. On the cost run it was 132 of 528, about 25 % (`citable: no`).

## 4. RQ3 — invalidation

**M13, staleness rate.** A hit is **exposed** when its entry was written before an edit to one of its source chunks and
served after it; it is **stale** when exposed and judged wrong against a reference built from the **edited** text.
Staleness = stale ÷ exposed. *The comparison:* `(3, on)`, a conventional cache with no invalidation, against `(5, on)`,
the full system, plus a swept TTL baseline: the curve of staleness against hit rate that any time limit can reach, with
blind purge as one point on it. *Not built yet:* references for the edited corpus (item 6.5).

**M14, completeness and precision.** Over the entries present before the edits: **completeness** = the affected entries
that are gone ÷ all affected entries; **precision** = how many of the removed entries a substantive edit really
changed. *Read it as:* completeness below 1 is a **defect** that stops the item, never a number to report. Precision
measures the price of blind purge: about 0.7 in the functional runs of 29 Oct (`citable: no`).

**M16, false hits by cause.** Every wrong hit gets one cause: `stale` first, then the error layers. So a stale answer
is never blamed on the reuse rule, and the reuse rule is never blamed for a retrieval error.

**M06, invalidation under load** (also S4). The hit path's p99 inside edit windows against equal windows with no edit.
*The claim:* a purge does not stall readers, because they read a copy-on-write set without a lock.

## 5. How capacity is measured in Phase 7 (the method, in one place)

```mermaid
flowchart TD
    P0["7.0: embed once per Tier-1 miss<br/>(build item, before any measurement)"] --> A
    A["M18 μ_gen: one stream, no load generator"] --> H
    B["7.2 · M19 μ_hit: Tier 1 and Tier 2 apart<br/>pre-warmed, 100 % hits, to saturation"] --> H
    H["h* = μ_hit / (μ_gen + μ_hit)<br/>computed, per sweep point"]
    S["7.1: the ladder 1 → 2 → 5<br/>× 3 Zipf skews × offered-rate sweep<br/>≥ 3 repetitions, pressure at ≥ 1 Hz"] --> G["M01 goodput, p99 · M02 saturation, conversion · M17"]
    G --> CMP{"measured λ_max<br/>against the model"}
    H --> CMP
    T["7.5: governed (1 permit, q) against ungoverned<br/>past saturation"] --> M5["M05 sheds, queue · M04 flatlining"]
    PR["7.3: Tier-1 promotion on / off"] --> MIX["tier mix"]
    E["7.4: edits under load"] --> M6["M06 hit-path p99"]
```

**Before measuring: item 7.0.** Today a Tier-1 miss embeds the question twice (the gateway, then the RAG service), and
the embedding runner also serves one request at a time, so the second waits behind the first. Item 7.0 embeds once and
passes the vector on. It changes the hit path's speed, so it comes before μ_hit is measured.

**The redundancy sweep (7.1).** Requests are drawn by a **Zipf** law over each question's popularity rank, at three skews
(0.8, 1.1, 1.4): redundancy is the independent variable. Uniform traffic would make any cache look useless; a fixed
cycle would make it look perfect. The cache holds `0.25 × K` entries, so eviction is real and the three skews give
different hit rates. *The check:* the hit-rate spread across the skews must not be flat; a flat spread means the capacity
was set wrong, not that the cache does not work. Configurations 1, 2 and 5 run at every point (the ladder), so each
tier's share of the gain is read directly.

**The two service rates.** μ_gen (M18) with one stream and no load generator; μ_hit (M19) for Tier 1 and Tier 2 apart,
**per sweep point**, because the tier mix changes with redundancy. Then `h*` is computed, not searched for, and compared
with the reachable hit rates.

**Admission past saturation (7.5).** The governed arm has one permit and a queue budget `q` (default 2): an admitted
request waits at most about `(1 + q) · S`, where `S` is one generation's time, and anything beyond is refused with `503
busy, Retry-After: 2`. The ungoverned arm grants more permits than the one slot Ollama serves, so requests queue inside
Ollama, out of the gateway's sight. **`q` is pre-registered before the first saturation run.** *Expected:* admission does
not raise peak goodput; it keeps goodput and p99 bounded past saturation, where the ungoverned arm degrades.

**Promotion (7.3).** A Tier-2 hit copies the answer into Tier 1, so the next identical question costs a hash lookup.
Tier 1 is far faster than Tier 2, so the tier mix moves μ_hit more than any Tier-2 tuning could. 7.3 measures the mix
with promotion on and off at the same workload.

**On one machine: what each number can claim** (ADR-001). The load generator shares the machine, which slows the
system under test.

| Quantity | Effect of co-hosting | How it is reported |
| :--- | :--- | :--- |
| goodput | lowered | a lower bound, with k6's own CPU from the same run |
| shed rate | raised | an upper bound |
| μ_hit | lowered | a lower bound, never a ceiling |
| `h*` | lowered with μ_hit | a lower bound; "above the reachable range" only gets stronger off-box |
| μ_gen | lowered, which would **raise** `h*` (anti-conservative) | not measured co-hosted: one stream, no load generator |
| p95 at high load | either way | indicative only, never a bound |

**The validity gate over all of it:** M03. A run that leaves green pressure is discarded and repeated.

## 6. Decided before the sweep (item 6.1, 15 Nov 2026)

Three things that shape how Headline B is read were fixed in writing before any sweep run:
- **The headline metric** is a′, the error the cache adds, with absolute M08 printed beside it (ADR-032).
- **The selection objective:** on validation, for each configuration and arm, the τ with the most hits that still holds
  δ, over the grid 0.80 to 0.98 in steps of 0.02. The chosen point then runs once on test (Entries 10 and 11).
- **The gate is an arm** that validation keeps or drops by the H1 rule (ADR-033), and **3′** (similarity within the
  product) is a second baseline beside configuration 3 (ADR-034).

The exact rules are in `docs/preregistration.md` Entries 9–14 and 18; the story is in
[`Tier 2 history.md`](../Tier%202%20history.md) §4.

## 7. Sources

`docs/contracts/metrics.md` (M01–M22, R1–R8); `docs/super-plan.md` Phases 6–7 (items 6.0–6.5, 7.0–7.5) and "Measuring
without a second machine"; ADR-001, ADR-003, ADR-026; [`Run pipeline.md`](Run%20pipeline.md),
[`Judge and noise floor.md`](Judge%20and%20noise%20floor.md),
[`Admission Control.md`](../Admission%20Control/Admission%20Control.md),
[`Codebase/experiments/envelope-and-load.md`](../Codebase/experiments/envelope-and-load.md).
