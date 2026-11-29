# The workload pipeline — from real questions to a run's request stream

**For:** the author, as a blueprint for the bottom half of D9 (Ch. 4), a strata figure, and the supervisor.
**Describes:** the frozen `v1` workload (23 Oct 2026, ADR-013 and ADR-015), the frozen `v2` workload (16 Nov 2026,
ADR-035), `replay.py` and `ask.js` at commit `7c36acb` (18 Nov 2026). **About the numbers:** all counts are facts
about the frozen data (`docs/data-card.md` §3, §4, §7, §8).

> **Which workload is used now.** Every run from 16 Nov 2026 on uses **`v2`**: 2,759 questions, validation 1,385
> and test 1,374, capacity 346 and 344. `v2` holds `v1`'s 1,274 questions with their split and fields, and adds
> 1,485, written in the same three rounds under the same rules plus four new ones. §1 to §7 tell how the workload is
> built, with `v1`'s numbers; §8 lists what `v2` adds and changes. `make replay` sends `v2` by default
> (`DATASET_VERSION=v2`).

**The message, in one sentence:** *the questions were written to rules fixed before the text, each tagged with the
one stratum it tests, and split so that no question and its paraphrase sit on both sides.*

---

## 1. The pipeline (the blueprint for D9, bottom half)

```mermaid
flowchart TD
    Q["question pool from Corpus.md<br/>4,706 kept questions of the 152 products<br/>+ the 12 policy documents"] --> SE["① seeds and clusters<br/>546 clusters"]
    SE --> ML["② the model layer, written by Claude<br/>to rules.md (committed before any sheet was read)<br/>rounds: label → write → check (blind relabel)"]
    ML --> IM{"import checks<br/>(mechanical; a failed row is re-written, never repaired)"}
    IM --> B["③ build_workload (no model, deterministic)<br/>data/workload-v1.json · 1,274 questions<br/>one stratum each"]
    B --> SP["④ split by unit<br/>validation 622 · test 652"]
    SP --> GT{"⑤ gate checks<br/>G3: zero Tier-1 collisions<br/>G2: B-within in each split · G1 inside a split"}
    GT --> RF["⑥ run file = one split<br/>K = 622 or 652 → capacity 156 or 163"]
    RF --> Z["⑦ ask.js: Zipf over popularity rank<br/>skew 0.8 · 1.1 · 1.4 · sends product_id"]
    RF --> RP["⑦′ replay.py (judged runs, Phase 5–6):<br/>every question once, seeded order<br/>skips the 16 with no product_id"]
    Z --> GW(["requests to POST /ask"])
    RP --> GW
```

## 2. Step by step

**① Seeds and clusters.** The starting point is the pool of kept PQA questions of the 152 products
([`Corpus.md`](Corpus.md) §2) and the 12 policy documents. Questions that ask the same thing about the same evidence
form a **cluster** (546 in all). One question of a cluster is its **seed**.

**② The model layer.** PQA itself repeats little: shoppers see the Q&A board before they post, so within one product
only 5–14 of 100 questions re-ask something. Real redundancy has to be **modelled**, and the traps the study needs
have to be **written**. So Claude wrote, task by task, from sheets a script prepared:
- **label:** which spec questions the product text answers, one short name per product, which policy each policy
  question belongs to;
- **write:** rewrites of the seeds (questions must name their product, because real PQA questions are asked on a
  product page), paraphrases (close and far), lookalike traps, name swaps, questions about a product **and** a
  policy, and policy wordings;
- **check:** every written spec question labelled again **without its seed**; a disagreement drops it.

The rules and every constant were **committed before the first sheet was read**, and the import refuses to run while
they are changed. A row that fails a check is written again, never repaired by a script.

**③ Build.** `make workload-build` turns the model layer into the workload, with no model and no randomness: two builds
gave the same manifest (`7ee717a846a2…`). Each question gets **exactly one stratum** (§3).

**④ Split by unit.** Whole units go to one side: a **pair of products** for spec questions, a **(shape, department)**
group for policy questions, and the two sides of each minimal pair into **opposite** splits. So a seed and its
paraphrases are never split, which would leak answers from validation into test. **Validation (622)** is for choices
(τ, the operating point); **test (652)** is for the reported results.

**⑤ Gate checks** ([`Corpus.md`](Corpus.md) §2 ⑥). For the workload, three matter most:
- **G3, zero Tier-1 collisions:** no two questions with different grounding normalise to the same Tier-1 key (§5);
- **G2 inside each split:** both splits contain same-product traps;
- **G1 inside a split:** 21 pairs, against a floor of 50, recorded as failed (ADR-014); 26 on today's retrieval
  (re-measured 31 Oct 2026), still failed.

