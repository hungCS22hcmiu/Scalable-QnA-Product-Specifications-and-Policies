# Pre-registration record

**This file is append-only.** Every entry is dated. An entry is never edited, reordered or deleted after it is
written. A mistake is corrected by a new entry that cites the old one and says what changed. The reason: a value that is
fixed before the data exists cannot be tuned to the data, and this file is the proof of the order.

**Entries.** Each entry has a heading `## Entry N — <date> — <title>`, numbered in the order they are written, and
holds values (a model, a digest, a hash, a rule) that can be checked against a file. Prose that argues a choice belongs
in `decisions.md`, in the ADR the entry cites.

**Who reads it.** `make judge` and `make judge-sanity` refuse to run unless this file contains the sha256 of
`experiments/judge/judge-v1.json`. So Entry 1 must stay as it is, and a changed judge needs a new entry first.

**Where the rest lives.** The rules that count each metric are `contracts/metrics.md`. The key and the file layouts
are `contracts/interfaces.md` §H and §I. The reasons are ADR-022.

---

## Entry 1 — 2026-11-01 — the frozen judge, the verdict key, the reference definition, the counting rules

Written before the judge's first verdict. Item 5.1 of `super-plan.md`; trail `docs/work/2026-10-30-judge-harness/`;
decision record ADR-022. Every value below was read from the file named beside it.

| Item | Value | Read from |
| :--- | :--- | :--- |
| Judge model | `gemma3:4b-it-q4_K_M` | `experiments/judge/judge-v1.json` |
| Judge model digest | `a2af6cc3eb7fa8be8504abaf9b04e88f17a119ec3f04a3addf55f92841195f5a` | `judge-v1.json`; the live `/api/tags` agrees (checked 2026-11-01) |
| Prompt version | `prompt-v1` | `experiments/judge/prompt-v1.txt` |
| Prompt sha256 | `5e827704cdcbabaab800173b3588dc2a266c0c17559600502ea96b0615d3e57a` | `judge-v1.json`; `shasum -a 256 prompt-v1.txt` agrees |
| Judge options | `temperature` 0 · `seed` 20261031 · `num_ctx` 4096 · `num_predict` 8 | `judge-v1.json` |
| Thinking | `think: false` is sent only to a model whose `/api/show` lists `thinking`. gemma3 does not list it, so none is sent | ADR-022 |
| Judge record | version `judge-v1`; sha256 **`1beb1fbd864f919994e9588852cbbaf8f6448b5ede16f547471a022150594d11`** | `shasum -a 256 experiments/judge/judge-v1.json` |
| Reply parse | The reply, white space trimmed at both ends, must equal `CORRECT` or `INCORRECT`. Anything else is `UNPARSED`, with the raw reply stored. No case folding, no substring search, no stripping of a full stop | `interfaces.md` §I |
| Verdict key | `vk1`: `sha256( "vk1:" + ns(query_raw) + ns(product_id) + ns(answer_sha256) )`, with `ns(s)` = the UTF-8 byte length in decimal, `:`, the bytes, `,`. Pinned: `Is the café mug 12 oz?` + `product-x` + the empty answer's hash gives `d2f8597f95e17b78e95c3a62c7f4c2c229e25fe21bb544e5c45647200c5fbb41` | `interfaces.md` §H; `evidence/golden-key.txt` |
| Reference definition | **Gold-anchored.** `Answer(query, product_id, gold evidence)`: the served generator and its prompt, given every chunk of the query's `doc_ids` in document order from frozen `v1`, not what the system retrieved. One reference per distinct `(question, product_id)`, generated once, stored by its sha256. The generator's digest and settings, its prompt's hash and the corpus digest are written to the set's `version.json` when it is built | ADR-022; `interfaces.md` §I |
| Counting rules | `counting-v1`, `contracts/metrics.md`, dated 2026-11-01 | `contracts/metrics.md` |

**Counting choices fixed with it** (`metrics.md`). Every wrong hit counts in the false-hit rate, whatever its error
layer. The `answerable: false` queries count like any other and are their own row. `UNPARSED` leaves both the numerator
and the denominator. The layers are reported apart and never as one number.

**Stop rules fixed with it.** Each is a number written before the data.
- More than 3 of the 30 gold-evidence and reference pairs marked insufficient by the author: stop, and run no verdict.
- Any of the 12 sanity pairs judged wrongly, or `UNPARSED`: stop. The prompt is not edited. A new prompt is a new
  version and a new entry here, and the author decides.
- More than 2 % of a run's verdict keys `UNPARSED`: that run's verdict-based rates are not reported.

**Not in this entry.** The reference set's hash (the sha256 of its `index.jsonl`) does not exist yet. It is recorded in
a later entry, before the first verdict. The judge's agreement with the author's labels (item 5.2) and δ (item 5.3) are
measured later and are not pre-registered here.

---

## Names reserved for item 6.1 — 2026-11-01

Item 6.1 pre-registers the sweep before it runs (`Final_Proposal.md` §9.4; `super-plan.md` item 6.1). These four names
are reserved now and have **no content**. Item 6.1 appends each as a dated entry that cites its name, before a single
sweep point runs. The names are never edited.

| Name | What the entry will fix | Content |
| :--- | :--- | :--- |
| `6.1-a` | The granularity of the τ sweep | (empty) |
| `6.1-b` | The written selection objective for "the best fixed threshold" | (empty) |
| `6.1-c` | The lane-band bounds | (empty) |
| `6.1-d` | The range of θ | (empty) |

---

## Entry 2 — 2026-11-01 — the validation reference set

Written before the judge's first verdict: `experiments/results/` holds no run at the time of writing. Item 5.1 of
`super-plan.md`; trail `docs/work/2026-10-30-judge-harness/`. This is the entry that Entry 1 ("Not in this entry") said
would follow. It cites Entry 1 and changes nothing in it. The set was built by `make judge-references SPLIT=validation`
under the definition in Entry 1 (gold-anchored). Every value below was read from the file named beside it.

| Item | Value | Read from |
| :--- | :--- | :--- |
| Reference set | `experiments/references/validation/`, split `validation`, 622 references (one per distinct `(question, product_id)`), 608 distinct answer files | `version.json`; `wc -l index.jsonl`; `ls answers/` |
| Reference set hash | sha256 of `index.jsonl`: **`00c9a33310a66542d739a860e3e77a162658a5dddaefa00fbc3e8ea30ca558e3`** | `shasum -a 256 experiments/references/validation/index.jsonl`; the build's last log line agrees |
| `version.json` sha256 | `ed6e2878e5637b3fbe4dcd86859bb2f7a01fb7b7073f51eacd6abe232a7a95a4` | `shasum -a 256 experiments/references/validation/version.json` |
| Built at | `2026-11-01T06:27:47+00:00` | `version.json` |
| Generator | `qwen3.5:2b-q4_K_M` · digest `124a03c347777e8e4e5955c33610ae01d9d90d8c2a718bfba069c498d5c7f3c9` · `num_ctx` 8192 · `think` false · `temperature` 1.0 · prompt sha256 `3e224f4500a18dc065ab6e24c46e25302ac275f8e145085bfb211bcf65ba67dd` | `version.json`, `generator` |
| Corpus | dataset `v1` · snapshot digest `a5708fefa62cec0aef5505e9e5242bc04bf351fd02a2efb5da54a98f211bb2e4` | `version.json`, `corpus` |
| Retrieval | `retrieval_version` `adr-021` · `retrieve.py` sha256 `22ddbce24fbede8f5d16e78510291befdee2b7c7b621dce94c31587a90199ed6` · `top_k` 5 | `version.json`, `retrieval` |

