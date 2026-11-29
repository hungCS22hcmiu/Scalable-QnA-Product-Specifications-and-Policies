# Evaluation — start here: how each claim of the thesis becomes a number

> **Tóm tắt (VN).** Thư mục này giải thích **phần đo đạc**: một câu claim của luận văn đi qua những bước nào để
> thành một con số trong Chương 6.
> - **Bốn câu hỏi, bốn loại bằng chứng.** RQ1 (capacity) đo bằng tải k6 ở Phase 7. RQ2 (rule có tốt hơn ngưỡng
>   similarity cố định không) đo bằng sweep 52 run trên validation, rồi chạy lại điểm đã chọn trên test. RQ2a
>   (phần sai rule không chặn được) đọc từ cùng các run đó, trên stratum B-within. RQ3 (invalidation) chạy với
>   `mutation: on`.
> - **Ba công cụ đo.** Replay đếm hit và miss. Judge (`gemma3:4b`) chấm đúng hay sai. Nhãn của tác giả đo lỗi
>   của judge (floor) và kiểm tra trực tiếp hai điểm headline (hand audit, ADR-039).
> - **Một quy tắc xuyên suốt:** mọi lựa chọn được viết ra và khoá lại **trước** khi có dữ liệu mà nó ảnh hưởng.
> - **Đọc theo thứ tự:** trang này → `Protocol timeline.md` → ba file còn lại khi cần chi tiết.

**For:** the author first, then the supervisor and an examiner: anyone who knows how the system works and now needs
to know how it is **measured**. **Describes:** the protocol as decided on 30 Nov 2026: `decisions.md` up to ADR-039,
`metrics.md` `counting-v3`, `preregistration.md` Entries 1–20. **The contracts win:** if this folder and
`metrics.md` or `preregistration.md` disagree, those files are right and this one is out of date.

---

## 1. From a research question to a number

Each row is one claim. Read it left to right: what is claimed, which number tests it, where that number comes from,
and which rule, written in advance, turns the number into a verdict.

| Question | The claim | The number | The runs | The rule that decides |
| :--- | :--- | :--- | :--- | :--- |
| **RQ1** capacity (Headline A) | The cache converts generation load into lookups, and admission keeps the system stable past saturation | goodput and p99 against offered load (M01); `h*` from μ_gen and μ_hit (M18, M19); sheds (M05) | Phase 7: configurations 1, 2, 5 × three Zipf skews × a rate sweep; governed against ungoverned | goodput is a lower bound (co-hosted); `h*` is computed, never fitted |
| **RQ2** reuse safety (Headline B) | The rule keeps more reuse than the best fixed similarity threshold, at the same false-hit budget δ = 5 % | hit rate (M07) and a′, the false hits the cache adds (M08, ADR-032) | item 6.2: 52 cells on validation, the chosen points once on test | Entry 11: "4 beats 3", "coincident", "4 holds δ where 3 cannot", or a null |
| **RQ2a** the residual | Some false hits survive every evidence check: same evidence, opposite condition | the residual rate on B-within (M12) | the same runs as RQ2 | reported beside the headline with its own interval, never inside it |
| **RQ3** freshness | Blind purge serves no stale answer; a time limit cannot match it | staleness (M13), completeness and precision (M14), the TTL curve | item 6.5: `(3, on)` against `(5, on)`, plus a swept TTL | completeness below 1 is a defect, not a result |

Two further numbers support RQ2 without deciding it: **M15**, how often the rule decides differently from similarity
alone (item 6.3, the static-cache arm), and **M22**, every hit checked against the workload's own labels, with no
judge.

## 2. Five words to keep apart

Most confusion about the protocol comes from these five words.

| Word | Meaning | Example |
| :--- | :--- | :--- |
| **configuration** | which serving path the gateway runs (1, 2, 3, 3′, 4, 5) | 4 = similarity ∧ namespace ∧ support |
| **arm** | an on/off switch inside a configuration | configuration 4 with the support gate off |
| **cell** | one configuration, with its arms and one τ, planned in advance | `4-on-off-0.88` |
| **run** | one execution of a cell: empty cache, replay every question of one split, judge every answer | `2026-11-16T20-16-46_cfg4_v2-smoke-explore` |
| **point** | the numbers one run gives: a hit rate and a false-hit rate, each with an interval | hits 37.9 %, corrected a′ 13.3 % |

And two **splits** of the workload, cut by seed-question cluster so no paraphrase sits on both sides:
- **validation** (1,385 questions): where every choice is made;
- **test** (1,374 questions): where each chosen point runs once, and nothing is chosen.

## 3. Three instruments, and what each can say

