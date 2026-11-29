# The judge and its noise floor — how a false hit is counted, and how far the count can be trusted

> **Tóm tắt (VN).** Một "false hit" là câu trả lời sai lấy từ cache. Không có người nào chấm được hàng nghìn câu,
> nên một mô hình khác (**judge**, `gemma3:4b`) chấm từng câu, so với một **câu trả lời tham chiếu** viết từ đúng
> tài liệu gốc (gold). Nhưng judge cũng sai: so với nhãn của tác giả trên 79 hit, nó gọi nhầm câu đúng là sai 7/52
> lần (**false alarm**) và bỏ sót câu sai 7/27 lần (**miss**). Vì vậy tỷ lệ false hit đo được được **hiệu chỉnh**
> (Rogan–Gladen) để trừ lỗi của judge. Ngân sách δ = 5 % đã chốt; một điểm **"holds δ"** khi tỷ lệ đã hiệu chỉnh
> ≤ 5 %. Judge không bao giờ "certified" được, vì khoảng tin cậy quá rộng.
> **Từ 30/11 (ADR-039, §6b):** floor được đo lại trên `v2` (150 hit, 30 mỗi họ config) và thay floor `v1` cho mọi
> điểm `v2`; hai điểm headline trên test được tác giả **tự gán nhãn** 300 hit mỗi điểm, nên ở hai điểm đó luận văn
> có thể nói "certified by hand".

**For:** anyone who must explain how a false-hit rate is produced and why it can be believed. **Describes:** the
judge harness and the noise floor as built in Phase 5 (closed 2026-11-12), at commit `4c1affe`, `decisions.md` up to
ADR-031, `metrics.md` `counting-v1`; the headline-metric paragraph of §4 was brought up to ADR-032 on 26 Nov 2026, and
§2, §6b and §8 to ADR-038 and ADR-039 on 30 Nov 2026. **About the numbers:** every number here is from the validation
split and is `citable: no`.

**Read first:** [`README.md`](README.md) for the whole protocol, and [`Run pipeline.md`](Run%20pipeline.md) for where
the judge sits in a run's path. This file is the inside of that path's step ⑦.

---

## 1. Why a judge at all

The thesis claims a reuse rule is **safe** at a stated false-hit budget. To count false hits, every served answer
must be labelled right or wrong for its question. A Phase 6 sweep serves thousands of answers, so a human cannot label
them all. A model labels them, offline, and the model's own error is measured against human labels and removed by a
correction. That is the whole design of this file in three sentences.

```mermaid
flowchart LR
    GOLD["gold documents<br/>of the question"] --> RW["reference writer<br/>qwen3.5:4b, temperature 0"]
    RW --> REF[("one reference per<br/>(question, product)")]
    RAW[("raw/ answers<br/>of a finished run")] --> J["judge-v1<br/>gemma3:4b, temperature 0"]
    REF --> J
    J --> V["verdict per record:<br/>CORRECT · INCORRECT · UNPARSED<br/>+ error layer (R7)"]
    V --> RATE["judged false-hit rate<br/>k / n"]
    LAB["author's labels<br/>on 79 hits"] --> FLOOR["noise floor<br/>FA 7/52 · MI 7/27"]
    J --> FLOOR
    RATE --> COR["corrected rate<br/>(Rogan–Gladen) + box interval"]
    FLOOR --> COR
    COR --> D{"≤ δ = 5 %?<br/>holds δ"}
```

## 2. The reference: what "right" means for a question

- **A reference is written from the gold documents**, not from what the system retrieved (ADR-022). The gold documents
  are the ones the workload names for the question (`doc_ids`). Every chunk of them goes into the prompt, in order.
  So a retrieval error is **not** copied into the reference: an answer built on the wrong document is judged wrong.
- **The writer is a stronger, pinned model** (ADR-023): `qwen3.5:4b-q4_K_M` at temperature 0, with a fixed seed. The
  served generator (`qwen3.5:2b`) wrote 5 wrong references in 30 read by the author (17 %), which is above δ by itself,
  so false hits could not be told apart from reference errors. The 4B writer wrote 2 wrong of the same 30.
- **The writer keeps the old one-part prompt** (`experiments/judge/reference-prompt-v1.txt`). When the served prompt
  changed (ADR-029, 13 Nov; ADR-038, 29 Nov), the references did not, so the judge's yardstick stayed the same. Since
  ADR-038 a served answer often states two cases ("new 30 days; renewed 90 days") where the reference states one; the
  rubric counts "more details" as fine if nothing differs, and whether the judge applies that to two-case answers is
  what the `v2` floor (§6b) measures.