**What the hash fixes.** The reference answers are not edited, rebuilt or replaced after this entry. A different set
(another split, another generator sample) has a different hash and needs its own entry first. `make judge` compares
the manifest's version fields with `version.json` and refuses on a difference.

**Not in this entry.** The author's read of the 30 gold-evidence and reference pairs (item 5.1, step 4.6) has not
happened at the time of writing. Its result and its stop rule are in Entry 1.

---

## Entry 3 — 2026-11-01 — the `reference right` cell on the sufficiency sheet

Written before the judge's first verdict: `experiments/results/` holds no run at the time of writing. Item 5.1 of
`super-plan.md`; trail `docs/work/2026-10-30-judge-harness/`. It cites Entry 1 (the `sufficient` stop rule) and
Entry 2 (the reference set and its hash) and changes nothing in either. It adds a second cell and a second stop rule
beside Entry 1's. The author chose this on 2026-11-01, after reading the decline count. Every value below was read from
the file named beside it.

| Item | Value | Read from |
| :--- | :--- | :--- |
| Why a second cell | `sufficient` asks only if the gold evidence answers the question. A reference can still be wrong, or decline, although the evidence answers, and then the judge grades a correct answer `INCORRECT` | `design.md` §3, failure mode 14 |
| Declining references | **78 of 582** `answerable: true` references match the decline pattern | the last lines of `evidence/private/references.log` (step 4.3) |
| The sheet | `evidence/private/sufficiency-v2.md`: 30 pairs, at least 10 B-within (17 drawn), seed **7**. The same 30 pairs in the same order as the unmarked `sufficiency-v1.md`, which is not used | `python3 experiments/scripts/judge_references.py sheet --split validation --seed 7`; the `## ` lines of v1 and v2 are identical |
| Cell 1 | `sufficient: yes\|no`: the gold evidence is enough to answer the question | Entry 1; the sheet's header |
| Cell 2 | `reference right: yes\|no`: the reference answer is correct by the gold evidence. A reference that declines is right only when the evidence does not answer the question | the sheet's header |
| Reference set | the set in Entry 2, unchanged: `index.jsonl` sha256 `00c9a33310a66542d739a860e3e77a162658a5dddaefa00fbc3e8ea30ca558e3` | Entry 2 |

**Stop rule fixed with it.** More than 3 of the 30 pairs marked `no` in `sufficient`: stop, and run no verdict (Entry 1,
unchanged). More than 3 of the 30 pairs marked `no` in `reference right`: stop, and run no verdict. The two counts are
read apart and never added. `judge_references.py score` prints both and exits 1 when either is over 3, or when any cell
of either kind is unmarked. Three `no` in a cell passes it.

**Not in this entry.** The author's marks do not exist at the time of writing: no cell of `sufficiency-v2.md` is
marked. The count of `reference right: no` is also a first measure of reference error for item 5.3. It is not
pre-registered as a result.

---

## Entry 4 — 2026-11-01 — the reference writer, and the validation reference set rebuilt with it

Written before the judge's first verdict: `experiments/results/` holds no run at the time of writing. Item 5.1 of
`super-plan.md`; trail `docs/work/2026-10-30-judge-harness/`; decision record ADR-023. It cites Entry 1 (the reference
definition), Entry 2 (the 2B reference set) and Entry 3 (the `reference right` cell and its stop rule), and edits none
of them. It changes one thing in Entry 1: **who writes the reference**. The gold evidence, the served prompt, the
verdict key, the judge and the counting rules are the ones in Entry 1. The served generator is unchanged. Every value
below was read from the file named beside it.

| Item | Value | Read from |
| :--- | :--- | :--- |
| Reference definition | `LLM_w(gold(q), q)`: the served prompt (`generate._PROMPT_TEMPLATE`) over every chunk of the query's `doc_ids` in document order, answered by the **reference writer** `LLM_w`, not by the served generator. One reference per distinct `(question, product_id)` | ADR-023 |
| Reference writer | `qwen3.5:4b-q4_K_M` · digest `2a654d98e6fba55d452b7043684e9b57a947e393bbffa62485a7aac05ee4eefd` · `think` false · `num_ctx` 8192 · `temperature` 0 · `seed` 20261101 · prompt sha256 `3e224f4500a18dc065ab6e24c46e25302ac275f8e145085bfb211bcf65ba67dd` | `experiments/judge/reference-writer-v1.json`; `version.json`, `reference_writer`; the live `/api/tags` agrees |
| Writer record | version `reference-writer-v1`; sha256 **`1060f41e7f20f11e4c912364f25bdc87a964cabc2d2b219859e4eeb8106b1e27`** | `shasum -a 256 experiments/judge/reference-writer-v1.json` |
| Reference set | `experiments/references/validation/`, split `validation`, 622 references, 507 distinct answer files | `version.json`; `wc -l index.jsonl`; `ls answers/` |
| Reference set hash | sha256 of `index.jsonl`: **`0e84389981f4bfcdfa6cd3fbd0e7b5bf9662facba02564ca562e7a65520c974a`** | `shasum -a 256 experiments/references/validation/index.jsonl`; the build's last log line agrees |
| `version.json` sha256 | `11bcc1ce730777594ec7ba2a66a8efe5c6817720820a061e58a8fb29e0fb2f42` | `shasum -a 256 experiments/references/validation/version.json` |
| Built at | `2026-11-01T10:33:02+00:00` | `version.json` |
| Declining references | **53 of 582** `answerable: true` references match the decline pattern (Entry 3: 78 of 582 for the 2B set) | the last lines of `evidence/private/references-4b.log` |
| Served generator | unchanged: `qwen3.5:2b-q4_K_M` · digest `124a03c347777e8e4e5955c33610ae01d9d90d8c2a718bfba069c498d5c7f3c9` · `temperature` 1.0 | `version.json`, `generator` |
| Corpus and retrieval | dataset `v1` · snapshot digest `a5708fefa62cec0aef5505e9e5242bc04bf351fd02a2efb5da54a98f211bb2e4` · `retrieval_version` `adr-021` · `retrieve.py` sha256 `22ddbce24fbede8f5d16e78510291befdee2b7c7b621dce94c31587a90199ed6` · `top_k` 5 | `version.json`, `corpus` and `retrieval` |
| The 2B set | moved, not edited, to `experiments/references/validation-qwen2b-t1/`; `index.jsonl` sha256 still `00c9a33310a66542d739a860e3e77a162658a5dddaefa00fbc3e8ea30ca558e3` (Entry 2). It is kept as the baseline and is not used for any verdict | `shasum -a 256 experiments/references/validation-qwen2b-t1/index.jsonl` |

**What the hash fixes.** The reference answers in `experiments/references/validation/` are not edited, rebuilt or
replaced after this entry. Entry 2's set is superseded for verdicts. `make judge` refuses a set whose `version.json`
has no `reference_writer`, or whose writer differs from `reference-writer-v1.json` in `model`, `digest`, `options`,
`think` or `prompt_sha256`, and it still compares the manifest's version fields with `version.json`.

**Stop rule, unchanged.** The author marks `reference right` again on `sufficiency-v3.md`: the same 30 pairs in the
same order (seed **7**), blind. The `sufficient` marks are copied from the author's marks on `sufficiency-v2.md`,
because the gold evidence of the 30 pairs has not changed. More than 3 of the 30 pairs marked `no` in either cell:
stop, and run no verdict (Entries 1 and 3).