**⑥ Run file and `K`.** A run draws from **one split file**. `K` is that file's number of distinct questions, and the
cache capacity is **`round(0.25 × K)`**: 156 for validation, 163 for test. A cache smaller than the question set makes
eviction real.

**⑦ The request stream.** `k6/ask.js` picks questions by a **Zipf** distribution over each record's popularity rank,
with a skew swept over **0.8, 1.1 and 1.4** (default 1.1). Redundancy is the independent variable: uniform would make
the cache look useless, a fixed cycle would make it look perfect. This is the stream of the rate sweeps (Phase 7).

**⑦′ The judged runs use `replay.py` instead** (`make replay SPLIT=validation`). It sends **every question once**, one
at a time, in a seeded order, so two runs see the same sequence and every question gets exactly one judged answer.
It checks the memory pressure every 50 requests and stops at red.

**The 16 questions with no `product_id`.** Since ADR-025 the gateway refuses a request without a `product_id` with
`400`. 16 validation questions have none (department-level wordings), so `replay.py` skips them before it orders the
rest: **a validation replay sends 606**, and B-within there falls from 124 to 108. The test split has none, so it
sends all 652. The **frozen file still holds 622**, and `K` = 622 and the capacity 156 do not change. `k6/ask.js`
still sends those 16 without a `product_id`, so they get `400` until it skips them as `replay.py` does
(ADR-025 lists it among the callers not yet fixed).

## 3. The strata (a blueprint for a strata figure or table T8)

| Stratum | Wording | Evidence | What it tests | Count |
| :---: | :--- | :--- | :--- | ---: |
| **A** | similar | same | safe reuse: what a semantic cache **should** serve | 761 |
| **C** | different | same | why exact match is not enough: Tier 2's reason to exist | 150 |
| **B-within** | similar | different, **same product** | the trap **only the evidence check** can catch | 272 |
| **B-cross** | similar | different, other product | a trap a `product_id` key also catches | 22 |
| **D** | any | a product **and** a policy | grounding on two kinds of document (the MIXED lane) | 69 |
| | | | **total** | **1,274** |

- **Traps:** 284 (272 B-within + 12 B-cross name swaps; the 10 "same name" swaps are not traps). Only **182 of
  284** have a partner close enough (cosine ≥ 0.85) to reach the τ check at all (figure F2). Trap fraction 0.2229.
- **Why B is split in two.** If every trap were across products, putting `product_id` in the cache key would catch
  them all for free, and C1 would be redundant by construction. B-within is the case that needs the evidence check.
- **94 questions** are not answerable from their product's record; they ride in the run files marked
  `answerable: false`.

```mermaid
quadrantChart
    title Strata by wording and evidence
    x-axis Different wording --> Similar wording
    y-axis Same evidence --> Different evidence
    quadrant-1 B traps - must refuse
    quadrant-2 Unrelated - a miss is right
    quadrant-3 C - Tier 2 needed
    quadrant-4 A - safe reuse
```

*(Mermaid's quadrant chart is a sketch. In draw.io, draw a 2 × 2 grid with these four labels and put D as a separate
box beside it: it is defined by its grounding, not by these two axes.)*

## 4. Key numbers

| Quantity | Value |
| :--- | :--- |
| questions | 1,274 (validation 622, test 652); a validation replay sends 606 |
| clusters / paraphrase records / lookalike traps | 546 / 555 / 99 |
| strata | A 761 · B-within 272 · C 150 · D 69 · B-cross 22 |
| traps that can reach τ | 182 of 284 |
| `K` → capacity | 622 → 156 (validation) · 652 → 163 (test) |
| Zipf skews | 0.8 · 1.1 · 1.4 |

## 5. What G3 guarantees for Tier 1, and what it does not

Tier 1 is a bare hash of the normalised question and runs **no** reuse rule. If two questions with different
answers normalised to the same text (for example "-10 °C" and "10 °C", or "Model A-1" and "Model A1"), Tier 1
would serve one answer for the other, forever. **G3 guarantees there is no such pair in the frozen workload**, so
on the test split Tier 1 cannot be wrong. It guarantees **nothing about real traffic**: that is a limitation to
report (`Tier 2.md` §12a, row 2).

## 6. Limitations to state with this figure