- **One reference per distinct `(question, product_id)`**, generated once and stored (`make judge-references
  SPLIT=validation`). Its set has a hash, recorded in `preregistration.md` (Entry 4) before the first verdict.
- **A gold audit runs first** (`make judge-gold-check`): every document exists, each stratum has the right kind of
  document, and no gold set is longer than the context window, because Ollama would cut the prompt with no error.

## 3. The judge

- **`judge-v1` is `gemma3:4b-it-q4_K_M`** with a fixed prompt (`experiments/judge/prompt-v1.txt`), temperature 0, a
  fixed seed, `num_ctx` 4096, at most 8 output tokens (ADR-022). Its settings and hashes are in
  `experiments/judge/judge-v1.json`, whose sha256 is in `preregistration.md`.
- **It is not the generator's family and not Claude.** A judge from the generator's family would tend to agree with
  it, and Claude wrote the workload (ADR-013).
- **It reads the question, the reference and the served answer**, and must reply exactly `CORRECT` or `INCORRECT`.
  Anything else is `UNPARSED`, a broken instrument rather than a label: it leaves both the numerator and the
  denominator. If more than 2 % of a run's verdicts are `UNPARSED`, its rates are not reported (`rates_reportable`).
- **It runs offline, with the generator unloaded**, on a finished, admissible run (`make judge RUN_ID=…`). It refuses
  before the first call if anything it depends on differs from what was frozen: the run's manifest, the corpus, the
  retrieval version, the generator (model, digest and settings), the reference writer, the judge's digest or prompt,
  or the pre-registered hash. The served prompt's hash is recorded but not compared (ADR-029): the references are
  written with the writer's own pinned prompt, so a run may be served under a newer prompt. It refuses a `mutation: on` run too: its references describe the corpus before any edit.

**The verdict key.** A verdict is stored once per key `vk1`, built from the question text, the `product_id` and the
hash of the served answer. The answer hash alone would be wrong: a false hit serves an **old** answer to a **new**
question, so the same answer text can be right for one question and wrong for another. Keyed by the hash alone, the
false hit would inherit the right verdict of the original question.

**What it writes** (`judge/`, gitignored because it holds question text):
- `verdicts.jsonl`: one row per verdict key, with the raw reply;
- `records.jsonl`: one row per request, with its verdict, its error layer, and `entry_miss_request_id` (for a hit,
  the MISS that wrote its entry);
- `summary.json`: counts only, `unparsed_share`, `rates_reportable`, the layer counts, the time per verdict.

## 4. The error layers: whose error is a wrong answer?

A wrong answer can come from retrieval, from the model, or from the cache. `metrics.md` R7 gives every `INCORRECT`
record exactly one layer, first match wins:

| # | Layer | When | Whose error |
| :---: | :--- | :--- | :--- |
| 1 | `retrieval` | the request's retrieval missed a gold document | retrieval |
| 2 | `generation` | the record is a MISS | the model |
| 3 | `inherited` | a hit whose entry's own MISS was judged `INCORRECT` | the model, repeated by the cache |
| 4 | `reuse` | a hit whose entry's MISS was judged `CORRECT` | **the cache**: a right answer reused for the wrong question |
| — | `undecided` | a hit whose entry's MISS is `UNPARSED` or missing | counted beside, in no layer |

The layers are reported apart and never added into one number. A Tier-1 hit takes its layer from its entry's MISS,
like a Tier-2 hit. Layer 1 checks the gold document against the **first** policy chunk; the POLICY namespace has
used a vote since ADR-028, so the two can differ on a mixed retrieval. This is a known gap in `metrics.md`, not yet
decided.

**Why this matters for the claim.** In the cost run (`2026-11-01T21-17-56_cfg4_judgecost`, configuration 4, gate on,
τ 0.85), 31 of 94 hits were judged wrong, but 132 of 528 misses were wrong too (M20 ≈ 25 %). Much of the absolute
false-hit rate is the generator's error, which the cache only repeats. So the headline counts only the error the cache
adds (a′: a hit judged wrong whose entry was judged right; decided 15 Nov 2026, ADR-032, `metrics.md` `counting-v2`),
with absolute M08, M20 and the layers printed beside it ([`Tier 2 history.md`](../Tier%202%20history.md) §4).

## 5. Measuring the judge: the labelling ablation (item 5.2)