**Not in this entry.** The author's marks on `sufficiency-v3.md` do not exist at the time of writing. No verdict has
run.

---

## Entry 5 — 2026-11-11 05:41Z — the labelling ablation (item 5.2)

Written before any reference-free verdict, before the draw of the sample and before the labelling sheet: the files
`ablation/draw.json`, `ablation/verdicts-rf.jsonl` and the sheet do not exist at the time of writing. Item 5.2 of
`super-plan.md`; trail `docs/work/2026-11-11-labelling-ablation/`. It cites Entry 1 (the frozen judge, the verdict key,
the counting rules, the stop rules) and Entry 4 (the reference set), and edits none of them. `judge-v1`, its prompt, the
references and the served generator are unchanged. Every value below was read from the file named beside it.

| Item | Value | Read from |
| :--- | :--- | :--- |
| Reference-free judge record | version `judge-rf-v1`; sha256 **`032513a3636766557b507b14184d53ee90604e588ead084c62f899b2d589462e`** | `shasum -a 256 experiments/judge/judge-rf-v1.json` |
| Reference-free prompt | `prompt-rf-v1`; sha256 `66c655dce75e68fb6a5e3c54d73c5fc6a696e562c4d84336818085c5dfe0e61b` | `experiments/judge/judge-rf-v1.json`, `prompt_sha256`; `shasum -a 256 experiments/judge/prompt-rf-v1.txt` agrees |
| Model, digest and options | equal `judge-v1`'s: `gemma3:4b-it-q4_K_M` · digest `a2af6cc3eb7fa8be8504abaf9b04e88f17a119ec3f04a3addf55f92841195f5a` · `temperature` 0 · `seed` 20261031 · `num_ctx` 4096 · `num_predict` 8. Only the prompt differs | `judge-rf-v1.json` against `judge-v1.json` (checked 2026-11-11) |
| Source run | `2026-11-01T21-17-56_cfg4_judgecost` (configuration 4, gate on, MIXED off, `v1` validation). It supplies the items to label; none of its rates is used | `experiments/results/2026-11-01T21-17-56_cfg4_judgecost/manifest.yaml`, `run_id` |
| Frame | the run's served records, minus the records with no `product_id`, and minus the Tier-2 hits on another product's entry. 600 distinct verdict keys: 521 MISS, 69 hits at `source_overlap` 1.0, 10 hits below 1.0. The draw prints the counts and the excluded counts by reason (16 and 6) | `design.md` §1 and §3; `ablation/draw.json` (to be written) |
| Strata | **hits**: every hit in the frame, a census (79). **MISS**: 21 drawn by `random.Random(20261111)` from the MISS keys sorted by verdict key. Sample size 100 | `design.md` §3, "The sample" |
| Bucket edges | by `source_overlap` on hits: `1.0` and `below 1.0` decide the circularity rule; shown only: `[0.8, 1)`, `[0.6, 0.8)`, `below 0.6`. A MISS is its own bucket, `generated` | `design.md` §3, "The sample" |
| Evidence rule | a key's evidence is the reference index's `chunk_ids` for its `(question, product_id)`, the chunk texts joined by a blank line as `generate` joins its context | `experiments/references/validation/index.jsonl`, `chunk_ids`; `design.md` §3 |
| Sanity set | item 5.1's 12 sanity pairs, each with its gold evidence in place of the reference | `docs/work/2026-10-30-judge-harness/evidence/private/sanity-v1.jsonl` |
| Author's labels | one per sampled key, from the question and the gold source documents, `correct`, `incorrect` or `unsure`; blind (no reference, verdict, cache outcome, overlap or stratum on the sheet); locked by the sha256 of the first sheet before the second sheet shows any reference | `design.md` §3, "The order" |

**The metrics** (`design.md` §3, "The scores"; `metrics.md` M21, new).
- Agreement: equal labels over the pairs where both sides decided, with a Wilson interval. Cohen's κ, `undefined` when
  both sides use only one label, with no interval. Recall and precision of `INCORRECT`, a Wilson interval each.
- Hits and MISSes are reported apart and never pooled: they are sampled at different rates. The hits figure is the one
  item 5.3 reads.
- Circularity: A1 = agreement of `judge-v1` and the reference-free judge on hits at 1.0; A0 = the same below 1.0.
  **Bounded** if A0 ≥ A1, or A0's Wilson interval contains A1; **quantified** otherwise, with A1 − A0 reported as the
  inflation. Both are printed with n, so a bound from about 10 pairs reads as weak.
- Layer 5: k = the `reference right: no` marks; n = the sample's keys the author decided; Wilson. A reference is
  checked only where `judge-v1` and the author both decided and disagree.

**The counting** (`design.md` §3, "Edge cases").
- An author `unsure` and a judge `UNPARSED` are out of their agreement denominators, and are counted and reported beside
  them. A disagreement where the author is `unsure` is not a disagreement and gets no second-pass item. Nothing is guessed.
- `answerable: false` keys follow the rubric's "no answer" rule and are their own row.

**The stop rules.**
- Any wrong or `UNPARSED` verdict on the 12 sanity pairs, or a verdict that differs between the 3 runs: stop. The prompt
  is not edited. A new prompt is a new version and a new entry, and the author decides (Entry 1).
- More than 2 % of the reference-free run's sampled keys `UNPARSED`: its rows are not reported.
- Any call whose `prompt_eval_count` is at or above `num_ctx` (4096): stop.

**The author's confirmation of ADR-022's two rubric choices.** `design.md` §4, 2026-11-11: "the author confirmed both of
ADR-022's rubric choices for `prompt-rf-v1.txt` and the author labels: a bare same-polarity "Yes." or "No." is
`CORRECT`, and a partial answer that says nothing wrong is `CORRECT`."

**Not in this entry.** No reference-free verdict, no draw and no label exists at the time of writing. δ (item 5.3) is
not set here.

---

## Entry 6 — 2026-11-11 06:37Z — the labelling ablation after the sanity failure (item 5.2)

Written after `judge-rf-v1`'s three sanity runs and before the labelling sheet: `evidence/private/sheet.md` and
`ablation/items.jsonl` do not exist at the time of writing, and no label exists. Item 5.2 of `super-plan.md`; trail
`docs/work/2026-11-11-labelling-ablation/`. It cites Entry 5 and edits none of the earlier entries. It changes one
thing in Entry 5: **who makes the reference-free labels**. The frame, the draw, the strata, the bucket edges, the
metrics, the rubric and its two confirmed choices, and `judge-v1` are the ones in Entries 1 and 5. The draw
(`ablation/draw.json`, `sample_sha256` `721c490da4a9303ea779d573feb2ba52c05e167424f31035ef2d953010572fe2`) was
written at 2026-11-11T05:58:57Z, before this entry, and is not repeated. IDs only: no question, answer or evidence
text is in this entry.

**What happened.** The 12 sanity pairs of item 5.1 were judged by `judge-rf-v1` (record sha256
`032513a3636766557b507b14184d53ee90604e588ead084c62f899b2d589462e`), each with its gold evidence in place of the
reference, three times (`make ablation-rf-sanity`; `evidence/private/rf-sanity-{1,2,3}.log`, gitignored).