```mermaid
flowchart LR
    R["replay<br/>every question once"] --> HM["hit or miss<br/>(exact, from the log)"]
    J["judge, gemma3:4b<br/>answer vs reference"] --> V["right or wrong<br/>(about 1.4 s each)"]
    H["the author's labels"] --> F["the judge's own error<br/>(the floor)"]
    H --> A["direct check of the<br/>two headline points"]
    HM --> P["a point"]
    V --> P
    F -->|"corrects"| P
    A -->|"beside"| P
```

- **Replay** is exact: a hit is a hit. It needs no trust.
- **The judge** is cheap enough for about 100,000 answers, and it is wrong about 18 % of the time. It is good for
  **comparing** points, because every point is judged by the same instrument. Alone it cannot show a rate below 5 %:
  it wrongly flags 13.5 % of right answers.
- **Hand labels** are few and slow, so they go where they matter most: measuring the judge (the floor, 150 labels)
  and checking the two headline points directly (the hand audit, 600 labels).

How the judge works and how far to trust it: [`Judge and noise floor.md`](Judge%20and%20noise%20floor.md).

## 4. What one result will look like

For each configuration, Chapter 6 prints one row per point, with every number's interval:

| Configuration | τ | Hit rate | a′ judged | a′ corrected | a′ by hand | δ |
| :--- | :---: | :--- | :--- | :--- | :--- | :--- |
| 4 (chosen arm) | τ₄ | x % [lo, hi] | y % [lo, hi] | z % [lo, hi] | w % [lo, hi] | holds / certified / fails |
| 3 | τ₃ | … | … | … | … | … |

Beside the row, always: absolute M08, the miss path's own error (M20), the error layers, and M22. The headline
sentence is then read from the hit-rate intervals by Entry 11's rule. **A null is a result:** if no point holds δ, or
the intervals overlap, the thesis says so, and both frontiers are shown.

## 5. The files in this folder

| Read | File | It answers |
| :---: | :--- | :--- |
| 1 | this page | Which number tests which claim? |
| 2 | [`Protocol timeline.md`](Protocol%20timeline.md) | In what order are things done, what is fixed when, and why? A worked example of one run |
| 3 | [`Run pipeline.md`](Run%20pipeline.md) | How one run becomes a number: preflight, replay, manifest, admissible, judge, archive, figure |
| 4 | [`Judge and noise floor.md`](Judge%20and%20noise%20floor.md) | References, the judge, error layers, the floor, the correction, the `v2` floor and the hand audit |
| 5 | [`Metrics explained.md`](Metrics%20explained.md) | Each of M01–M22 in plain words, and how capacity is measured in Phase 7 |

## 6. Glossary

| Term | Meaning |
| :--- | :--- |
| **false hit** | a hit whose answer is wrong for the question asked |
| **a′** | the false hits the cache **adds**: a hit judged wrong whose entry's own MISS was judged right. The headline metric (ADR-032) |
| **absolute M08** | every hit judged wrong, including the generator's errors that the cache only repeats |
| **M20** | the miss path's error rate: how often the generator itself is wrong. The baseline the cache is charged against |
| **δ** | the false-hit budget, 5 %, final (ADR-026) |
| **reference** | the right answer to a question, written once by `qwen3.5:4b` from the question's gold documents |
| **floor** | the judge's two error rates, measured against hand labels: false alarm (FA) and miss (MI) |
| **corrected rate** | the judged rate with the judge's error removed (Rogan–Gladen), with a wide interval |
| **holds δ** | the rate (corrected, or by hand) is ≤ 5 % |
| **certified at δ** | the upper end of the interval is ≤ 5 %. Only the hand audit can reach it |
| **Wilson interval** | the 95 % interval used for every rate; it stays inside [0, 1] at small counts |
| **H1** | the pre-registered rule that keeps or drops the support gate (ADR-033) |
| **objective** | per configuration, the τ with the most hits that still holds δ (Entry 11) |
| **slice** | a part of the workload by its gold documents (SPEC, POLICY, MIXED); how 3′ is compared with 4 |
| **B-within, B-cross** | trap pairs inside one product, and across products; RQ2a reads B-within |
| **admissible** | a run that passed every validity rule (clean end, no missing evidence, cold start, green pressure) |
| **pre-registered** | written, dated and hashed in `preregistration.md` before the data it affects exists |
| **`citable: no`** | a number from a functional or exploratory run; never in the thesis as a result |

## 7. Sources

`docs/contracts/metrics.md` (M01–M22, R1–R8); `docs/preregistration.md` (Entries 5, 9–14, 18–20); `docs/decisions.md`
(ADR-026, ADR-032 to ADR-034, ADR-039); `docs/super-plan.md` Phases 6 and 7; item 6.2's trail
`docs/work/2026-11-18-config-sweep/`.
