# Data Card

**Status:** v0.9 — sources chosen (ADR-002), **products selected (ADR-011, item 3.2)**, **policy documents written (ADR-012, item 3.3)**, **workload built as a draft (item 3.4, ADR-013)**, corpus `v1` **frozen 2026-10-23 with G1 recorded as failed** (item 3.6, ADR-014, ADR-015; §7); **`v2` frozen 2026-11-16 with G1 passing and three workload floors missed and accepted** (item 6.0b, ADR-035; §8) · **Created:** 2026-07-23 · **Revised:** 2026-11-16
**Companion to:** `Final_Proposal.md` (§9.3 datasets), `contracts/interfaces.md` (§C chunk-IDs, §D Tier-1 key), `decisions.md` (inherited state and every decision from 2026-09-22 on).

**Purpose.** Document provenance, licensing, schema, and versioning for every data artifact the study consumes or produces, so results are reproducible and the open-source deliverable (proposal §13) is legally clean. Items marked **`TODO(W8)`** are filled when the corpus is frozen.

**Freeze policy.** At **W8** the experimental snapshot `v1` is frozen and hashed. `dataset_version`, `snapshot_sha256`, and **`K` for each run file (distinct-query count, which sets cache capacity)** are recorded here and in every run manifest (the evaluation Re-chunking or corpus edits bump the version. **No experiment runs against an unfrozen corpus**, and none against one that has not been through the five gate criteria in §7 (G1–G5). **`v1` passed G2 – G5 and failed G1; the failure is recorded as a finding (ADR-014), it is not a pass.**

> ⚠️ **Two corpora — do not conflate them.**
>
> | Corpus | Built | Size | Status |
> | :--- | :--- | :--- | :--- |
> | **`dev-v0`** | W5 | ~40 products, 4 policy docs, no category balance | **Throwaway.** Exists only to make the pipeline run during the 3-week runway. Not hashed, not versioned, **not citable in any result.** Kept after the freeze (item 3.6): the live checks and the demo still use it |
> | **`v1`** | W8 | ~150 products, **≥3 categories**, per-category policies | The **frozen experimental corpus**. Hashed, versioned, and gated by §7 |
>
> Both use the **same frozen embedding model and chunking config** (the frozen embedding model/the frozen chunking, frozen W5), so `v1` is a content expansion rather than a re-chunk. Any number in the pre-thesis report that comes from `dev-v0` must be labelled preliminary and non-authoritative.

> **`v2` (2026-11-16, ADR-035)** holds all of `v1` and adds five departments. It is the corpus of every later run; `v1` stays frozen and unchanged. §1 to §7 and Schemas describe `v1`. **§8 says what `v2` adds or changes.**

> **Sizes cut by the scope reduction (2026-08-09).** Product subset 500–2,000 → **~150**; policy corpus 5–10 → **8** documents (raised to **~13** by ADR-002, because opposing conditions live in separate documents); the reuse-safety training set is replaced by a smaller **judged evaluation set** (no training, so no splits). A small clean corpus beats a large messy one, and W8 is a hard timebox.

| Artifact | Source | License posture | Frozen |
| :--- | :--- | :--- | :--- |
| Product catalog (~150) | **Amazon-PQA** — six leaf files → four departments (ADR-002) | **academic use granted; redistribution NOT granted** → build script + hash manifest | frozen 2026-10-23, snapshot `a5708fefa62c…` (ADR-015) |
| Query workload | **Amazon-PQA** — same records as the catalog | **academic use granted; redistribution NOT granted** → build script + hash manifest | frozen 2026-10-23, snapshot `a5708fefa62c…` (ADR-015) |
| Policy corpus (~13 docs) | self-authored | author-owned → releasable | frozen 2026-10-23, snapshot `a5708fefa62c…` (ADR-015) |
| Answerability check labels | **ePQA** (Amazon Science), 3 CSVs — §1 | **CDLA-Sharing-1.0**: redistribution permitted under the same terms; used for a counts-only check, nothing derived is tracked | pinned 2026-10-20 |
| Paraphrase stress set | mined + machine-generated | derivative — see below | `TODO(W8)` |
| Update set (20 edits) | self-authored edits of `v1` chunk text — §5 | policy edits author-owned; product edits carry **Amazon-PQA** text → the set is **gitignored**, only its hash manifest is tracked | built 2026-10-29, sha256 in `data/update-set-manifest.json` (§5) |
| Judged evaluation set | auto-generated + ~100 human-verified | author-owned | thesis W14 |
| Run outputs: `experiments/results/*/raw/` (evaluation log, served answer text) | the gateway, over the artifacts above | **derivative of Amazon-PQA** (verbatim question text; LLM answers grounded on PQA chunks) → **gitignored, never published**; `manifest.yaml` may be tracked (ADR-005) | per run |

---

## 1. Product catalog (Amazon-PQA)

> **Changed 2026-09-21 — the source is now Amazon-PQA.** The source was `Amazon-Reviews-2023` metadata joined to `AmazonQA`. It is now **Amazon-PQA**, where each record carries the question *and* the product content, so no join is performed and `asin`-against-`parent_asin` stops being a risk to measure. §3 changes with it.

- **Source:** **Amazon-PQA**, AWS Open Data, `s3://amazon-pqa` — one JSON-lines file per category, served over **plain HTTPS with no credentials and no AWS CLI** (`https://amazon-pqa.s3.amazonaws.com/amazon_pqa_<category>.json`). Download only the category files listed below, never the full archive (2.27 GB compressed; ~17 GB of JSON across all 100 files). **Chosen 2026-10-04 (ADR-002); downloaded 2026-10-03; kept gitignored in `data/raw/pqa/`:**

  | File | Bytes | sha256 |
  | :--- | ---: | :--- |
  | `amazon_pqa_unlocked_cell_phones.json` | 821,444,488 | `007178b847b2fb2b3bbdee7a79982dfcf7c51818f7cc909c5b4b5381c249424c` |
  | `amazon_pqa_traditional_laptops.json` | 403,702,059 | `86452e67a51d029d8ff7419b2f4fe3037c2a1fcf27a2de199d859e35bf098b5f` |
  | `amazon_pqa_led_&_lcd_tvs.json` | 178,273,635 | `bd8e9530c3ae2b678fd773c612e612770ce7b601b3b340d38f468767861622f1` |
  | `amazon_pqa_over-ear_headphones.json` | 278,531,682 | `b784c7e144257dbc1eb77e76ab46aaaba786d73280b533701a2314860344b320` |
  | `amazon_pqa_chairs.json` | 138,252,584 | `b015bea4871be949d5ca332a605fb0b1f1ebba5d89a903e277a857b1567b73c0` |
  | `amazon_pqa_home_office_desks.json` | 95,549,762 | `2d89b15fc9c592539a4af9f4806517896e04594c7333ffdd68e5418a34fcba74` |

  Together: **1,212,029 questions over 71,794 products**. ⚠️ **Verify by sha256 and parse rate, not by ETag.** The S3 ETags are multipart with an unpublished part size, so they cannot be recomputed. Single connections can throttle to ~15 KB/s, so the builder downloads with resume and byte ranges. Four records in `unlocked_cell_phones` carry an empty `question_text` in the source: skip them and still assert a non-zero parse rate.
- **⚠️ License / redistribution — academic use granted, redistribution NOT granted.** Two sources conflict and this study takes the more restrictive, because the cost of being wrong falls on a public repository. The AWS Open Data Registry entry records `License: https://cdla.dev/permissive-1-0/`; the dataset's **own `readme.txt`** — which that same entry names as its `Documentation` — instead carries the ACM personal/classroom notice: *"Permission to make digital or hard copies … for personal or classroom use … provided that copies are not made or distributed for profit or commercial advantage … For all other uses, contact the owner/author(s)."* The string "CDLA" appears nowhere in it. **Therefore:** using PQA for this thesis is the granted case; publishing a derived corpus is not. `data/v1/` stays gitignored and ships as a **download-and-build script plus a hash manifest**, reconciled with the project LICENSE. **Required citation:** Rozen, Carmel, Mejer, Mirkis and Ziser, *"Answering Product-Questions by Utilizing Questions from Other Contextually Similar Products"*, NAACL-HLT 2021 — BibTeX in the dataset readme.
- **⚠️ The dataset's documentation does not match its data — write the builder against the bytes.** `readme.txt` describes `asin_id`, `bullet_points`, `is_yes-no_question`, `yes-no_answer`, `answer_text`. The records actually carry **`asin`**, **`bullet_point1` … `bullet_point5`**, **`question_type`** (`"yes-no"` | `"WH"`), **`answers`** (a list of `{answer_text}`) and **`answer_aggregated`**, alongside `question_id`, `question_text`, `brand_name`, `item_name`, `product_description`. A builder written against the documentation produces **empty records with no error**; the builder must assert a non-zero parse rate.
- **⚠️ PQA products chunk to roughly one chunk each, and that is fine — but it is not requirement 3.** Measured 2026-09-21: median product prose (five bullets plus description) is **504 characters**, ≈ 126 tokens at the frozen `chunk_size = 256`, with `product_description` frequently empty; only **1.6 %** of products would reach ≥ 3 chunks. The earlier argument that prose would chunk more readily than a spec table is **withdrawn**. `v1` corpus requirement 3 rests entirely on the **authored policy** half of §2. What PQA does fix is corpus *diversity*: `dev-v0`'s G1 = 0 came from 44 chunks in total, where one PQA category supplies over a thousand. **Not true of the selected 152 (measured 2026-10-20, ADR-011):** the selection favours long text, and its products split into a median of **2 – 5 chunks** per leaf (phones 3, laptops 3, TVs 2, headphones 5, chairs 2, desks 3) against 1 – 2 for the probe's pool, through the real `record_to_document` and splitter. More chunks give containment more gradient, in the headline's direction: a limitation of C1.
- **Subset criteria:** **~150 products across ≥ 3 categories** (proposal §9.3, timeline W8). Small on purpose — the corpus exists to exercise the cache, not to stress retrieval — but **not single-category**: see the sensitivity gate in §7. **Categories are four store departments** (ADR-002). PQA has no department-level file, so each department draws on one or two leaves, and the department is the `category` that product and policy records share (§2 requirement 1). **Frozen at item 3.2 (ADR-011): 152 products** — phones 38 · laptops 38 · electronics 38 (TVs 13 + headphones 25, after fallback step 1) · furniture 38 (chairs 19 + desks 19). The rule is the selection bullet below.
- **⚠️ Select into the thick tail; do NOT sample uniformly.** Questions per product is heavily skewed *within* a category and varies ~4× *between* categories on the original shortlist — `inkjet_printers` median **8** (63.7 % of products with ≥ 5 questions), `chairs` median **2** (24.3 %, but 19,193 products, so 4,664 still clear it). A uniform draw from a thin category returns mostly single-question products, from which **no stratum A or C pair can be built at all**. Record the selection rule used.
- **⚠️ Category choice must satisfy two constraints at once.** §2's requirement 2 wants categories whose return *and* warranty windows genuinely differ; this section wants categories thick in questions per product. They are independent, and the shortlist in earlier planning was assembled against the first only. **Resolved 2026-10-04 (ADR-002)**, with the author's own requirement added as a third constraint, recognisable departments:

  | `category` | Leaf file(s) | What drove the choice | Pool* |
  | :--- | :--- | :--- | ---: |
  | `phones` | `unlocked_cell_phones` | Department required by the author. Preferred to `carrier_cell_phones` on every measure; 14-day window and an opened-vs-unopened fee (Target, Best Buy) | 1,811 |
  | `laptops` | `traditional_laptops` | Department required by the author. 30-day window; new vs renewed (Amazon 30 vs 90) | 1,312 |
  | `electronics` | `led_&_lcd_tvs` + `over-ear_headphones` | TVs: densest clustering among non-phone electronics leaves, lowest prose-warranty conflict. Headphones broaden the department | 302 + 399 |
  | `furniture` | `chairs` + `home_office_desks` | Largest pool; 90-day general-merchandise window (Target); opened vs unopened (IKEA 180 vs 365) | 796 + 339 |

  \*Products with 5–50 questions after removing price, stock and carrier questions, ≥ 3 bullets, no warranty term in their own prose, and ≥ 1 near-duplicate question pair (content-word Jaccard 0.45–0.99; exact repeats excluded). **These are upper bounds**: the answerability filter below will shrink them. Evidence: `docs/work/2026-10-03-pqa-category-choice/`. *(2026-10-20: these are **the probe's rule**. They reproduce exactly on the 3.1 interim, by re-running `example_product.py` and inside the selector, where they are pinned. The frozen rule below is stricter: 452 products are eligible.)*
- **✅ Selection rule — frozen at `super-plan.md` item 3.2 (ADR-011, 2026-10-20).** ⚠️ **Most real questions are not answerable from their own product record**: ~20–23 % are answerable from specifications (ePQA 22.9 %; Flipkart ~20 %), and a hand-read laptop example had 1 in 15. Without an **answerability filter**, the reference `LLM(retrieve(q), q)` becomes "not available" for most queries, reuse becomes trivially safe, and natural traps stop being traps. The rule, committed before any run (`experiments/scripts/select_pqa.py`; design and evidence: `docs/work/2026-10-19-pqa-thick-tail-selection/`):
  1. **Questions.** Drop price and stock questions, then carrier questions (the probe's regexes). Tag warranty and return questions `policy`: their answer is in §2, not in the product. Tag every other question `spec`, **answerable** by rule **R2**: at least half of its content tokens (the probe's tokenizer: `[a-z0-9]+`, lower case, the probe's stop list, length > 1) are in the record's text (title, brand, bullets, description; not the `Category:` line), **after removing the tokens found in ≥ 10 % of the leaf's titles**. R1, the same without that removal, is reported and never selects.
  2. **Products**, in this order: a title · ≥ 3 non-empty bullets · no warranty term in the title or the prose · records that agree (3.1's `fields_conflict`; 78 products) · 5 – 50 kept questions · ≥ 5 R2-answerable spec questions · ≥ 1 near-duplicate pair (Jaccard 0.45 – 0.99, identical token sets excluded) **among the R2-answerable ones**.
  3. **The draw.** Per leaf, rank the eligible asins by `sha256("v1-item-3.2:" + asin)` and take the quota: 38 per department, split evenly over its leaves. A short leaf stops the run; only the author applies the pre-registered fallback. **Applied: step 1**, TVs had 13 eligible of 19, so TVs 13 + headphones 25.
  4. **Funnel, eligible / in:** phones 205 / 15,298 · laptops 77 / 19,742 · TVs 13 / 3,970 · headphones 52 / 6,605 · chairs 65 / 19,193 · desks 40 / 6,986. After `cap`, the `answerable` step removes the most everywhere.

  **The answerability criterion and its agreement.** R2 is a **pre-filter, not a label**. Against the 194 PQA questions that carry ePQA's labels (188 distinct, 143 spec, 93 of them phones): R2 precision **4 / 19 = 21 %** [8.5, 43.3], recall 4 / 12, κ 0.17 (ePQA's label 2 from a bullet or description). A blind audit of 100 selected questions (25 per department) — ⚠️ **marked by a model (Claude) at the author's request, not human-verified, by the marker who wrote R2** — gave precision **21 / 60 = 35 %** [24.2, 47.6] and negative predictive value **39 / 40 = 97.5 %** [87.1, 99.6]. R2's "unanswerable" is reliable (against ePQA its NPV is 93.5 %, 116 / 124, and its recall 4 / 12); its "answerable" is right about one time in three, mostly where the record mentions the word without settling the question. **Expected yield:** about 410 (≈ 285 – 560) of the 1,180 R2-answerable pool questions are truly answerable, an input to 3.4 and to `K`, to be measured there. **Consequence (ADR-011):** item 3.4 labels again every R2-answerable question that becomes a workload query, and a sample of the R2-unanswerable ones; spec questions the record cannot answer are a separate stratum, reported apart, never in the headline. ⚠️ **A lexical rule biases what C1 measures:** it keeps questions whose words are in the record, which retrieval finds more easily and `S_lex` scores higher.
- **ePQA, the answerability check's labels (provenance).** `github.com/amazon-science/contextual-product-qa`, folder `ePQA/`, at commit `cec976cc2f2218aa76e562ecc9c7d79f1f3271bc`, fetched 2026-10-20T09:15:09Z by `make epqa-fetch` into `data/raw/epqa/` (gitignored). `train.csv` 37,486,800 bytes `b63de968…`, `dev.csv` 2,986,475 bytes `ec5c4865…`, `test.csv` 5,871,044 bytes `a01387cf…` (full sha256 in `answerability_check.py` and the trail's `evidence/epqa-fetch.log`). Licence **CDLA-Sharing-1.0** (the repository's own `LICENSE`). Used only by `make pqa-answerability`, which writes counts; no ePQA text is tracked. **Citation** (the README names this paper for ePQA): Shen, Asai, Byrne and de Gispert, *xPQA: Cross-Lingual Product Question Answering across 12 Languages*, arXiv:2305.09249, 2023.
- **Titles that can contradict a policy document (item 3.3, counted 2026-10-21 by `make policy-sources`, counts only).** 10 of the 152 titles carry a condition the policy corpus does not model for them: phones 7 (Renewed 2, "International Version" 4, "No warranty" 4; one title can hold several), electronics 2 Renewed, laptops 1 Renewed. **Decided by the author: they stay** (ADR-011 unchanged). **For 3.4:** no policy-lane or stratum-D query names one of them. A C1 limitation.
- **Empty and thin products exist.** 2.7–9.1 % of products per leaf have no bullets and no description, and the document is then the title alone. The ≥ 3-bullets filter removes them. 3.4–16.8 % state a warranty term in their own prose, which can contradict the authored warranty documents of §2. **Decided (ADR-011): excluded,** and the title is tested too, since it is embedded.

- **Skip rules fixed at the freeze (item 3.1, D9 and D12).** They shape the question pool and so `K`. The **first parsed record** of an asin wins. A lone surrogate is **replaced with U+FFFD and counted** (not dropped). A non-string value is **counted, not coerced** (`bad_type`). Changing one changes `K` and needs a new `dataset_version`.

## 2. Policy corpus (self-authored)
- **Provenance:** **12** policy documents (returns and warranty; **no shipping**: the question pool has no shipping tag, and shipping has no condition to split) authored in-house, modelled on real store and maker pages. Author-owned → freely releasable. **Fixed at item 3.3 (ADR-012)**: 8 per-department documents, 4 of them split in two by a condition. The tracked source is `data/policies-v1/`; 3.6 copies it into `data/v1/`. **Drafted by a model (Claude) from the term table only**, by rules committed before the first document (`c9a93f6`), and **read and approved by the author** (P8; task `approvals.md`): all 12 on 2026-10-21; 8 were then changed by `/ai-review` (F1, F3, F4) and **re-read and approved by the author** the same day, so all 12 are approved in their current text.
- **Per-department windows, modelled on published policy** (primary sources, fetched 2026-10-03):

  | `category` | Return window — modelled on | Opposing conditions available |
  | :--- | :--- | :--- |
  | `phones` | 14 days — Target; Best Buy (activatable devices) | opened (restocking fee: Target up to $35, Best Buy $45) vs unopened; domestic vs international warranty (21.6 % of phone warranty questions) |
  | `laptops` | 30 days — Target electronics | new (30) vs renewed (90) — Amazon; domestic vs international warranty (26.4 %) |
  | `electronics` | 30 days — Target electronics | none found in a primary source |
  | `furniture` | 90 days — Target general merchandise | opened (180) vs unopened (365) — IKEA |

  *(The table above is the 2026-10-03 survey. The terms v1 uses are in the document list below; laptops now take both sides from Amazon and furniture from IKEA, which replaces ADR-002's "14 / 30 / 30 / 90".)* `laptops` and `electronics` share 30-day returns by design: identical answers under different `doc_id`s measure what namespace partitioning costs in refused safe reuse.
- **⚠️ Per-category, not global.** Return/warranty windows must **genuinely differ across the product categories** of §1. A single global return policy makes every policy question retrieve the same chunk, drives source overlap to ≈ 1 everywhere, and nulls C1 by construction of the corpus rather than by finding (§7).
- **Why in-house:** the invalidation experiment (RQ3) needs *controlled* edits; only a corpus under the author's control permits that (proposal §9.3). Policy documents are also where the lookalike traps live — two categories with genuinely different return windows is what makes the provenance signal testable.
- **⚠️ Four structural requirements for `v1`, each measured against what `dev-v0` actually produced:**
  1. **A product↔policy join key.** Policy records carry `category`; product records already do. In `dev-v0` the ingest writes `category: ""` for *every* policy, so the tag is empty on all four policy documents and **there is no join in either direction** — which makes a mixed specification + policy question structurally ungroundable.
  2. **Per-category *warranty* windows, not only return windows.** `dev-v0` shipped one global `policy-warranty` and one global `policy-shipping`, leaving **exactly one differentiated axis (returns) covering two of four categories** — `kitchen` has no return policy at all.
  3. **Policy documents long enough to chunk into ≥ 3 chunks.** `dev-v0` ingested 44 documents into **44 chunks — one per document**, because the authored text falls under `chunk_size = 256`. A singleton `sources(e)` makes `overlap = |A ∩ B| / |B|` take only **0 or 1**: θ has nothing to sweep and the C1 frontier degenerates to a step function. the frozen chunking anticipated this from the `chunk_size` direction; `dev-v0` reached it from the *document-length* direction instead.
  4. **A stratum taxonomy that separates provenance from wording** (below).
- **The documents (item 3.3, ADR-012).** Sources and the stating line of each term: `docs/work/2026-10-20-policy-documents/evidence/sources.md`.

  | `doc_id` | `condition` | `terms` | Source | Feeds |
  | :--- | :--- | :--- | :--- | :--- |
  | `policy-return-phones-unopened` | packaging = unopened | 14 days | Best Buy | B-within |
  | `policy-return-phones-opened` | packaging = opened | 14 days, $45 | Best Buy | B-within |
  | `policy-return-laptops-new` | grade = new | 30 days | Amazon | category-level pairs, or B-cross |
  | `policy-return-laptops-renewed` | grade = renewed | 90 days | Amazon Renewed Guarantee ⚠️ | category-level pairs, or B-cross |
  | `policy-return-electronics` | — | 30 days | Target | — |
  | `policy-return-furniture-unopened` | packaging = unopened | 365 days | IKEA | B-within |
  | `policy-return-furniture-opened` | packaging = opened | 180 days | IKEA | B-within |
  | `policy-warranty-phones-domestic` | region = domestic | 12 months | Samsung | B-within |
  | `policy-warranty-phones-international` | region = international | not covered | Samsung | B-within |
  | `policy-warranty-laptops` | — | 1 year | HP ⚠️ | — |
  | `policy-warranty-electronics` | — | 1 year | Sony ⚠️ | — |
  | `policy-warranty-furniture` | — | 10 years | IKEA | — |

  Titles are `{Return Policy | Warranty} - {Department}[, {Value}]` (region: `{Value} Service`). Every pair of a return and a warranty document in one department is also a `kind` pair, which feeds B-within ("warranty period?" against "return period?").
  - **Choosing a source** (fixed before any warranty page was fetched): the department's return retailer; for warranty, that retailer if it publishes its own (IKEA), otherwise the maker most common among the department's selected products, by the Brand field or else the title's first word (amended by the author when the Brand field proved mostly empty), skipping words that are not a maker name (the author, for electronics). Phones → Samsung (11), laptops → HP (9), electronics → Sony (3, tied with TCL).
  - ⚠️ **Weak sources, accepted by the author and flagged:** Amazon's pages returned HTTP 503 (laptops rest on the 2026-10-03 reading, and some Renewed items get 30 days plus an 11-month warranty instead); HP's pages timed out (1 year from a search summary and a 2004 HP PDF); sony.com blocks the fetch tool (1 year from Sony's old TV manuals; an old headphone manual says 90 days, and the author picked 1 year under W6). Samsung's page also says some listed models get limited international support.
  - **The laptops region split was dropped** by the pre-registered fallback: HP's warranty "is applicable in all countries", so both sides would carry one term. **Requirement 2 holds only in part:** warranty differs through furniture (10 years) and the phones region pair; phones (12 months), laptops and electronics (1 year) share one duration. Return windows take five values (14 / 30 / 90 / 180 / 365 days).
  - **Writing rules** (`design.md` §4, W1–W9): original text from the term table only; one six-section outline per kind, 550–800 words; the main term concrete, in the opening section, written exactly as in `terms`; a document names only its declared condition, never its sibling's, and a return document never names warranty words (or the reverse); **siblings are minimal pairs** (the same text, the condition word once in every section, only the term sentences differ: token Jaccard 0.94–0.97), **except the phones warranty pair** (Jaccard 0.55): "covered" against "not covered" cannot share one text, so each is written to be true on its own (`/ai-review` F3, the author's decision); department, not product; the only numbers are the terms; no member, holiday, receipt or state rules; ASCII; no text changed to move a retrieval result.
  - **How each pair differs, for reading the support gate** (review M1). By a number both ways: laptops (30 / 90 days), furniture (365 / 180 days). **By a number one way only:** phones returns (an opened answer carries "$45"; an unopened answer, "no fee", has no number and `no` is a stopword) and phones warranty (a domestic answer carries "12 months"; an international answer, "not covered", has no number and `not` is a stopword). In the number-less direction both arms of the gate are expected to be blind; and since the numeric arm accepts a number found in any fresh chunk, a sibling's chunk 0 in the fresh top-k can let a number through (measured at 3.6).
  - **Only two kinds, on evidence (2026-10-21).** Shipping was first dropped because the pool has no shipping tag, but 3.2's tagger only looks for return and warranty words. A counts-only keyword probe plus a 72-row sample, marked by a model at the author's request by a rule committed before any row was read (`docs/work/2026-10-20-policy-documents/evidence/policy-scope.md`), found **about 6 – 10 stable store-policy questions outside returns and warranty in the 4,706** (≈ 0.1 – 0.2 %): "do you ship to <country>?" (≈ 4, phones) and buying a protection plan (≈ 2 – 3). Delivery dates, shipping fees and customs duties are policy but dynamic, so they bypass the cache. **Decided by the author: the corpus keeps returns and warranty only.** For 3.4: the tagger misses return and warranty questions worded as "replacement" or "send back", so 127 undercounts them.
  - **Accepted exceptions to the rules, recorded** (`/ai-review` F4): the shared phones text keeps a conditional "if you added a SIM card" step and an applied-screen-protector exception, and the electronics return text keeps a headphone hygiene rule. None is a condition axis. The gift and gift-receipt sentences were removed (W7).
  - **The word list was widened after the text existed** (`/ai-review` F2: white space collapsed before matching; "outside of the", "USA", "non-US", "foreign", "other countries", "worldwide", "unsealed", "reopened", "open the box" added). None of the 12 documents hit an added word.
  - **Statistics** (`make policy-check`, llama-index-core 0.14.23, chunk size 256, overlap 40): 555–600 words and 4 chunks per document, 48 policy chunks in all; the main term in chunk 0 of every document.

### Query strata for `v1`

The three existing strata (natural cluster / generated paraphrase / constructed trap) cannot distinguish *similar query, same provenance* from *differently worded, same provenance* — both land in the first two. `v1` tags every query with exactly one of:

| Stratum | Query similarity | Provenance | What it tests |
| :---: | :--- | :--- | :--- |
| **A** | high | **same** | Safe reuse — the case a semantic cache *should* serve |
| **B-cross** | high | **different**, *different product* | The lookalike trap across products. **A `product_id` cache key also solves this one** |
| **B-within** | high | **different**, *same product* | ⚠️ The trap **only provenance solves**. See the gate criterion in §7 |
| **C** | low (different wording) | same | Why exact-match alone is insufficient — Tier 2's reason to exist |
| **D** | any | spans **product and policy** | Multi-source-type grounding. Requires requirement 1 above; **impossible in `dev-v0`** |

> ⚠️ **Why B is split.** If every B pair is *cross-product*, then adding `product_id` to the cache key reproduces C1's entire benefit at zero cost, with no retrieval round-trip on the hit path — and C1 is redundant **by construction of the corpus**. `product_id` is metadata known *before* retrieval. Provenance is the grounding, known only *after* it. B-within pairs are the cases where those two differ, and they are what makes the rule non-redundant. Build them as same-product pairs differing in policy dimension or applicable condition: *"how long is the **warranty** period"* vs *"how long is the **return** period"*, or *"can I return this if it's **opened**"* vs *"…**unopened**"*. These exist only if policy documents chunk finely enough to separate conditions, which is a **second, independent reason** for requirement 3 above.

## 3. Query workload

**The workload is split by half. Both halves take their wording from real traffic, but only the product half takes its grounding from real content.**

| Half | Source | Why |
| :--- | :--- | :--- |
| **Product-specification questions** | Real shopper questions from **Amazon-PQA** — the same records that supply §1's product content | Real wording and real traps. ⚠️ **Corrected 2026-10-03:** paraphrase *within one product* is low. Of 100 questions about one product, 5–14 re-ask something already asked (frozen embedding, cosine ≥ 0.85), and clusters are pairs, not families. PQA records what shoppers *post*, after the public Q&A board has shown them what was already asked, so it under-represents traffic redundancy by construction. **Redundancy is therefore modelled (Zipf) and machine-generated paraphrases supply Tier 2's volume**, with natural and generated pairs reported separately (§4) |
| **Policy questions** | **Wording sampled from PQA where possible; grounding always authored** | ⚠️ **Corrected 2026-10-03.** An earlier version said PQA contains no policy questions at all. Measured, it contains thousands per leaf — e.g. 12,585 warranty questions in `unlocked_cell_phones` — such as *"What is the return policy?"* and *"Does the warranty remain valid in India?"* What does not exist is a **store policy document** to ground them, so their grounding is the authored corpus of §2. Their wording is real traffic; their answers are not. Because the policy lane's namespace is the policy document, one cached answer serves the same question about every product in a department |

- ⚠️ **The dataset's answers are NOT ground truth.** The evaluation defines the reference as `reference(q) = LLM_w(gold(q), q)` since ADR-022 and ADR-023 (2026-11-01): written by the pinned reference writer (`qwen3.5:4b`, temperature 0) from the question's **gold** documents, not from what the system retrieved. *(This card said `LLM(retrieve(q), q)`, generated by the full pipeline, until then.)* PQA's `answers` are **community answers** — subjective, sometimes wrong, sometimes contradicting each other within one record (median 1–2 per question, up to 56). They are used as *question* provenance only. An earlier draft of this card described the workload as coming "with reference answers", which was misleading and is corrected here.
- ✅ **The join risk is deleted, not reduced.** This bullet previously recorded an unverified ASIN-coverage risk across a near-decade gap between AmazonQA (2016, `asin`) and `Amazon-Reviews-2023` (`parent_asin`). PQA carries the question and the product content **in the same record**, so there is no join to measure and no coverage to verify.
- ⭐ **PQA supplies `B-within` traps naturally, and this matters for validity.** The same paraphrase clustering that yields strata A and C also surfaces same-product pairs that read as paraphrases and have **different answers** — *"Does printer work with windows 10?"* against *"Will this unit work with Windows 7?"*. These are the Tier-1 collision invariant `B-within` stratum and the support gate residual, occurring in real traffic. The standing limitation on the C1 result is that the measured residual is partly a property of how carefully the author split conditions; traps the author did not construct weaken that objection in a way an authored workload cannot. **Counted at item 3.4 (draft build, 2026-10-22):** the workload holds **272** B-within records. **10** are natural: 5 pairs of PQA questions about one product whose answers differ (`probe_kind: natural`; each is built against the other; the wording is Claude's rewrite that names the product, not the original text). **262** are constructed: 99 lookalikes (`spec-attribute`), 136 condition twins (120 `policy-condition`, 16 `condition-department`), 18 `policy-region` and 9 `policy-kind`. All 163 policy B-within records are built; of the 109 spec ones, 10 are natural. Natural traps are therefore **3.7 %** of B-within, so they weaken the objection above only a little, and the claim in this bullet's first sentence is much thinner than it reads. 27 more natural pairs have one answer; they are stratum A clusters, not traps.
- **Queries must be self-contained.** Real PQA questions are asked *on a product page* and are therefore elliptical — "does this fit?", "how long is the warranty?". `/ask` takes an optional `product_id` (`interfaces.md` §A, v0.8), but it is a stabiliser and not a cache key, and the cache sees the question text. So every product-level workload query must still name its product in the query text. Rewriting is required, and it is reported as a limitation rather than presented as raw real traffic.
- **The question pool (item 3.2, ADR-011).** The kept questions of the 152 products: **4,706** — 1,180 R2-answerable spec (field `r2_answerable`: a tag, not a label), 3,399 R2-unanswerable spec, 127 policy (92 warranty, 35 return). Read only through `iter_selection`. Per selected product (median, min – max): kept 23 – 36 by leaf (7 – 50), policy 0 – 1 (0 – 5), R2-answerable 6 – 8 (5 – 22), unanswerable 15 – 29 (1 – 44). Re-asks, lexical and pooled, `1 − clusters / questions`, exact only / exact or near-duplicate: phones unfiltered 3.1 % / 10.1 % (every product with ≥ 2 kept questions, first 100 each) against filtered 3.1 % / 11.6 % (the selected products); every leaf is in `data/pqa-selection.json`. Comparable with neither the embedding-based 5 – 14 per 100 above nor F21's per-product medians. ⚠️ The probe's tokenizer drops one-character tokens, so "Windows 7" and "Windows 8" share a token set: these value flips are counted apart and **must not be labelled stratum A**. Policy questions are scarce, "return key" is mis-tagged as policy, and there is no shipping tag: 3.4's policy wording needs more than this pool.
- **The built workload (item 3.4, ADR-013; draft build 2026-10-22; counts in the task trail's `evidence/build.md`).** **1,274 queries** in `data/workload-v1.json`, and the same records by split in `data/workload-v1-validation.json` (622) and `data/workload-v1-test.json` (652). All three are gitignored (they hold PQA text); the tracked `data/workload-manifest.json` holds hashes and counts only. **Strata:** A 761 · B-within 272 · C 150 · D 69 · B-cross 22. 94 queries are not answerable from the record. **Trap fraction** 0.2229 (validation 0.2074, test 0.2377); `name-swap-same` is not a trap. **Origin:** `pqa` 309 (a real question, rewritten to name its product; the 64 natural-pair queries are in it) · `pqa-template` 94 (wording from real questions, re-targeted: 72 policy queries and 22 name swaps) · `claude` 871. **Rewrite policy** (`rules.md` R3, R4): a rewrite replaces "this" or "it" with the product's short name and adds no fact; a paraphrase keeps every number, unit and model name; the 16 department-level laptops wordings name no product. ⚠️ **B-cross is small:** 22 records (12 `name-swap`, 10 `name-swap-same`), because 47 of the 74 name swaps were dropped when the partner's record could not answer the question, so intervals on it will be wide. ⚠️ **Not every trap can fire.** Only 182 of the 284 traps have a cosine of at least 0.85 with their partner, so the reachable fraction is 0.143 (validation 0.119, test 0.166), against the trap fraction 0.2229. None of the 22 B-cross probes reaches 0.85 (the highest is 0.804). 23 of the 99 lookalikes and 4 of the 10 natural traps do; all 154 policy condition and region twins do. The analysis reads results by the logged pair similarity in bins (`rules.md` A1); `evidence/partner-cosine.md` has the table. **Twins:** 136 records, validation 56 (28 pairs) and test 80 (40 pairs); the build's floor of 30 counts records. **`K` is not frozen here.** The run files are the two split files: `K` is 622 for validation and 652 for test (capacity `round(0.25 × K)` = 156 and 163). The whole file (1,274; 318) is the gate's input, not a run file: its popularity ranks restart at the split boundary, so a run on it would put only 17 %, 6.4 % and 1.6 % of its traffic on test records at skews 0.8, 1.1 and 1.4. The values are recorded at the freeze (item 3.6, §7).

## 4. Paraphrase stress set
- Natural paraphrase clusters mined from the Q&A data + machine-generated paraphrases of seed questions, built so exact-match fails and Tier-2 is genuinely exercised; also the redundancy driver for load tests (Zipf-distributed, **3 skew levels** — proposal §9.1).
- **Lookalike traps** are part of this set: near-identical question pairs that ground in *different* chunks. These are the cases RQ2 turns on, and one of them is the demo script .
- **Built at item 3.4 (draft build, 2026-10-22).** **546 clusters** and **99 lookalike traps** (`spec-attribute`: one for each product, on its first seed; 124 were written and 25 dropped, 17 of them by the blind check and the rest with their seed). Paraphrases: two for each answerable spec seed, one close and one far, and one close for each unanswerable seed; **555** paraphrase records in all, policy cells included. **The writer is Claude, never Qwen.** The id `claude-opus-5-5` in the task trail's `evidence/batches.md` and in the manifest is the importer's default, **not checked against the model that wrote each batch**, so treat it as nominal (the session's model setting can change; it was `claude-sonnet-5-5` during the 30-row read). `make workload-import MODEL=<id>` now records the real one. The prompt is the sheet that a script writes for each batch, plus `rules.md` (R3 – R8), which was committed before the first sheet was read: sha256 `f4035be73a5637c26e26bfd3604bb4bbd7aa2de4bb23d626ac015db9e9f92663`. Each row passed a mechanical check on import. Every written spec query was then labelled again, blind, without its seed, and a disagreement drops the query (`build.md` has the counts). A 30-row read of the built queries found 0 rows that break their rule, but **Claude did that read at the author's instruction, not the author**, so it is not an independent check (ADR-013). It did not include the 64 natural-pair queries, which are rewrites with Claude's mark, nor the 10 natural traps among them. The sheets show product and PQA text to Claude, so PQA text left this machine through the Claude session; ADR-013 records that flow.

## 5. Update-set catalog (RQ3)
Controlled spec/policy edits, **split by whether the edit changes the answer**. With blind purge as the only policy — the predictor that would have gated it was withdrawn — the split now serves a measurement purpose: it quantifies how often blind purge **over-invalidates** on answer-preserving edits — the precision cost the design accepts in exchange for guaranteed completeness (proposal §5 C2, RQ3, §9.3).

Schema (one row per edit):

| Field | Type | Notes |
| :--- | :--- | :--- |
| `edit_id` | string | e.g. `edit-007` |
| `doc_id` | string | target document (`interfaces.md` §C) |
| `chunk_id` | string | target chunk, `{doc_id}#chunk-{ordinal}` |
| `change_type` | enum | `substantive` (answer-changing) \| `cosmetic` (answer-preserving) |
| `before` | string | original chunk text |
| `after` | string | edited chunk text |
| `expected_effect` | string | which cached answers should go stale (substantive) or stay valid (cosmetic) |

**Built in item 4.4 (2026-10-29).**
- **File.** `data/update-set-v1.json`, a JSON array of rows with the seven fields above. It is **gitignored**, because the product `before` and `after` carry Amazon-PQA text. The tracked record is `data/update-set-manifest.json`: the file's sha256 (`df3ae7d4efd5…e247c2`) and the counts, no text. `make update-set-verify` checks the set offline against the `v1` chunk texts.
- **Counts.** 20 edits on 20 different chunks: 10 `substantive` and 10 `cosmetic`. In each half, 5 edits are on policy chunks and 5 on product chunks.
- **Which chunks.** Only chunks that the validation queries retrieve (the probe, `make update-set-probe`): every edited chunk is retrieved by questions from at least 5 clusters. So an edit has dependents to purge.
- **Drafting rules.** A `substantive` edit changes a fact an answer could state: a number, a window, a condition or a spec value. A `cosmetic` edit rewords the text and keeps every fact and every number; the validator checks that every number of `before` is still in `after`. `expected_effect` says which cached answers should go stale, or why none should.
- **The demo edit.** `edit-001` changes "30 days" to "14 days" in the first chunk of `policy-return-electronics`.
- **Review.** The author reviewed every label on 2026-10-29. The four product rewordings (a section label and one phrase each) were accepted as `cosmetic`.
- **Use.** An edit changes Redis only, through `rag.edit`; `data/v1/` is never written. Precision is counted per edit, not per entry: a dependent of a `substantive` edit counts as "needed" even when its answer does not use the changed fact. The runs that use the set record no statistic for the thesis (`citable: no`).

## 6. Judged evaluation set (Contribution 1)
Replaces the train/validation/test reuse-safety dataset of v0.1 — **nothing is trained** after the scope reduction, so the set exists only to score correctness.

- **Build:** for every cache hit produced by a configuration, the returned answer is judged against the full-pipeline reference by an **LLM judge different from the answer generator** (avoiding self-agreement bias), using the frozen prompt in the evaluation . Built at thesis W13–W14.
- **Deduplication:** verdicts are keyed by `sha256(query ‖ candidate_answer)` and cached across configurations — configs return identical answers for the same query constantly, and this is what keeps the judging bill affordable.
- **Validation:** **~100** pairs human-verified; judge–human agreement is reported as the false-hit metric's **noise floor**, which δ must clearly exceed (proposal §10; the false-hit budget).
- **No splits for the judged set, no leakage concern:** there is no training set to leak into. The *workload* is split, by whole units, into validation and test (item 3.4, §3): θ and τ are swept on validation and reported on test.
- `TODO(thesis W14): judged-pair count, judge model id, agreement number, measured judging wall-clock cost.`

---

## Schemas (frozen shapes)
The product record and the question pool are fixed by item 3.2, the policy document by item 3.3, and the QA pair by item 3.4.

```json
// product record — written by select_pqa.py (item 3.2) as data/v1-draft/products/{doc_id}.json.
//   doc_id = "product-{department}-{asin, lower case}"; the asin is checked [A-Z0-9]{10} first.
//   specs keys in this order, never sorted: "Feature n" for each non-empty bullet by its source slot,
//   then "Description", then "Brand". No leaf and no source_category: the leaf never reaches embedded text.
{ "doc_id": "product-phones-b07xyz1234", "title": "...", "category": "phones",
  "specs": { "Feature 1": "...", "Feature 3": "...", "Description": "...", "Brand": "..." } }

// question-pool line — data/v1-draft/question-pool.jsonl, sorted by (doc_id, line_no). `leaf` is here
//   only: the pool is never ingested. r2_answerable / r1_answerable / q_tokens / covered are null on policy.
//   `r2_answerable` is R2's pre-filter tag (precision 35 %), NOT a label: 3.4 labels again.
{ "doc_id": "...", "department": "phones", "leaf": "unlocked_cell_phones", "line_no": 1234,
  "question_id": "...", "question_text": "...", "question_type": "yes-no", "answer_aggregated": "yes",
  "answers": ["..."], "tag": "spec", "policy_kinds": [], "r2_answerable": true, "r1_answerable": true,
  "q_tokens": 3, "covered": 2 }

// policy document  — item 3.3, data/policies-v1/{doc_id}.json (TRACKED; 3.6 copies it into data/v1/).
//   Exactly these seven fields. `category` is the product<->policy join key, one of the four
//   departments, never null: v1 has no global policy. `policy_kind` is a pool tag ("return" |
//   "warranty"). `condition` is null or one {axis, value} of corpus_gate.CONDITION_AXES.
//   doc_id = "policy-{policy_kind}-{category}" + "-{value}" when a condition is set (checked).
//   `terms`: the main term first; "<n> day(s)|month(s)|year(s)", "$<n>", "not covered" or
//   "not accepted"; the only numbers the text may hold. Title and text are ASCII.
//   ⚠️ policy_kind, condition and terms are read offline only (G5, check_policies, 3.4). They never
//   reach chunk metadata, Redis or the gateway: a condition tag on the hit path is the rule term
//   Final_Proposal.md rejected. test_the_new_fields_never_reach_chunk_metadata pins it.
{ "doc_id": "policy-return-phones-opened", "title": "Return Policy - Phones, Opened",
  "category": "phones", "policy_kind": "return",
  "condition": { "axis": "packaging", "value": "opened" },
  "terms": ["14 days", "$45"], "text": "..." }

// QA pair  — item 3.4. data/workload-v1.json is an array of these, and the same records by split are in
//   workload-v1-validation.json and workload-v1-test.json. All three are gitignored (they hold PQA text) and
//   live outside data/v1/ on purpose (rag.ingest globs that folder). data/workload-manifest.json is tracked:
//   hashes and counts only. The values below are made up. qa_id is built from its inputs and embeds the asin,
//   so it never reaches a tracked file.
//   stratum: A | B-within | B-cross | C | D (section 2).   split: validation | test.
//   role: seed | paraphrase | natural | probe | d.         origin: pqa | pqa-template | claude.
//   probe_kind: null, or spec-attribute | natural | name-swap | name-swap-same | policy-condition |
//     policy-region | policy-kind | condition-department. Offline only: never sent to the gateway.
//   pair_of: the qa_id of the twin or partner a probe is built against, else null.
//   reference_answer is always "" in the file: the pipeline fills it at evaluation, NOT the source dataset (§3).
//   doc_ids is the intended source (G3 and the analysis read it), not a retrieval result.
//   product_id is set whenever a product is named; ask.js sends it whenever present. 16 records have none:
//     the department-level laptops wordings.
//   r2_answerable is the pool's R2 tag, for origin pqa; null otherwise.
//   nearest_foreign_cos / nearest_foreign_same_product: the highest cosine to a same-split query with other
//     doc_ids, and whether that query is about the same product.
{ "qa_id": "q-phones-b07xyz1234-s01-para-far",
  "question": "What size battery is in the Galaxy A10e?",
  "reference_answer": "",
  "doc_ids": ["product-phones-b07xyz1234"],
  "product_id": "product-phones-b07xyz1234",
  "stratum": "A", "probe_kind": null, "split": "validation",
  "cluster_id": "c-phones-b07xyz1234-s01", "split_unit": "u-phones-03", "pair_of": null,
  "role": "paraphrase", "origin": "claude",
  "answerable": true, "r2_answerable": true,
  "nearest_foreign_cos": 0.81, "nearest_foreign_same_product": true, "popularity_rank": 412 }
```

## 7. Corpus sensitivity gate ⚠️ — run **before** the W8 freeze

C1 can only produce a signal where queries are **similar but ground differently**. The reduced corpus risks removing the phenomenon it studies: if every policy question retrieves the same few chunks, overlap ≈ 1 everywhere and the rule can never change a decision. This gate catches that *before* the snapshot is hashed, when the corpus can still be fixed.

**Applies to `v1` and `v2`** — `dev-v0` is not gated, because nothing is measured on it. The `v2` result is in §8.

**Procedure (~30 lines, W8):** embed all workload queries with the frozen embedding model; compute pairwise similarity; retrieve top-k for each; then count pairs satisfying **`sim ≥ 0.85` AND `J ≤ 0.2`**.

> **Implemented and runnable (2026-09-06):** `experiments/scripts/corpus_gate.py`, via `make gate-corpus`.
> It computes every statistic listed below and **refuses to print a snapshot hash unless all five
> criteria pass**, so "frozen" cannot happen by accident.
> **One exception (ADR-014, 2026-10-23):** `--accept-failed G1`, only for `v1` and only for the pinned snapshot, lets a run in which G1 is the
> only failed criterion print the digest as "FREEZE WITH A RECORDED FAILURE" and exit 3. `passed` stays false, and the freeze record
> lists the failure under `known_failures`. Without the flag the gate behaves as above.
> ⚠️ **G5 is implemented as a lexical scan** (item 3.3, `c9a93f6`; this closes the code half of item
> 3.5): `corpus_gate.check_g5` fails any policy document that names a condition value it does not
> declare, over the word list `CONDITION_AXES` (axes `packaging`, `grade`, `region` and `kind`).
> It sees only listed words ("if the seal is broken" passes), so **the author's read of every policy
> document is the other half of G5**, and a passing gate run proves G5 only together with that read.
> While the policy documents are written, before a workload exists, `make policy-check` runs G5 on
> `data/policies-v1/`.
>
> **The workload file must live OUTSIDE `data/{version}/`** — `rag.ingest` globs that directory and
> asserts `doc_id == filename`, so a workload dropped in it breaks ingestion. Convention:
> `data/workload-{version}.json`, passed as `make gate-corpus WORKLOAD=…`.
>
> **Two stages, which resolves an apparent contradiction in the outcome table below.** A failure is
> said to mean *"do not proceed to ingestion"*, yet G1/G2 are defined over `retrieve(q)` and so need
> an ingested index. They split by what they need: **G3, G4 and G5 are structural** — corpus files and
> the workload file only, and `make gate-corpus STRUCTURAL=1` runs them alone, which is the loop to
> run while authoring. **G1 and G2 need the frozen retrieval path.** Stage 1 failing aborts before
> stage 2, so a mis-slugged corpus is never embedded.
>
> **G3's normalization is a second implementation of a Go function** and the Go one is what actually
> runs on the hit path. A looser mirror lets the gate pass a corpus that collides in production; a
> tighter one rejects a corpus Tier 1 would have handled — both silent. The two are pinned to shared
> golden vectors in `contracts/normalize/cases.json`, asserted from both languages.
>
> **Shakedown against `dev-v0` (2026-09-06, not a gate result — `dev-v0` is not gated).**
> 24 questions, 44 documents: G3 and G4 pass; **G1 = 0 pairs** and **G2 = 0 B-within**. Across the
> 16 high-similarity pairs the mean Jaccard is **0.68** and *no pair at all* falls below the 0.2
> ceiling — the lowest occupied histogram bucket is 0.2–0.3. This is `v1` corpus requirement 3 measured
> rather than predicted: 44 documents ingesting to 44 chunks gives every question a near-identical
> retrieval set, so the corpus cannot express the phenomenon C1 studies. It is the concrete target
> `v1` has to clear.

> **Changed for the workload of item 3.4 (2026-10-22, ADR-013). All four are implemented in `corpus_gate.py`.**
> - **Two more structural checks in stage 1:** `W`, the workload shape (every record has a stratum, a split and a cluster, and no two queries share a Tier-1 form), and `S`, the split files (found by name beside the whole file, and re-derived from it).
> - **G1 counts pairs inside a split, and G2 must hold inside each split.** A pair across the two splits is reported apart. This is stricter than the table below.
> - **Stage 2 retrieves scoped by `product_id`, as a run does.** The unscoped retrieval is reported beside it and never gated on.
> - **The snapshot digest covers three workload files:** the whole file and its two split files. The gate prints `K` and `round(0.25 × K)` for each.
> - **Structural run on the draft build (2026-10-22, not the freeze):** G3, G4, G5, `W` and `S` all pass over 164 documents and 1,274 records (G3: 0 colliding groups, 0 benign duplicate groups). G1 and G2 need the ingested index and belong to item 3.6.
> - **Cross-split near-duplicates (U9, counted 2026-10-22):** 74 pairs of policy-cell queries and 8 pairs with a D query sit on one policy document in different splits at cosine ≥ 0.85. The policy unit keeps one cell in one split, not the different shapes of one document, and not D, which sits in a product unit (`evidence/partner-cosine.md`).

> ⚠️ **Which overlap — the gate's is not the rule's.** The rule's overlap is `|A ∩ B| / |B|`, between a query's retrieval and a *cached entry's* provenance — **asymmetric, and therefore not well-defined for a query–query pair**, which is what this gate counts. The gate uses symmetric Jaccard `J(A,B) = |A ∩ B| / |A ∪ B|` over the two top-k retrieval sets. It orders pairs like `|A ∩ B| / k` only when the two sets have equal size; scoped sets can be smaller than `top_k` (a product has about 3 chunks), so in general it does not (corrected 2026-10-23, item 3.6 review M8). One statement is exact: `J ≤ 0.2` holds exactly when `6·s ≤ a + b` (s shared chunks, a and b the set sizes), and with `a, b ≤ 5` that admits **at most one shared chunk**. The gate statistic is a **corpus property**, never the rule's operating metric, and the two are reported separately so they cannot be conflated.

**Five criteria, all of which must pass before the snapshot is hashed.**

| # | Criterion | On failure |
| :---: | :--- | :--- |
| **G1** | High-similarity / low-overlap pairs **≥ ~50** | **Fix the corpus, not the rule** — add categories, differentiate policy windows per category, re-run |
| **G2** | **`B-within` > 0** | Rebuild. A corpus of only cross-product traps is defeated by a one-line change to the cache key, and C1 would be redundant by construction |
| **G3** | **Zero Tier-1 collisions** | Disambiguate the offending query text. Do not proceed to ingestion |
| **G4** | **Every `doc_id` begins with `policy-` or `product-`** (the doc-id kind prefix, `interfaces.md` §C v0.6) | Re-slug the offending documents before ingestion |
| **G5** | **No two opposing conditions of the same kind share a `doc_id`** (amended 2026-09-21 to document granularity) | Author the conditions into separate documents. Do not proceed to ingestion — this is unfixable after the freeze |

**G2 — the within/cross split.** Every pair counted by G1 is additionally labelled `B-within` (same product, different grounding) or `B-cross` (different product). The gate reports both counts. **No numeric floor above zero is set**: there is no evidence yet from which to derive one, and an invented threshold is less defensible than a stated gap. The first gate run on `v1` supplies the number, and it is recorded below as a frozen corpus statistic.

**G4 — the doc-id kind prefix.** The reuse rule reads a question's lane from the *prefix* of the documents its retrieval returned, so the prefix is the only place a document's kind is recorded. A corpus that omits it does not fail loudly: every question classifies into the spec lane, the lane machinery reports plausible values throughout, and the mixed lane never fires — a null result produced by the corpus rather than by the rule. It is a one-line check over the ingested doc-ids and runs alongside G1. Ingestion enforces the same rule (`rag/src/rag/ingest.py:record_kind()`), so G4 is a check that ingestion was actually the path taken.

**G5 — condition-splitting, at DOCUMENT granularity.** `v1` corpus requirement 3 asks for policy documents long enough to yield at least three chunks, so that **containment has a gradient to sweep**. G5 asks something different and independent: that **opposing conditions do not share a `doc_id`**.

⚠️ **The granularity was wrong when first written, and the correction matters.** Condition-splitting originally required one *chunk* per condition. `reuse.Namespace` takes its policy component from the `doc_id` of the rank-1 policy chunk, and `reuse/lane.go`'s `docID()` deliberately strips `#chunk-{ordinal}` so that re-chunking cannot silently repartition the cache. An intra-document split is therefore **invisible to the namespace**. Worse, where retrieval returns both chunks — the expected case, since the embedding carries almost no weight on a negation — all four conjuncts of the reuse rule go blind at once: similarity cannot separate two near-identical questions, the namespace is the same document, containment is 1.0 over the same chunk set, and the support gate sees the text of *both* conditions in the concatenated evidence. **At document granularity the namespace conjunct separates them**, using machinery that already exists.

The check is structural — it reads the corpus files, needs no ingested index, and runs in stage 1 alongside G3 and G4. It does **not** eliminate the residual: it still depends on retrieval ranking the correct condition document first. The difference is categorical rather than probabilistic — under a chunk-level split the pair *cannot* be separated by any conjunct; under a document-level split it *can* be, and the rate at which it actually is is what **RQ2a** measures on the `B-within` stratum built to contain it.

**G3 — the Tier-1 collision check.** Tier 1 is a bare hash lookup that runs **no reuse rule** (`interfaces.md` §D), so a collision is unguarded and silent. Procedure: group all workload queries by `normalize(q)` using the key-normalisation function function, and fail any group whose members disagree on `doc_ids` or `reference_answer`. Note that stripping punctuation collapses `Model A-1` and `Model A1`. The check is ~30 lines and runs alongside G1.

| Outcome | Action |
| :--- | :--- |
| G1 ∧ G2 ∧ G3 ∧ G4 ∧ G5 all pass | Freeze and hash the corpus. Record the statistics below |
| Any criterion fails | Fix the corpus, re-run all five. Do not proceed to ingestion |

**Status of `v1` at the freeze (2026-10-23, item 3.6; ADR-014 and ADR-015).** `v1` is frozen with **G1 recorded as FAILED**: 21 pairs inside a split (validation 13, test 8) against a floor of 50. G2, G3, G4, G5, `W` and `S` pass. This is **not a pass**: the gate reports `passed: false`, and `data/v1-freeze.json` lists the failure under `known_failures`. The proposal pre-registered this case (`Final_Proposal.md:497`: reported as a corpus finding that bounds C1's applicability, not engineered around). The standing instruction in the table above ("fix the corpus, not the rule") was not followed for G1: lengthening the policy documents was declined after the count was seen, and the reasons are in ADR-014. Two gate runs from fresh ingests agree on every count and every digest, and the first run (taken before the allowance existed) agrees with them.

**Recorded as frozen corpus statistics** (they are also what make a null C1 interpretable rather than merely disappointing — proposal §5 C1 fallback). Every one of them is printed by `make gate-corpus`, and `REPORT=<path>` additionally writes them as JSON so the freeze record is machine-readable rather than transcribed by hand:

> ⚠️ **Measured on the pre-ADR-020 retrieval.** G1, G2 and the source-overlap distribution below are the freeze's
> record (`data/v1-freeze.json`, not rewritten). **Re-measured on 2026-10-31 on the ADR-020 + ADR-021 retrieval**
> (`make gate-corpus`, pressure 1; ADR-021): G1 **26** pairs (validation 17, test 9), still FAILED against 50;
> G2 B-within 7 (validation) and 4 (test), B-cross 10 and 5; source overlap mean 0.835, variance 0.0713. Cite
> these for the current retrieval. The digests, `K`, the capacity and the per-stratum counts do not change.

- **G1 (FAILED, recorded; ADR-014):** **21** pairs with `sim ≥ 0.85` and `J ≤ 0.2` inside a split (validation 13, test 8), floor 50; 18 more across the splits (not gated). 1,342 pairs reach cosine 0.85 in all, and 39 of them have `J ≤ 0.2`. Who made the 21 (built target, paraphrase of one cluster, or two products): validation 1 + 2 + 10, test 2 + 4 + 2. **Reachable traps** (a probe whose `pair_of` partner is at cosine ≥ 0.85; reported, not gated; no sample size): as records 74 of 129 in validation, 108 of 155 in test, 182 of 284; as unique pairs 45 of 99, 67 of 112, 112 of 211.
- **G2 (passes, thinly):** B-within 3 in each split; B-cross 10 in validation and 5 in test; ratio 0.30 and 0.60; unlabelled 0. Validation: 1 built trap + 2 paraphrase pairs. Test: 2 built traps + 1 pair that is neither. S5 (G2 met by paraphrases only) was not raised. Unscoped retrieval, for comparison only: validation G1 = 2 (B-within 2), test G1 = 12 (B-within 9).
- **G3 (passes):** 0 Tier-1 collision groups, 0 benign duplicate groups.
- **G5, item 3.3 (2026-10-21, `make policy-check` on the 12 documents; re-run at the freeze):** before splitting, **4** families would hold an opposing pair under one `doc_id` (phones returns, laptops returns, furniture returns, phones warranty; the laptops region pair was dropped, not split); after, **0** documents name an undeclared condition. The author's read of every document is the other half of G5. **At the freeze (2026-10-23):** 4 families split, 0 of 12 policy documents name an undeclared condition. G4: 164 of 164 documents carry a kind prefix.
- **Source-overlap across all 1,342 high-similarity pairs (scoped):** mean 0.797, variance 0.0769. Counts by `J`: 0.0–0.1: 27 · 0.1–0.2: 9 · 0.2–0.3: 56 · 0.3–0.4: 16 · 0.4–0.5: 136 · 0.5–0.6: 76 · 0.6–0.7: 186 · 0.7–0.8: 16 · 0.8–0.9: 12 · 0.9–1.0: 808 (a `J` of exactly 0.2 sits in the 0.2–0.3 row). Most similar pairs retrieve almost the same evidence, which is why G1 is thin.
- **Per-stratum counts and trap fraction.** Validation: A 371, B-within 124, B-cross 11, C 83, D 33; trap fraction 0.207. Test: A 390, B-within 148, B-cross 11, C 67, D 36; trap fraction 0.238. Whole file: 0.223 (the trap fraction counts probes other than `name-swap-same`; the reachable fraction is lower, 0.143).
- **`K` and cache capacity (frozen 2026-10-23):** validation `K` = 622 → capacity **156**; test `K` = 652 → capacity **163**; the whole file's `K` = 1,274 (capacity 318) is a gate figure, not a run's. ⚠️ **Cache capacity derives from this**: `cache_capacity = round(0.25 × K)` of the file the run uses. Record `K` and the derived capacity for each file here and in every run manifest.
- **The freeze record** is `data/v1-freeze.json` (tracked; digests, counts and statistics only). Snapshot digest `a5708fefa62cec0aef5505e9e5242bc04bf351fd02a2efb5da54a98f211bb2e4` over 167 files (164 corpus files and 3 workload files); chunk digest `6eea223881617d5d3d98c116d338d1c3f90292a9cc0e669a884ad1c8c91b9bb3` over 539 chunks; stored-vector digest `1eb483043ac055d1b418177a57cc3104ecedbfac61fe7790a104aa1a6b7e23a4`; embedding model `nomic-embed-text` digest `0a109f422b47e3a30ba2b10eca18548e944e8a23073ee3f3e947efcf3c45e59f`, Ollama 0.33.2; retrieval FLAT / COSINE / 768 / `top_k` 5; splitter 256 / 40. `make corpus-verify` and `make corpus-index-check` check them.

## 8. `v2` — the second corpus (item 6.0b, ADR-035)

`v2` holds `v1`'s files unchanged and adds five departments. It is the corpus and workload of every later run. `v1` stays frozen, and no `v2` number pools with a `v1` number. This section lists what `v2` adds or changes; anything it does not mention is as in `v1`. It holds counts and hashes only: no Amazon-PQA text.

| | `v1` | `v2` |
| :--- | ---: | ---: |
| Departments | 4 | 9 |
| Products | 152 | 277 |
| Policy documents | 12 | 25 |
| Corpus files | 164 | 302 |
| Chunks | 539 | 997 |
| Workload queries | 1,274 | 2,759 |
| `K` → capacity, validation | 622 → 156 | 1,385 → 346 |
| `K` → capacity, test | 652 → 163 | 1,374 → 344 |
| Snapshot digest | `a5708fef…` | `2d4cfd60…` |

### Sources (the `v2` table)

The five new departments draw on nine more Amazon-PQA leaf files, fetched on 2026-11-15 by `make pqa-fetch DATASET_VERSION=v2` (the same fetcher, with resume and byte ranges). Each size equals the bucket's Content-Length. Each file is pinned by size and sha256 in `build_pqa.V2_NEW_LEAVES`, and its parse counts come from a separate counting script, so the builder's Stop 3 compares two implementations. `v1`'s six leaves are the table in §1, unchanged. The licence posture and the citation (Rozen et al., NAACL-HLT 2021) are the same as in §1.

| Leaf | Department | Bytes | sha256 | Records | Products |
| :--- | :--- | ---: | :--- | ---: | ---: |
| `slr_camera_lenses` | cameras | 88,400,141 | `aa1edd383c9c59c275e99fe71039db839380defc1132ef6e62240cd5974efce6` | 60,590 | 2,734 |
| `sports_&_action_video_cameras` | cameras | 144,038,367 | `76450d29e05732eba21183850e4c85778c3e0c5a89807916f2edc41170ba4483` | 63,094 | 2,536 |
| `mattresses` | mattresses | 152,793,447 | `9959b58046529bfcbfa05076f735f474409a5dc34b754914cccf4b3731c80fdf` | 81,087 | 6,567 |
| `bed_frames` | mattresses | 77,113,272 | `e584dd1f564fe5a9c24e0e05c3a612cf363658103081aae44a90421a55b39e6d` | 50,557 | 4,669 |
| `consoles` | gaming | 77,977,101 | `7a5e6135aadf5a27d59ae87f5dc96fdb9fac56889370f71afc3c16411b4fa8f9` | 60,727 | 1,402 |
| `games` | gaming | 241,697,772 | `9e6469f3ff5850925f811a5fe42c8d27955abe00c948c3d7d05fcda7e9ac1d97` | 190,362 | 25,093 |
| `tablets` | tablets | 367,319,312 | `7c4d052d12e6acdbd260bbbf0ead3a7ac2fdaa76815ac509c113209edf1677ce` | 245,542 | 6,840 |
| `monitors` | monitors | 281,321,641 | `43cb2ddce8abe6a09f1e73474b5db12f3fa629effc1baaa7abd9d0032268ba9a` | 170,528 | 6,246 |
| `video_projectors` | monitors | 243,675,719 | `4822926966308448ffe81dcb60ef7a8f585d0c43b8c37d381c111911d7eb03a0` | 106,685 | 4,633 |

Four records were skipped in all (`games` 1, `tablets` 2, `monitors` 1). The pins are in `data/pqa-manifest-v2.json` (sha256 `117e9045…`), which holds all 15 leaves; its six `v1` entries equal `v1`'s byte for byte.

### Departments and the draw

- **The nine candidates** were listed in a fixed order before any probe: wearables, cameras, mattresses, printers, gaming, apparel, tablets, home-security, monitors. A department passes when its leaves hold at least 25 products that ADR-011's rule (unchanged) calls eligible, **and** a primary source exists for both its return term and its warranty term. Five passed (below).
  - `printers` failed the first test: 18 eligible.
  - `wearables`, `apparel` and `home-security` passed it and failed the second: their makers publish no warranty page.
  - The candidates ran out, so `v2` has **9 departments, not the 10 planned** (the author, 2026-11-15).
- **The draw** is ADR-011's. The four `v1` departments keep their 38 products each, drawn as before (seed `v1-item-3.2:`). Each new department has 25 products, ranked by `sha256("v2-item-6.0b:" + asin)`: 13 from its first leaf and 12 from its second (tablets: 25 from its one leaf). No leaf was short, so no fallback was used. The selection record is `data/pqa-selection-v2.json` (sha256 `a83c1726…`). The question pool of the 277 products has 8,662 questions (`v1`: 4,706).

| Department | Leaf | Eligible | Drawn |
| :--- | :--- | ---: | ---: |
| cameras | `slr_camera_lenses` | 28 | 13 |
| cameras | `sports_&_action_video_cameras` | 18 | 12 |
| mattresses | `mattresses` | 18 | 13 |
| mattresses | `bed_frames` | 18 | 12 |
| gaming | `consoles` | 40 | 13 |
| gaming | `games` | 241 | 12 |
| tablets | `tablets` | 60 | 25 |
| monitors | `monitors` | 77 | 13 |
| monitors | `video_projectors` | 29 | 12 |

- ⚠️ **Breadth.** Seven of the nine departments are consumer electronics (all but furniture and mattresses), and four of them (cameras, gaming, tablets, monitors) share one return term, 15 days (Best Buy). The author accepted this (2026-11-15): the policy namespace is the policy document, so a shared term makes no cross-department hit, and changing a retailer after the terms were seen would choose a source for its number.
- ⚠️ **The `monitors` leaf mixes computer monitors and baby monitors** (8 and 5 of the 13 drawn). ADR-011's rule does not see the difference.

### Policy corpus (`v2`)

`data/policies-v2/` (tracked) holds `v1`'s 12 documents byte for byte and 13 new ones: 5 returns and 8 warranties, 572 to 710 words and 4 chunks each. They are written by `v1`'s rules W1–W9 from a term table only (`docs/work/2026-11-15-corpus-v2/evidence/terms-v2.md`: the URL, the fetch date and the stating line of each term). The schema and the condition axes are as in §2.

| `doc_id` | `condition` | `terms` | Source |
| :--- | :--- | :--- | :--- |
| `policy-return-cameras` | — | 15 days | Best Buy |
| `policy-return-gaming` | — | 15 days | Best Buy |
| `policy-return-tablets` | — | 15 days | Best Buy |
| `policy-return-monitors` | — | 15 days | Best Buy |
| `policy-return-mattresses` | — | 90 days | Target |
| `policy-warranty-cameras` | — | 1 year | Vivitar |
| `policy-warranty-tablets` | — | 1 year | Microsoft |
| `policy-warranty-mattresses-domestic` | region = domestic | 10 years | Zoma |
| `policy-warranty-mattresses-international` | region = international | not covered | Zoma |
| `policy-warranty-gaming-domestic` | region = domestic | 12 months | Nintendo |
| `policy-warranty-gaming-international` | region = international | not covered | Nintendo |
| `policy-warranty-monitors-domestic` | region = domestic | 1 year | Acer ⚠️ |
| `policy-warranty-monitors-international` | region = international | not covered | Acer ⚠️ |

- **Which are split.** Three new warranty families split by `region`: mattresses, gaming and monitors. Seven families are split in all (`v1`'s four and these three). No new return document is split: Best Buy's 15 % fee is not a `terms` form, and Target's "may be denied" is not a concrete term. Tablets and cameras have no region split (Microsoft and Vivitar state no concrete opposing term).
- **The source rule** is `v1`'s: one retailer a department for returns (Best Buy for electronics, Target otherwise), and for warranty the maker most common among the department's 25 products. ⚠️ **One source is weak and flagged:** Acer's agreement is a file whose name dates it to 2014, and it covers Acer products in general, not monitors by name.
- **The region pairs are not minimal pairs**, as `v1`'s phones pair is not: a "not covered" document cannot keep its sibling's claim text, so W5 is read as `v1` read it for this axis.
- **The read.** A fresh Claude agent, with no build context, read the 13 documents against W1–W9 and the term table (`evidence/policy-read.md`): 22 finding lines. 3 were fixed (two in the mattresses return, one in the monitors international warranty). The rest were answered, because a `v1` document says the same. ⚠️ **It is not an independent check** (the same model family wrote the documents), and **the author did not read the new documents** (the author's decision, 2026-11-15). For `v1` the author read and approved all 12.
- **G5:** 7 families split, and 0 of 25 documents name an undeclared condition. The author's read, the other half of G5 (§7), is a Claude read for the 13 new documents.

### Workload (`v2`)

`data/workload-v2.json` (2,759 queries), `data/workload-v2-validation.json` (1,385) and `data/workload-v2-test.json` (1,374) are gitignored, as `v1`'s are. The tracked `data/workload-v2-manifest.json` (sha256 `247c4d03…`) holds hashes and counts only.

- **Rules.** `docs/work/2026-11-15-corpus-v2/rules-v2.md` is `v1`'s `rules.md` word for word, then four rules, committed at `79fcfe4` before the first sheet was read (sha256 `25856477…`).
  - **R10 (v2):** each of the 16 department-level laptops wordings names one laptops product, chosen by hash. The two sides of a pair share one product. Every `v2` query has a `product_id`.
  - **R11:** a policy cell's wording is a real PQA question when one fits, and Claude writes it only when none does.
  - **R12:** a new department's name swap goes to the same-leaf partner with the best title cosine whose record answers with a different value.
  - **R13:** three far paraphrases for each seed (`v1`: one), and two D questions for each eligible new product (`v1`: one for every other product).
- **Contents.** 2,759 queries: `v1`'s 1,274 and 1,485 new. Every `v1` query keeps its split, `doc_ids`, `cluster_id`, `stratum` and `pair_of`, and its question and `product_id` except the 16 of R10 (v2) (`evidence/v1-fields-diff.txt`). Origin: `pqa` 586 · `pqa-template` 190 · `claude` 1,983.
- **Strata.** Validation: A 828 · B-within 212 · C 166 · D 153 · B-cross 26. Test: A 831 · B-within 221 · C 151 · D 142 · B-cross 29. The floors A 400, B-within 150, C 100 and D 60 pass in both. 218 queries are not answerable from the record (validation 88, test 130). Trap fraction 0.1733 (validation 0.1675, test 0.1790). Twins: 136 records (validation 56, test 80).
- **The split.** Every unit that holds a `v1` query takes its split from `data/workload-v1.json`. New units go through the rule. ⚠️ **The unit merge** (a deviation from R12's text, ADR-035): for the new departments, the unit of each new name-swap probe and the unit of its seed are one unit before the split, so no pair crosses the split. `v1` units never merge.
- **Written by Claude, as in `v1`** (recorded as `claude-opus-5-5`), in three rounds: `label` 1,695 tasks, `write` 1,446, `check` 1,761. The `check` round relabels every written spec query without its seed, and a disagreement drops the query. ⚠️ **It is the same model family, so it is not an independent labeller, and it was not fully blind** (a swap line shows the first product's seed answer, as in `v1`). The writer's judgment calls and the rulings on them are in `evidence/writer-calls.md`.
- **The read of 60.** A fresh Claude agent marked 60 rows (7 from each of the first six departments in hash order, 6 from the other three): 4 break their rule and 1 is not a shopper's question (`evidence/read-60.md`). ⚠️ **It is not an independent check.** Three far paraphrases were dropped after the split, which deviates from `rules-v2.md` §13 ("written again": the import cannot overwrite). The fourth, a `v1` lookalike, is kept. 3 of the 12 far-kind rows in the sample break: an estimate for the rest, not a fixed rate.
- ⚠️ **Three floors are missed, and accepted as measured, not tuned** (the author, 2026-11-16):
  - B-cross is 26 (validation) and 29 (test) against 50 (`v1`: 11 and 11).
  - 1 B-cross probe in each split is at cosine ≥ 0.85 with its partner. The floor was min(20, the corpus maximum), and the corpus maximum by title cosine is 4.
  - The real-wording share of the policy A and C queries is 87 of 336, 0.259 (Wilson 95 % [0.215, 0.308]), against `v1`'s 57 of 171, 0.333 ([0.267, 0.407]). The intervals overlap.
  The cause is in ADR-035 and `design.md` §4: more swaps give the same answer, fewer candidates are usable, and a name swap moves a short question's vector a lot (median cosine 0.76 in validation, 0.79 in test).
- **Not every trap can fire.** Reachable traps (a probe at cosine ≥ 0.85 with its partner): 124 of 232 records in validation and 146 of 246 in test. 12 of the 33 new B-cross probes are near-copies of one of their partner's own queries.
- **Dynamic questions** (price, stock, carrier) are dropped, as in `v1`. Four D-question products state another return or warranty term in their own record; by R8 the answer is the policy document's term. Accepted, as in `v1`.
- ⚠️ **PQA text went to Anthropic** through the Claude session, in the sheets, as in `v1` (ADR-013). The volume grew by about 1,700 queries. Nothing derived is tracked.

### The gate and the freeze (`v2`)

`make gate-corpus` ran twice, each from a fresh ingest, on commit `8cc631b` with a clean tree. The two reports agree on every count and digest; only the stage-2 time differs (246.4 s and 248.7 s). Each run had 113 memory readings, none off green. All five criteria pass (`evidence/gate-compare.txt`):

- **G1 passes:** 69 pairs with `sim ≥ 0.85` and `J ≤ 0.2` inside a split (validation 40, test 29), floor 50, with no allowance. 26 more pairs sit across the splits (not gated). `v1`'s G1 failure (§7) stays `v1`'s finding.
- **G2 passes in both splits:** B-within pairs 11 (validation) and 5 (test); B-cross pairs 29 and 24. These are the gate's pair counts, not the stratum counts above.
- **G3:** 0 colliding groups over 2,759 distinct (normalised query, `product_id`) partitions. **G4:** 302 of 302 documents carry a kind prefix. **G5:** above. **W** and **S** pass.
- **Overlap.** 3,526 pairs reach cosine 0.85; their mean `J` is 0.887 (variance 0.0556). `known_failures` is empty.
- **The freeze record** is `data/v2-freeze.json` (tracked; digests, counts and statistics only), frozen 2026-11-16. Snapshot digest `2d4cfd604a14ab89e347b8a9510874a546bbe1dde22dfe72f13991316e6fdbf0` over 305 files (302 corpus files and three workload files); chunk digest `1f57f6485f79c52888d662ead94119ba5f36c307e4f1d84485be9c5a1c17b12b` over 997 chunks; stored-vector digest `369b7a29f60925630f7302e1ff30db12e21422b080407e5d92b2abb27f261b91`; probe-flags sha256 `f9fc195e156831c2b3878f04d7d5dc5e47d8daa592bc62ba9cdd98f58c6612f7`. The embedding model, retrieval and splitter are `v1`'s (`nomic-embed-text` digest `0a109f42…e59f`, Ollama 0.33.2, FLAT / COSINE / 768 / `top_k` 5, 256 / 40). `make corpus-verify DATASET_VERSION=v2` and `make corpus-index-check` check them.
- **`K` and capacity** (`round(0.25 × K)`, from the run file a run draws from): validation 1,385 → **346**; test 1,374 → **344**; the whole file's 2,759 → 690 is a gate figure, not a run's.
- **Carried measurements** (counts; `evidence/probe-checks-v2.md`): evidence spans located 1,678, of which 197 lie over more than one chunk. The probe flags (U12 (b)) cover 488 probes: 124 share a chunk with their partner, 132 are disjoint and 232 have no span by design (policy cells). They come from trail copies of `v1`'s two tools with `--dataset v1|v2`; with `--dataset v1` the copies reproduce `v1`'s spans byte for byte and its flag file's sha256 `0e6745e3…`.

### What else changes

- **Paths.** `data/v2/` and `data/v2-draft/` are gitignored (they hold PQA text). `data/policies-v2/`, `data/pqa-manifest-v2.json`, `data/pqa-selection-v2.json`, `data/workload-v2-manifest.json` and `data/v2-freeze.json` are tracked.
- **References.** The pinned writer is unchanged. The `v2` validation set has 1,385 references; 606 are `v1`'s answer files copied byte for byte (same `qa_id`, question, `product_id` and gold documents; `evidence/reuse.txt`). The test set is written by plan step 7.2.
- **The noise floor** (ADR-026) was measured on `v1` cost-run hits. Using it on `v2` assumes the judge errs at the same rates on the new departments. This is assumed, not measured.
- **The update set** (§5) keeps its 20 edits, on `v1` chunks that exist unchanged in `v2`. `make update-set-probe` runs again on `v2` (ADR-035 holds the result).
- **The schema** of the QA pair is as in Schemas, except that no `v2` record lacks a `product_id` (the "16 records have none" there is `v1`).

## Ethics / PII
Public, non-personal data only. No user accounts, no personalization (proposal §6.3) — answers that vary by locale/membership are treated as dynamic and bypass the cache, so no personal data enters the corpus or cache. The phones warranty's region condition (item 3.3) is a fixed term of the policy — where warranty service is asked for, for a phone bought from the store — not an answer that varies with who asks, so it is cached like any other policy answer.