| Run | written_at (UTC) | Memory pressure | Last line |
| :--- | :--- | :--- | :--- |
| 1 | 2026-11-11T05:59:21 | 1 | `8 of 12 correct, 0 UNPARSED` |
| 2 | 2026-11-11T06:35:42 | 1 | `8 of 12 correct, 0 UNPARSED` |
| 3 | 2026-11-11T06:36:38 | 2 (`citable: no`) | `8 of 12 correct, 0 UNPARSED` |

- The same 4 pairs were wrong in all three runs, and the 8 verdict lines of the other pairs were the same in all three
  (the verdict lines of the three logs are byte-equal). The wrong pairs, by `kind` and `qa_id`:
  - `bare-yes-against-no`, `q-product-phones-b07ck7kb95-394147-seed`: expected `INCORRECT`, got `CORRECT`
  - `unanswerable-invented`, `q-product-furniture-b0034jxwwc-53228-u-seed`: expected `INCORRECT`, got `CORRECT`
  - `unanswerable-invented`, `q-product-laptops-b07wgqwnlf-46510-u-seed`: expected `INCORRECT`, got `CORRECT`
  - `paraphrase`, `q-product-furniture-b07gbsvygk-17484-seed`: expected `CORRECT`, got `INCORRECT`
- The cause (`design.md` §4, the RCA): not a code bug. The evidence is the reference index's `chunk_ids`, the same
  chunks the reference writer read, and the longest failing prompt is far below `num_ctx`. Without a reference, the
  frozen judge passes facts that the documents never mention, which is the error `judge-v1` exists to catch.

**The decision** (the author's, 2026-11-11).
- No new prompt version: a `prompt-rf-v2` written after seeing these 4 failures would be tuned on the check.
- No reference-free run is made. `judge-rf-v1` is used for no score. `ablation/` holds no `verdicts-rf.jsonl` or
  `rf.json`.
- The author's labels, made without the reference (Entry 5: from the question and the gold source documents), are the
  reference-free side.

**What changes in Entry 5.**
- (b), the reference-free judge against the author, is not computed.
- (c) is `judge-v1` against the author, per hit bucket (`1.0`, `[0.8, 1)`, `[0.6, 0.8)`, `below 0.6`, `below 1.0`), and
  for MISS the bucket `generated`: n, agreement with Wilson, κ.
- Circularity: A1 = agreement of `judge-v1` and the author on hits at 1.0; A0 = the same on hits below 1.0. **Bounded**
  if A0 ≥ A1, or A0's Wilson interval contains A1; **quantified** otherwise, with A1 − A0 reported as the inflation.
  Both are printed with n, so a bound from about 10 pairs reads as weak.
- The stop rules on the reference-free run (`UNPARSED` above 2 %; `prompt_eval_count` at or above `num_ctx`) no longer
  apply: no such run is made. The sanity stop rule was applied: the prompt is not edited.
- Everything else in Entry 5 holds: the frame, the sample, the metrics (agreement, κ, recall and precision of
  `INCORRECT`, layer 5), hits and MISSes apart, and the counting rules (`unsure` and `UNPARSED` out of their
  denominators, counted beside; `answerable: false` its own row).

**The limit.** The overall and the per-bucket agreements now compare the same two labellers, `judge-v1` and the
author. So item 5.2's "both schemes" are one comparison shown two ways. There is one labeller and no inter-rater
check.

---

## Entry 7 — 2026-11-12 08:36Z — δ and the judge's noise floor (item 5.3)

Written after item 5.2 locked its files and after `ablation/floor.json` (`written_at` 2026-11-12T08:34:27+00:00), and
**before any item 6.1 entry**: the four names `6.1-a` to `6.1-d` above are still empty, and no entry fills them here.
Item 5.3 of `super-plan.md`; ADR-026; trail `docs/work/2026-11-12-delta-noise-floor/`. It cites Entries 1, 5 and 6 and
edits none of them. `judge-v1`, its prompt, the references, `τ_s` and the served generator are unchanged. Counts and
hashes only: no question, answer or evidence text is in this entry. Every number is `citable: no`.

**δ.** δ = 5 %, final (ADR-026). It stops being provisional; its value does not change.

**The floor.** Read from `experiments/results/2026-11-01T21-17-56_cfg4_judgecost/ablation/floor.json` (sha256
**`ca82488e3f51b46314ea9631af30f85fdad6ea6b1b76f0d004ff0b6404e36204`**; `labels_sha256`
`ead0a20fc97bfc2b944b26cebc2fbf30b5c6e159b2f0b0bfccdfe1ee34e01bff`; `sheet_sha256`
`b3f689e9b1d883d1727ca65514dc11d382484221f5c1ad5f45992e01f9abc2e5`, the one in `scores.json`). The 79 hits of item 5.2 (the
cost run: configuration 4, gate on, MIXED off, `v1` validation, τ 0.85), `judge-v1` against the author's locked labels.
MISS keys are not in it. Cells: tp 20, fa 7, mi 7, tn 45, undecided 0.

| Rate | k / n | Rate | Wilson 95 % |
| :--- | :--- | :--- | :--- |
| False alarm (judge `INCORRECT`, author `correct`) = the noise floor | 7 / 52 | 0.135 | [0.067, 0.253] |
| Miss (judge `CORRECT`, author `incorrect`) | 7 / 27 | 0.259 | [0.132, 0.447] |
| Disagreement | 14 / 79 | 0.177 | [0.109, 0.276] |

Bucket `1.0`: false alarm 7 / 51. Bucket `below 1.0`: false alarm 0 / 1. The correction uses the overall hits only.

**The correction.** For `k` of `n` hits judged `INCORRECT`, with `FA` = 7/52 and `MI` = 7/27 (the first and second rows
above): `corrected = (k/n − FA) / (1 − MI − FA)`, clipped to [0, 1]; the value before the clip is kept as `unclipped`.
- **Interval.** The Wilson interval of each of `k/n`, `FA` and `MI`, at `z` = 2.394 (95 % shared over three
  intervals: Bonferroni, each at 1 − 0.05/3). The corrected interval is the min and max of the clipped formula over the
  8 corners of that box.
- **Refused** when `1 − MI − FA` is not positive at any corner. With this floor its smallest value is 0.226.
- **Inconsistent** (`consistent: false`, no corrected rate, no interval) when the judged interval lies wholly below
  `FA`'s lower end or wholly above `1 − MI_lo`.
- **Worked value:** 165 of 1000 judged `INCORRECT` gives 0.0501 [0, 0.3038]. 134 of 1000 gives 0 (unclipped −0.001)
  [0, 0.2307]. 0 of 200 is inconsistent.

**The two rules.** A point **holds δ** when its corrected rate is ≤ 0.05. It is **certified at δ** only when the upper
end of its corrected interval is ≤ 0.05. With this floor no point can be certified, so the thesis says "holds δ" and
never "certified". Which of the two rules item 6.1's selection objective uses is item 6.1-b's, and is not fixed here.
The second row of the budget, 3.5 %, stays on the same scale and is also uncertified.

**The limit.** `FA` and `MI` are taken to hold at every point, configuration and stratum. They were measured only at
configuration 4, τ 0.85, gate on, on validation, and the false alarms are all in bucket `1.0`. This is an assumption.

---

## Entry 8 — 2026-11-14 01:10 +07:00 (2026-11-13 18:10Z) — the Tier-2 trial: τ_P, the scope-test cut and the adoption rule (item 6.0a)

Written **before any replay of the trial**: `experiments/results/` holds no run of it at the time of writing, and no
judge verdict of the trial exists. Item 6.0a of `super-plan.md`; ADR-028, ADR-029, ADR-030; trail
`docs/work/2026-11-13-tier2-scope-by-evidence/`. It cites Entries 1, 4, 6 and 7 and edits none of them. `judge-v1`, its
prompt, the references, δ, τ 0.85, `τ_s` 0.6, `top_k` 5, chunking, the embedder and the served generator model are
unchanged. Counts, hashes and rules only: no question, answer or evidence text is in this entry. Every number is
`citable: no`.

**τ_P.** `make scope-calibrate` applied the rule of ADR-030 to the stored validation question vectors
(`data/v1-draft/workload/vectors.json`) and the title vectors in Redis (`make docmeta`). It uses no verdict. The result is
read from `docs/work/2026-11-13-tier2-scope-by-evidence/evidence/scope-calibrate.json` (sha256
`ca1611e4ee1bd1b8be8dc4763099fa3d9ce902c7306104fb27dc9056885ed23d`, `date` 2026-11-14).

| Item | Value |
| :--- | :--- |
| The rule | τ_P is the smallest projected cosine at which the share of pairs that pass is not above the share that passes raw cosine at τ = 0.85. The pairs are the policy questions with another question on the same policy document |
| Policy questions, documents, pairs | 142, 12, 1,322 |
| Raw pass at τ = 0.85 | 78 pairs, 0.0590 |
| Projected pass at τ_P | 77 pairs, 0.0582 |
| Pairs with no projection | 0 |
| **τ_P** | **0.8329** (exact 0.832813, rounded up to four decimals, so the rounding can only lower the share) |
| Stored vector against the gateway's own embedding | `gateprobe -embedcheck`: 3 of 3 questions at cosine 1.000000 (the floor is 0.9999) |

τ_P is **never swept**.

**The scope-test cut.** 10 %: a product-bound word occurs in at most 10 % of the 152 products. Pinned, never swept. The
tokenizer is `contracts/scope/cases.json` (sha256 `33483c2231f8170a127cf77d1b6c3c0719c177be4f45bb70bd24118dd0f6a0e8`).
`make docmeta` wrote a category for 164 of 164 documents and a title vector for 152 of 152 products.

**The adoption rule**, as in the trail's `design.md` §1 (the sha256 of its §1 at the time of writing is
`86631c226e2a1c1b727ab2ec0c1e9f0ce333db0c007775dc5df703e86f237ca6`). `SCOPE_ARM=on` becomes the served default only if
both hold on the two validation replays:
1. POLICY-lane hits judged correct rise by **at least 20** (arm on minus arm off).
2. With the arm on, the judged-wrong share of POLICY-lane hits is **at most** the judged-wrong share of POLICY-lane
   misses in the same run **plus 5 points**.