- **The sample.** 100 served answers of the cost run: all 79 hits, and 21 misses drawn by seed. The draw was fixed
  before anyone looked (Entry 5), and a second draw must print `identical`.
- **The author labelled them blind**: question, product, gold documents and the answer; no reference, no verdict, no
  cache outcome. Then the labels were locked by hash.
- **A reference-free judge was planned and dropped.** `judge-rf-v1` (the same judge, given the gold chunks instead of
  the reference) failed its sanity check, 8 of 12, so the author's labels became the reference-free side (Entry 6).
  One labeller: stated as a limit.
- **Agreement on the 79 hits:** 65 of 79 (82 %, Wilson [72 %, 89 %]), Cohen's κ 0.61. In the 14 disagreements the
  author checked the reference: 1 reference was wrong.

## 6. The noise floor and the correction (item 5.3, ADR-026)

**The two error rates of the judge, on the 79 hits** (`ablation/floor.json`, Entry 7):

| Rate | Meaning | k / n | Rate | Wilson 95 % |
| :--- | :--- | ---: | ---: | :--- |
| **FA**, false alarm (the noise floor) | the judge says `INCORRECT`, the author says correct | 7 / 52 | 13.5 % | [6.7, 25.3] |
| **MI**, miss | the judge says `CORRECT`, the author says incorrect | 7 / 27 | 25.9 % | [13.2, 44.7] |
| disagreement | either | 14 / 79 | 17.7 % | [10.9, 27.6] |

**The problem.** δ is 5 %, but the judge alone wrongly flags 13.5 % of right hits. A judged rate of, say, 15 % could
be mostly the judge's noise. So the judged rate cannot be compared with δ directly.

**The correction** (Rogan–Gladen, a standard fix for a test with known error rates). If `k` of `n` hits are judged
`INCORRECT`:

```
corrected = ( k/n − FA ) / ( 1 − MI − FA )        clipped to [0, 1]
```

The idea: of the hits judged wrong, about FA of the truly right ones are false alarms, and the judge catches only
`1 − MI` of the truly wrong ones. Solving for the true rate gives the formula. The code is
`noise_floor.corrected_rate`.

**Worked value.** 165 of 1000 judged `INCORRECT` gives (0.165 − 0.1346) / (1 − 0.2593 − 0.1346) = **0.0501**. So a
judged 16.5 % is a corrected 5 %. On the cost run, 31 of 94 judged wrong (33 %) corrects to 32 %.

**The interval is wide on purpose.** Each of `k/n`, FA and MI has a Wilson interval, at z = 2.394 so that the three
together cover 95 % (Bonferroni). The corrected interval is the lowest and highest corrected value over the 8 corners
of that box. For the worked value it is [0, 0.304]. It is conservative, and with this floor its upper end never falls
below 5 %.

**Two rules for δ:**
- A point **holds δ** when its corrected rate is ≤ 0.05.
- A point is **certified at δ** only when the upper end of its corrected interval is ≤ 0.05. With this floor no point
  can be certified through the judge, so a judged point is said to "hold δ" and **never** "certified". Only the hand
  audit (§6b) can certify, and only at its two points.

**Two edge cases.** If the judged interval lies wholly below FA's lower end, or wholly above `1 − MI_lo`, the data
contradict the floor: the result is `consistent: false`, with no corrected rate. If `1 − MI − FA` is not positive at
some corner, the correction is refused.

**What the exploratory runs show** (`citable: no`, configuration 4, τ 0.85, old prompt): a′ judged 12.2–17.7 %,
corrected 6.0–13.3 %, every corrected interval from 0 % to between 33 % and 52 %. The correction moves a′ down by about
4–6 points; the width is the floor's small denominators (52 and 27).

## 6b. The `v2` floor and the hand audit (ADR-039, 30 Nov 2026)

Two problems are left after §6: the floor was measured on `v1` and the old prompt, and its interval is too wide to say
whether a point is below 5 %. ADR-039 answers each with labels. It changes nothing else: δ, the judge, the references,
the correction method and a′ are as before.