- **Written by a model (Claude)**, to rules fixed in advance. So the judge is **not** Claude: it is `gemma3:4b`, with
  references written by `qwen3.5:4b` (ADR-022, ADR-023; [`Judge and noise floor.md`](../Evaluation/Judge%20and%20noise%20floor.md)).
- **Mostly literal.** Conditions are rarely said in other words, so synonym errors (`RAG.md` §5) are understated.
- **G1 failed** (21 of about 50 pairs; 26 on today's retrieval): less power to show C1 on same-product traps.

## 7. Drawing notes

- **Two figures, not one:** the pipeline (this doc §1, joined to [`Corpus.md`](Corpus.md) at the gate for D9), and the
  strata (§3, as a 2 × 2 grid plus D, or as table T8).
- **Must show:** "written to rules fixed before the text"; the split **before** the gate; `K` → capacity on the run
  file; Zipf with its three skews.
- **Name the writer honestly:** "Claude", with "blind relabel" on the check step.
- **File:** `d09-corpus-build` (shared with `Corpus.md`).

## 8. `v2`: what the second workload adds (16 Nov 2026, ADR-035)

**What stays.** Every `v1` question keeps its split, `product_id`, gold documents, cluster, stratum and pair. The
build, the three rounds, the split by unit and the rule "rules before data" are as in §2.

**What changes for every question.** In `v1`, 16 department-level laptops questions had no `product_id`, so a
validation replay skipped them and sent 606. **R10 (v2)** gives each of them one laptops product, chosen by hash
(the two sides of a pair share one). They are the only `v1` questions that change. So **every `v2` question has a
`product_id`, and a validation replay sends all 1,385.**

**Four new rules** (`rules-v2.md`: `v1`'s rules word for word, then R10 (v2) to R13; committed at `79fcfe4`, before
the first sheet was read):
- **R11:** a policy question is worded from a real PQA question when one fits; Claude writes one only when none does.
- **R12:** a new department's name swap goes to the same-leaf product with the closest title whose record gives a
  **different** answer.
- **R13:** three far paraphrases per seed (`v1`: one), and two D questions per eligible new product.

**The strata of `v2`:**

| Stratum | Validation | Test | Floor |
| :---: | ---: | ---: | ---: |
| **A** | 828 | 831 | 400 |
| **B-within** | 212 | 221 | 150 |
| **C** | 166 | 151 | 100 |
| **D** | 153 | 142 | 60 |
| **B-cross** | 26 | 29 | 50, **missed** |
| total | 1,385 | 1,374 | |

**Key numbers of `v2`:**
- `K` → capacity: 1,385 → **346** (validation), 1,374 → **344** (test).
- Who wrote the wording: real PQA 586, PQA template 190, Claude 1,983.
- Traps that can reach τ (cosine ≥ 0.85 with their partner): 124 of 232 in validation, 146 of 246 in test.
- Not answerable from the product's record: 218 (validation 88, test 130).

**Three floors were missed, and the author accepted them as measured, not tuned** (2026-11-16):
- **B-cross:** 26 and 29 against 50. More name swaps gave the same answer than in `v1`, so fewer could be used, and
  raising R12's constants after labels exist is barred by the rules.
- **Reach:** only 1 B-cross probe per split is close enough (cosine ≥ 0.85) to its partner to meet the τ check. A
  name swap moves a short question's vector a lot (median cosine 0.76 in validation).
- **Real wording** of policy questions: 0.259 against `v1`'s 0.333. The intervals overlap; R11 allowed no more.

**Two deviations from the written rules, recorded in ADR-035:**
- **The unit merge.** R12's partners come from the whole leaf, so a new name swap's seed could sit in the other split.
  For the new departments, the swap's unit and its seed's unit are joined **before** the split, so no pair crosses it.
  `v1` units never merge.
- **The read of 60.** A fresh Claude agent read 60 rows; 4 broke their rule. Three far paraphrases were **dropped**
  after the split, not written again as the rules say, because the import never overwrites a row.

**What it means for the results.** B-cross is thin, so its intervals will be wide, and the namespace's effect there
rests on `product_id` anyway (ADR-024); 3′ shows that share. B-within, the stratum the claim rests on, grows from 124 to
212 in validation. No `v2` number pools with a `v1` number.

## 9. Sources

`docs/data-card.md` §3, §4, §7, §8; ADR-013, ADR-014, ADR-015, ADR-025, ADR-035; `experiments/scripts/build_workload.py`,
`corpus_gate.py`, `replay.py`; `experiments/k6/ask.js`; trail `docs/work/2026-11-15-corpus-v2/`;
[`data-build.md`](../Codebase/experiments/data-build.md).