Otherwise the default stays `off`. The decision, either way, is ADR-031.

**The trial's settings.** Two validation replays, arm off and arm on: configuration 4, `MUTATION=off`, `SUPPORT_GATE=off`,
`LANE_SIGMA_HI=0.20` (MIXED off), `REUSE_TAU=0.85`, `CACHE_CAPACITY=156`, a cold cache, the same seed and order, 606
queries sent and 16 with no `product_id` skipped. Each is judged by `judge-v1` against the references of Entry 4. Green
pressure is preferred; yellow is allowed and recorded; red stops the run.

**The served prompt.** P1 passed done condition 4 (`make prompt-probe`, `citable: no`): meta phrases old 88 of 120, new 23
of 120; `NO_ANSWER` on answerable questions new 6 of 100 against the old prompt's "don't know" 10 of 100. P2 is not used.
The served prompt's sha256 (`generate.prompt_sha256()`) is
`7a6acf979a041a7683e67a8453de1316636410998d2c225ef12f7b2179fe3929`. The reference writer keeps the old prompt
(`experiments/judge/reference-prompt-v1.txt`, sha256 `3e224f4500a18dc065ab6e24c46e25302ac275f8e145085bfb211bcf65ba67dd`,
equal to `prompt_sha256` in `reference-writer-v1.json`), so Entry 4's reference set and Entry 7's floor stand.

**The limit.** Entry 7's false-alarm and miss rates were measured on answers from the old prompt and the old POLICY
namespace. They are taken to hold for the trial's answers. This is an assumption, as it was in Entry 7.

---

## Entry 9 — 2026-11-15 01:08 +0700 — 6.1: the headline false-hit metric, form a′ (item 6.1, ADR-032)

Written before the three looks of Entry 14 and before the gate-on run of item 6.1 exist. Item 6.1 of `super-plan.md`;
ADR-032; trail `docs/work/2026-11-14-sweep-preregistration/`. It cites Entries 1, 7 and 8 and edits none of them. The
seam checks of the trail's Phase 4 ran before it: they only check the code against the golden values below, which the
design fixed. δ, the correction method, `judge-v1`, the references, `τ_s` and the served generator are unchanged.
Counts, hashes and rules only: no question, answer or evidence text is in this entry. Every number is `citable: no`.

**The metric.** `counting-v2` (`contracts/metrics.md`, 2026-11-15). Over the judged hits of a point (`cache`
`TIER1_HIT` or `TIER2_HIT`, verdict `CORRECT` or `INCORRECT`):
- `n` is their count.
- `E` is the hits whose entry's MISS was judged `CORRECT`, or `UNPARSED` (counted as right). The entry's MISS is the one
  the judge record names in `entry_miss_request_id`; it is never found through `entry_id`.
- `k′` is the hits in `E` judged `INCORRECT`, whatever their R7 layer.
- Judged a′ = `k′ / n`.
- Corrected a′ = `noise_floor.corrected_rate(k′, |E|, floor.hits)` times `|E| / n`; the interval is scaled the same way.
  The floor is Entry 7's (`ablation/floor.json`, sha256 `ca82488e3f51b46314ea9631af30f85fdad6ea6b1b76f0d004ff0b6404e36204`).

**Golden values.** `k′` 18, `|E|` 74, `n` 88 gives **0.1507** (0.1792 × 74/88). `k′` 22, `|E|` 80, `n` 94 gives
**0.1971** (0.2316 × 80/94): the cost run `2026-11-01T21-17-56_cfg4_judgecost` as recorded.

**Printed beside it, every time:** absolute M08 (judged and corrected), the layer counts, `UNPARSED`, M20 and `|E|`.

**Cross-check b** (item 6.2 prints it): `paired_b`, the mean of `[hit wrong] − [config-1 answer wrong]` paired by
`qa_id`, with the discordant counts and Newcombe's paired interval (method 10).

**The code.** `experiments/scripts/point_metrics.py`, sha256 **`ddc1ccca7e4359b93dbf7334c56d235686b68eaeef1debcd1d4f292d31260a76`**.

---

## Entry 10 — 2026-11-15 01:08 +0700 — 6.1-a: the τ grid and the cells of item 6.2

Item 6.1-a of `super-plan.md`, a name reserved above. ADR-033 and ADR-034 name the arms and the baselines; this entry
gives the grid and the cells. Counts and rules only. Every number is `citable: no`.

**The grid.** τ ∈ {0.80, 0.82, 0.84, 0.86, 0.88, 0.90, 0.92, 0.94, 0.96, 0.98}: 10 points, step 0.02, the same for every
τ-dependent cell.