| | Part A — the `v2` floor | Part B — the hand audit |
| :--- | :--- | :--- |
| **Answers** | Does the judge's error carry over to `v2` and the new prompt? | Is a headline point really below 5 %? |
| **When** | after the 52 validation cells, before the selection | after the test runs, before Headline B is read |
| **Sample** | 150 hits, 30 from each family (3, 3′, the three arms of 4), seed 39 | 300 hits of each of two test points: 4's chosen arm and 3's; seed 39 |
| **Labels** | Entry 5's blind sheet, then the reference check | pass 1: each hit's answer; pass 2: for each wrong hit, its entry's MISS |
| **Gives** | new FA and MI; they replace the `v1` floor for every `v2` point, with no condition | hand a′ = k′ / n with a Wilson interval: "holds δ by hand", "certified by hand" |
| **Cost** | about 2 hours | about 4–5 hours |

- **No condition, on purpose.** Part A does not say "keep the old floor if the new one is close". A rule that picks
  the floor by how the data came out would be a choice made after the fact. The `v1` floor is printed beside it once,
  as a check.
- **Why hand labels can certify and the judge cannot.** A direct sample has no false alarm of 13.5 % under it. With
  300 labels, 3 cache-added errors give 1.0 % [0.3, 2.9], which is certified; 12 give 4.0 % [2.3, 6.9], which only
  holds.
- **Blind.** The two points' items are shuffled into one sheet; nothing shows the configuration, τ, the cache outcome
  or a verdict. Both passes are locked before anyone reads a judged rate of the two test runs.
- **How it is reported.** Entry 11's reading of Headline B still reads the corrected a′. The hand audit is a second
  line beside it. If the two disagree, both are reported, and the hand result is named as the more direct one. Nothing
  is re-selected.

## 7. Wilson intervals, once

Every judged rate `k / n` gets a **Wilson score interval** (95 %, z = 1.96) rather than the simple `p ± 1.96·√(p(1−p)/n)`.
The simple one breaks at small `n` and at rates near 0 or 1, which is exactly where this study works (a few false hits
in a few dozen). Wilson stays inside [0, 1] and keeps its coverage there. The formula is in `metrics.md` R8. It treats
requests as independent trials, which they are not quite (a cache fills as a run goes), so an interval describes this
sample, not the spread of repeated runs.

## 8. Limits, stated

- **The `v1` floor was measured at one point:** configuration 4, gate on, τ 0.85, validation, on answers from the old
  prompt and the old POLICY namespace. ADR-039 replaces it for `v2` with a floor drawn across five families (§6b);
  inside `v2`, that the floor holds across τ is still assumed.
- **One labeller**, the author, for the ablation, the `v2` floor and the hand audit (Entry 6, ADR-039). The hand audit
  has no reference check.
- **The judge's errors may be correlated between a hit and its entry** (same answer, near-same question). Item 6.1's
  design names this as an open risk for the cache-added metric.
- **No reference exists yet for `mutation: on`**, so the staleness rate of RQ3 is not judged yet (item 6.5).

## 9. Commands and files

| Step | Command | Writes |
| :--- | :--- | :--- |
| gold audit | `make judge-gold-check SPLIT=validation` | nothing |
| references, once per split | `make judge-references SPLIT=validation` | `experiments/references/validation/` (gitignored) |
| judge a run | `make judge RUN_ID=…` | `results/{run}/judge/` (gitignored) |
| judge hand-made pairs | `make judge-sanity FILE=…` | nothing; exit 1 when a verdict differs |
| ablation | `make ablation-draw`, `-sheet`, `-lock`, `-score` | `results/{run}/ablation/*` (tracked, no text) |
| noise floor | `make ablation-floor RUN_ID=…` | `ablation/floor.json` (tracked) |
| `v2` floor (ADR-039 A; planned, item 6.2 Phase 11) | `make floor-v2-draw`, `-sheet`, `-lock`, `-refsheet`, `-score` | item 6.2's `evidence/floor-v2.json` (tracked, no text) |
| hand audit (ADR-039 B; planned) | `make audit-draw`, `-sheet`, `-lock`, `-sheet2`, `-lock2`, `-score` | item 6.2's `evidence/hand-audit.txt` |

The scripts are explained in [`Codebase/experiments/runs-and-judge.md`](../Codebase/experiments/runs-and-judge.md).

## 10. Sources

ADR-022, ADR-023, ADR-026, ADR-038, ADR-039 in `docs/decisions.md`; Entries 1–7 of `docs/preregistration.md`; `docs/contracts/metrics.md`
(R5, R7, R8, M08, M20, M21); `docs/contracts/interfaces.md` §I; `experiments/scripts/judge.py`,
`judge_references.py`, `label_ablation.py`, `noise_floor.py`; the trails `docs/work/2026-11-11-labelling-ablation/`
and `docs/work/2026-11-12-delta-noise-floor/`.