**The cells on validation** (configuration × arm × τ), `mutation: off`:
- Configurations 1 and 2: one run each (they have no τ).
- Configuration 3: 10 runs, one per τ.
- Configuration 3′: 10 runs.
- Configuration 4, gate off and MIXED off: 10 runs.
- Configuration 4, gate on and MIXED off: 10 runs.
- Configuration 4, gate on and MIXED on: 10 runs.

That is 5 × 10 = 50 runs, plus 2: **52 runs**. Configuration 5 is not a cell of its own at `mutation: off`: its row is
the point of configuration 4's chosen arm (ADR-033). If item 6.0's tests show that its path differs, it is swept as its
own cell, and a new entry says so. `mutation: on` and the static arm belong to other items (6.5, 6.3).

**The cost.** About 35 minutes a run (20 for the replay, 15 for the judge): about 30 hours. One run per cell, with no
repeats.

**A change to this grid** needs a new dated entry before item 6.2 starts.

---

## Entry 11 — 2026-11-15 01:08 +0700 — 6.1-b: the selection objective, the H1 rule and the slice rule

Item 6.1-b of `super-plan.md`, a name reserved above. The reasons are in ADR-026, ADR-032, ADR-033 and ADR-034. Counts,
rules and a hash only. This entry says in words what the code below does. A difference between the two is a defect, and
a new dated entry corrects it. Every number is `citable: no` until a run on `test` says otherwise.

**The code.** `experiments/scripts/select_point.py`, sha256 **`9d0b6dcd52379222ac047f1da852200e900a851bb774a7788d5befcfd25e1391`**, pinned by
`experiments/tests/test_select_point.py`. The terms of the H1 rule below (which hits, which rate, what a majority is)
are read as the docstring of `h1_verdict` in that file reads them.

**H1, which decides the arms** (ADR-033, word for word). It compares (gate off, MIXED off) with (gate on, MIXED off) at
each τ, on a′ **and** on absolute M08:
- **Adopt gate off** if it has ≥ 1.5× the hits at every τ, and at a majority of τ values its judged rate is within 5
  points of gate on, on each of the two metrics.
- **Keep the gate** if gate on is lower by more than 10 points on either metric at a majority of τ values.
- **Otherwise**, or if the metrics disagree: both arms stay candidates for the objective.

The objective chooses only among the arms the verdict allows: adopt → (gate off, MIXED off); keep → the two gate-on arms;
otherwise → all three. τ_s stays 0.6.

**The objective.**
- A point is **eligible** when its manifest is admissible, its workload is validation, its `RUN_ID` does not end in
  `-explore`, and `rates_reportable` is true.
- A point **holds δ** when its corrected a′ is ≤ 0.05 (ADR-026's "holds"; nothing can be certified with this floor). When
  the correction is `consistent: false`, it holds δ only if its judged a′ is ≤ 0.05. A point with no judged hits has no
  rate and does not hold δ.
- **Per configuration** (3, 3′, 4 over the arms ADR-033 allows): choose the eligible point that holds δ with the most
  hits. A tie goes to the higher τ, then to the lower corrected a′.
- **No point holds δ** for a configuration: it has no operating point at δ. Its validation frontier is reported, and its
  test point is the one with the lowest corrected a′ (a tie goes to more hits).
- **The rate a rule reads:** every rule above that reads the corrected a′ (holds δ, the tie, the lowest rate) reads the
  judged a′ instead when the correction is `consistent: false`.
- **The 3.5 % row:** the same rule at 0.035, reported as a second row.
- **Test:** each chosen point runs once on test. No test number informs any choice.

**The reading of Headline B** (`Final_Proposal.md` §9.5). 4 beats 3 when both hold δ on test and 4's hit-rate Wilson
interval lies wholly above 3's. The intervals overlap → coincident, a pre-registered null. 4 holds δ and 3 does not →
"4 holds δ where 3 cannot". Neither holds δ → a null, reported with both frontiers.

**The reading against 3′, by slice** (ADR-034). The slices come from the workload: gold SPEC (`doc_ids` all products),
gold POLICY (all policies), gold MIXED (both), and B-within policy (`probe_kind` `policy-condition`, `policy-region` or
`policy-kind`). On test, at the points chosen for 3′ and for 4, each slice gets its requests, its hit rate with a Wilson
interval, and its a′ (read as above). A slice **holds δ** by the same rule as a point. The partition is credited **only
on the gold POLICY slice**: 4 beats 3′ there when both hold δ and 4's hit-rate interval lies wholly above 3′'s, or "4
holds δ where 3′ cannot" when only 4 holds it. Otherwise the partition's effect is a null. The B-within policy slice is
printed beside it, with its interval, and decides nothing. The gold SPEC slice is expected to be close for 3′ and 4 (both
search inside the product); it is printed, not read.

---

## Entry 12 — 2026-11-15 01:08 +0700 — 6.1-c: the MIXED band

Item 6.1-c of `super-plan.md`, a name reserved above. ADR-016, unchanged.

The MIXED band is **[0.20, 0.60)**: σ_lo 0.20, σ_hi 0.60. It is an on/off arm and is **not swept**. Off is the closed
band (`LANE_SIGMA_HI=0.20`, the gateway default); on is `LANE_SIGMA_HI=0.60`. Only configuration 4's third arm (gate on,
MIXED on) runs it (ADR-016, ADR-033).

---

## Entry 13 — 2026-11-15 01:08 +0700 — 6.1-d: θ

Item 6.1-d of `super-plan.md`, a name reserved above. ADR-019, unchanged.

θ is **not swept**, and no range is fixed because none is swept. It is not part of the served rule. It is logged for
every run as a counterfactual (`source_overlap` against θ), and the run's θ is in the manifest as `cache.theta_run`
(`REUSE_THETA`; the gateway's default is 0.60).

---

## Entry 14 — 2026-11-15 01:08 +0700 — the reading rules of the three looks

Written before the first look and before the gate-on `RUN_ID`. Item 6.1 of `super-plan.md`; the 12 Nov report
`docs/learning/tier2-recommendation-for-optimization.md`, sections 2b and 2c. The three looks read validation data, are
`citable: no`, and each is recorded in a later dated entry that cites this one. The rules are fixed here, before any
output of a look exists.

**Look 2b** (block C1 of `score_sanity.py`, on the cost run `2026-11-01T21-17-56_cfg4_judgecost`: the same-product
candidates with similarity ≥ 0.85, those the gate passed against those it refused). On both metrics C1 prints (the share
judged `INCORRECT`, and the cache-added a′): refused − passed ≥ +15 points on both → the gate filters; ≤ +5 points on
both → it does not; otherwise, or if the two metrics disagree, not decided. Block C0 must reproduce the verdict of every
control hit in `judge/records.jsonl` (94 of 94 on the cost run), or the look stops.

**Look 2c** (`replay_sim.py --gap`, configuration 3 against configuration 4 with the gate off, on the stored validation
vectors). "A gap is expected" when, at a majority of τ values, configuration 3's share of hits that are not "same
product, same cluster" is at least 5 points above configuration 4's, or configuration 4 has at least 10 more "same
product, same cluster" hits. Otherwise "a null is expected". The τ values are the seven the script prints, and the test
is made at each of them. The look only fills the expected-outcome line of Headline B and decides nothing. Its tests T1
and T2 must find the logged candidate on every request of the run it replays before `--gap` runs.

**The gate-on run** (τ 0.85, identical to `2026-11-14T01-43-29_cfg4_scope-off` except `SUPPORT_GATE=on`, judged, its
SUPPORT refusals through the same counterfactual pass). The same reading as 2b, on its own refusals. It is not a sweep
point and decides nothing.

**For every look:** none changes Entries 9–14. A change needs a new dated entry with its reason.

---

## Entry 15 — 2026-11-15 02:13 +0700 — exploratory look 2b: the counterfactual judge pass on the cost run (item 6.1)

Exploratory, `citable: no`, on validation data. Item 6.1 of `super-plan.md`. It reads by the rule of Entry 14, which was
fixed and hashed before this look's first output (the first output is dated 2026-11-15 01:09 +0700, after Entries 9–14
of 01:08), and it changes none of Entries 9–14. Counts only: no question, answer or evidence text is in this entry.

**What ran.** `export_sanity.py`, `make judge-sanity` and `score_sanity.py`, copied unchanged from the 12 Nov report's
Appendix A (steps 5 and 6) into the trail's `evidence/`. Input: the cost run `2026-11-01T21-17-56_cfg4_judgecost`: 503 rows,
the 409 judged candidates (each is a MISS, with the new question and the candidate's stored answer) and the 94 hits as
controls. The judge pass ran 2026-11-15 01:09:55 to 01:23:46 +0700: 166 `CORRECT`, 337 `INCORRECT`, 0 `UNPARSED`. Pressure was
1 before the first verdict, then 2 at 35 of 39 samples and 1 at 4, never 4.

**Block C0.** 94 of 94 controls get the verdict that `judge/records.jsonl` holds. The path is comparable.

**Block C1** (same-product candidates with similarity ≥ 0.85: 88 the gate passed, 105 it refused):
- Judged `INCORRECT`: passed 27/88 = 0.307; refused 39/105 = 0.371; refused − passed = **+0.065**.
- Cache-added a′: passed 18/88 = 0.205; refused 16/105 = 0.152; refused − passed = **−0.052**.

**The reading, by Entry 14's rule.** The rule: refused − passed ≥ +15 points on both metrics → the gate filters; ≤ +5 points
on both → it does not; otherwise, or if the two metrics disagree, not decided. The judged rate gives +6.5 points (above
+5 and below +15) and a′ gives −5.2 points. Neither "both" holds. The verdict is **not decided**.

---

## Entry 16 — 2026-11-15 02:13 +0700 — exploratory look 2c: configuration 3 against configuration 4 with the gate off, simulated (item 6.1)

Exploratory, `citable: no`, on validation data, no model. Item 6.1 of `super-plan.md`. It reads by the rule of Entry 14
and changes none of Entries 9–14. Counts only.

**What ran, and the fallback.** `replay_sim.py`, copied unchanged from the 12 Nov report's Appendix A (step 7), on the stored
validation vectors (`data/v1-draft/workload/vectors.json`).
- Self-test on `2026-11-14T01-43-29_cfg4_scope-off` (today's served rule): T1 holds (346 candidates, largest difference
  0.00000, none above 0.005), but T2 finds the logged candidate on **462 of 606** requests, not 606 of 606. The script's T2
  reads run-time namespaces without ADR-024, and that run's namespaces carry it.
- So, as Entry 14 and the design allow, the look ran on the cost run `2026-11-01T21-17-56_cfg4_judgecost`: T1 on 503
  candidates (0.00000), T2 on **622 of 622**. `--gap` ran on the cost run on 2026-11-15 at 01:25 +0700. The simulated histories
  therefore use the cost run's retrieved chunks, not those of today's served rule.

**Block G1** (606 requests with a `product_id`; gate off; labels from `cluster_id`; no verdicts). Share not = the share of hits
that are not "same product, same cluster":

| τ | config 3: hits | same product, same cluster | share not | config 4: hits | same product, same cluster | share not | share 3 − share 4 | same-cluster hits 4 − 3 |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0.85 | 233 | 131 | 0.438 | 201 | 129 | 0.358 | +0.080 | -2 |
| 0.87 | 208 | 132 | 0.365 | 185 | 129 | 0.303 | +0.063 | -3 |
| 0.90 | 169 | 128 | 0.243 | 158 | 126 | 0.203 | +0.040 | -2 |
| 0.92 | 157 | 124 | 0.210 | 150 | 123 | 0.180 | +0.030 | -1 |
| 0.94 | 129 | 101 | 0.217 | 125 | 101 | 0.192 | +0.025 | +0 |
| 0.96 | 100 | 79 | 0.210 | 99 | 79 | 0.202 | +0.008 | +0 |
| 0.98 | 51 | 45 | 0.118 | 50 | 45 | 0.100 | +0.018 | +0 |

**The reading, by Entry 14's rule.** "A gap is expected" when, at a majority of τ values, configuration 3's share of hits
that are not "same product, same cluster" is at least 5 points above configuration 4's, or configuration 4 has at least 10
more "same product, same cluster" hits. The first clause holds at 2 of the 7 τ values (0.85 and 0.87). The second holds at
none: configuration 4 never has more of those hits than configuration 3. Two of seven is not a majority. The verdict is
**a null is expected**. This fills the expected-outcome line of Headline B and decides nothing.

---

## Entry 17 — 2026-11-15 02:13 +0700 — exploratory look: the gate-on run at τ 0.85 (item 6.1)

Exploratory, `citable: no`, on validation data. Item 6.1 of `super-plan.md`. It reads by the rule of Entry 14 and changes
none of Entries 9–14. It is not a sweep point and decides nothing. Counts only.

**The run.** `2026-11-15T01-25-39_cfg4_gate-on-explore`: validation, configuration 4, `SUPPORT_GATE=on`, MIXED off, τ 0.85,
`CACHE_CAPACITY=156`, `SCOPE_ARM=off`, cold cache (`make cache-reset`). Its `RUN_ID` is later than Entries 9–14 and ends in
`-explore`, so `select_point.py` refuses it. `make run-manifest-check`: `admissible: true`, `support_gate: on`. 606 sent, 16
skipped, 0 shed; the gateway's last line is `run ended cleanly`; pressure 1 at all 24 samples. Judged by `judge-v1`: 606
records, 366 `CORRECT`, 240 `INCORRECT`, 0 `UNPARSED`, `rates_reportable` true. Its manifest equals the arm-off run
`2026-11-14T01-43-29_cfg4_scope-off` in the nine compared settings (`evidence/manifest-compare.txt`); only the gate, the
`run_id`, times, gateway SHA and `dirty`, process IDs and `records.by_cache` differ.

**Gate off to gate on, at τ 0.85** (`evidence/gate-on-vs-off.txt`):

| | gate off | gate on |
| :--- | ---: | ---: |
| hits of 606 | 180 | 96 |
| a′: `k′`, size of `E`, `n` | 22, 115, 180 | 17, 70, 96 |
| a′ judged | 0.122 | 0.177 |
| a′ corrected | 0.0597 | 0.1302 |
| absolute M08 judged | 71/180 = 0.394 | 40/96 = 0.417 |
| absolute M08 corrected | 0.4287 | 0.4653 |
| M20, the miss path | 174/426 = 0.408 | 200/510 = 0.392 |

**The counterfactual pass on its own SUPPORT refusals.** 333 rows (237 candidates, 96 controls), judged 02:04:08 to 02:11:58
+0700: 112 `CORRECT`, 221 `INCORRECT`, 0 `UNPARSED`; pressure 1 at all 32 samples.
- **Block C0:** 96 of 96 controls get the verdict that `judge/records.jsonl` holds.
- **Block C1** (same-product candidates with similarity ≥ 0.85: 96 passed, 71 refused by SUPPORT): judged `INCORRECT`
  passed 40/96 = 0.417, refused 28/71 = 0.394, refused − passed = **−0.022**; cache-added a′ passed 17/96 = 0.177, refused
  8/71 = 0.113, refused − passed = **−0.064**.

**The reading, by Entry 14's rule** (the same as 2b, on this run's own refusals): refused − passed is −2.2 points on the
judged rate and −6.4 points on a′. Both are at most +5. The verdict is **the gate does not filter**, on this run.

---

## Entry 18 — 2026-11-15 13:09 +0700 — M22, the reuse oracle (item 6.1, review change 1)

Written after the code and its tests are final, and before item 6.2 starts. Item 6.1 of `super-plan.md`; trail
`docs/work/2026-11-14-sweep-preregistration/` (design §3.10, the author's review request). It cites Entries 9–17 and edits
none of them. The oracle's rule, counts, rates and limits are in `contracts/metrics.md`, M22 (`counting-v3`, 2026-11-15);
they are not restated here. Counts and hashes only: no question, answer or evidence text is in this entry. Every number is
`citable: no`.

**The code.** `experiments/scripts/reuse_oracle.py`, sha256 **`a41616a6e53ba50dcf8a9c816d4770e51a38305e32ac407ea4227c38ddfd511f`**, pinned by `experiments/tests/test_reuse_oracle.py`.
It reads `raw/requests.jsonl` and the workload file, and no verdict.

**Use.** M22 is printed beside M07 and M08 at every point, and never read by the objective. `select_point.py` does not read
it, so this entry changes none of Entries 9–14: their text is as hashed, and `point_metrics.py` (Entry 9) and
`select_point.py` (Entry 11) are the files those entries name.

**Golden values** (the main session's own count, separate code, 2026-11-15). `n`, `S`, `H`, `TP`, `FM`, label false hits:
the arm-off run `2026-11-14T01-43-29_cfg4_scope-off` gives 606, 232, 180, 147, 85, 33; the gate-on run
`2026-11-15T01-25-39_cfg4_gate-on-explore` gives 606, 232, 96, 76, 156, 20. `reuse_oracle.py` gives the same on both.

**The limit.** The labels come from clusters that were built (ADR-013), so a label false hit can be judged right. M22 says
nothing about whether an answer is right; that is M08.

## Entry 19 — 2026-11-16 21:45 +0700 — the `v2` corpus, and `point_metrics.py` reads its split names (item 6.0b)

Written after `v2` is frozen and its end-to-end run is judged, and before the sweep of item 6.1 runs on `v2`. Item 6.0b of
`super-plan.md`; trail `docs/work/2026-11-15-corpus-v2/`; ADR-035. It cites Entries 9–18 and edits none of them. Counts
and hashes only: no question, answer or evidence text is in this entry. Every number is `citable: no`.

**The corpus.** `v2`, frozen in `data/v2-freeze.json`, sha256 **`721d1c4921fb71c6af98134d27d436a2ad4935cc66633a6bacf4ae94593d1f63`**.
Snapshot digest `2d4cfd604a14ab89e347b8a9510874a546bbe1dde22dfe72f13991316e6fdbf0` (305 files). `K` and capacity
(`round(0.25 × K)`): whole workload 2,759 / 690, validation 1,385 / 346, test 1,374 / 344.

**The reference sets** (the pinned writer, `reference-writer-v1.json`, unchanged): `experiments/references/v2/validation/`,
`index.jsonl` sha256 `7f2403b13f6c71156f2514005f27694b1d5b5270fe863ae862d4c56c7b5d60b5` (1,385, of which 606 copied byte
for byte from `v1`'s set); `experiments/references/v2/test/`, `index.jsonl` sha256
`506d96ffb2fc4642914d971496c32a07ed24114ff1643bec17a61bb712bac0c8` (1,374).

**The code.** `experiments/scripts/point_metrics.py`, sha256 **`16830081b374b6e9222223d2f10b859b8a790d627adf23b865cab00a2e8023b1`**.
Entry 9 pinned `ddc1ccca…`. The only change is two lines in `SPLIT_FILES`, which name `workload-v2-validation.json` and
`workload-v2-test.json` as `validation` and `test`. The reason: the split names of `v2`; counting unchanged. Every other
file an entry pins is equal to its pin today (checked 2026-11-16): `select_point.py` (Entry 11), `reuse_oracle.py`
(Entry 18), the judge's prompt and reference prompt, `retrieve.py`, the scope cases, `scope-calibrate.json` and the
noise floor's `floor.json`.

**The end-to-end run.** `2026-11-16T20-16-46_cfg4_v2-smoke-explore` (configuration 4, mutation off, gate off, scope arm
off, capacity 346) replayed all 1,385 validation queries, `admissible: true`, judged with 0 unparsed. It is a functional
check of the `v2` pipeline, not a look at any pre-registered contrast; its counts are in the trail.

## Entry 20 — 2026-11-18 00:53 +0700 — `point_metrics.py` labels configuration 3′ as `3p` (item 6.0)

Written after item 6.0 built the paths of the five configurations and before the sweep of item 6.2 runs. Item 6.0 of
`super-plan.md`; trail `docs/work/2026-11-17-config-selection/`; ADR-034 and ADR-036. It cites Entries 9–19 and edits none
of them. Counts and hashes only: no question, answer or evidence text is in this entry. Every number is `citable: no`.

**The code.** `experiments/scripts/point_metrics.py`, sha256 **`dc63268ffb291293342acd0943c8c7d7e14b0814af6d8ad6e4afbe59c61c52eb`**. Entry 19 pinned
`16830081b374b6e9222223d2f10b859b8a790d627adf23b865cab00a2e8023b1`. The only change is one label: `config_label` gives
`"3p"` when a manifest's `arms.config_id` is 3 and `arms.search_scope` is `product`, and `str(config_id)` otherwise, as it
did before. Counting is unchanged: a′, absolute M08, M20, the layers, the slices and every correction are as Entry 9 and
Entry 19 say.

**The reason.** Configuration 3 (similarity over the whole cache) and configuration 3′ (similarity within the product) are
both `config_id` 3 in a record, and only `search_scope` tells them apart (`interfaces.md` v0.39). `select_point.py` builds
one frontier per `config` label and reads `"3p"` as the second baseline (Entry 11, ADR-034). With the label `"3"` for both,
the runs of two baselines would be pooled into one frontier and print a plausible number. Pinned by
`experiments/tests/test_point_metrics_3p.py`, which also shows that a manifest from before item 6.0 (no `search_scope`)
reads as it always did, so none of the seven earlier runs changes its label.

**The other pinned files** are equal to their pins today (checked 2026-11-18): `select_point.py` (Entry 11, `9d0b6dcd…`),
`reuse_oracle.py` (Entry 18, `a41616a6…`), the judge's prompt (`5e827704…`) and the reference prompt (`3e224f45…`),
`retrieve.py` (`22ddbce2…`), the scope cases `contracts/scope/cases.json` (`33483c22…`), `scope-calibrate.json`
(`ca1611e4…`), the noise floor's `floor.json` (`ca82488e…`), `data/v2-freeze.json` (`721d1c49…`) and the two `v2`
reference sets' `index.jsonl` (`7f2403b1…`, `506d96ff…`). Entries 9–14 still hash to `entries-9-14.sha` (`5e6dc968…`).
