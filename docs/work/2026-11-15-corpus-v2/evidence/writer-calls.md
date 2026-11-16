# The writer's judgment calls, and the main session's rulings (rounds of step 5.6 on)

The writer is `claude-opus-5-5` (an executor subagent), as for `v1`'s 4,063 rows. Rulings are the main session's,
under the author's delegation of 2026-11-15. `rules-v2.md` is never edited (it is committed, `79fcfe4`); a ruling
applies the rules as written. Counts and task keys only.

## Round `label` (5.6, 2026-11-15)

| # | The writer's call | Ruling |
| :---: | :--- | :--- |
| 1 | R2: a record naming a brand or series answers a question about one model of it (e.g. a record's brand vs a model of that brand) | **Not accepted.** R2: "with no outside knowledge", "Unsure → not answerable". A brand or series settles a model only if the record says all models. The imported labels cannot change (import never overwrites), so the blind `check` round (5.8) labels by the strict reading, and a disagreement drops the query (R2's designed check). The dropped count is reported in 5.8 |
| 2 | R9: `same` when one answer text is right for both questions, even across models; `different` when each names its own | Accepted: the rule's "one answer" vs "two answers" |
| 3 | R7(a): a warranty question with no region in a split family (gaming, mattresses, monitors) → `ambiguous`; on unsplit cameras / tablets, service-abroad questions → `not_covered`, a plain "US warranty?" → the document with shape `term` | Accepted |
| 4 | R7(a): a question mixing a policy part with a product or order part goes by its policy part; spare-part purchases → `not_policy` | Accepted |
| 5 | R1: no condition words in short names; a size or variant word separates same-title products | Accepted |

**Read beyond the sheet.** For `policy` tasks the writer read the 13 new policy documents to learn their `doc_id`s and
section names (§1 says a sheet is all the writer reads). For labels this only assigns a document, so it stands. From
the `write` round on, the writer reads no policy text: a policy cell's wording comes from the sheet (R7, R11), so
document text in context could pull the query's words toward the document's (W8's concern, on the query side).

**Helpers.** `scripts/view.py` (prints a sheet briefly) and `scripts/mkrows.py` (turns the writer's notes into a rows
file and pre-checks shape; it never changes a value). The import's checks stay the authority. Relabel sheets went to
a `relabel/` subfolder of the scratch directory so the first-pass sheets were not overwritten. The 18 relabels are
not independent (written minutes after the labels); relabels are reported, never used.

## Round `write` (5.7, 2026-11-15 and 16)

1,446 tasks in 22 imports, 0 rejected, model `claude-opus-5-5`. The writer read the sheets only (cell sheets: the
headers and the real pool questions, not the section text). A usage limit stopped it after sheet 07; it resumed on
2026-11-16 from sheet 08 with the same context. Helpers `scripts/wview.py`, `scripts/mkwrite.py`, `scripts/run.sh`
(pre-checks only; the import is the authority).

| # | The writer's call (task keys in its report) | Ruling |
| :---: | :--- | :--- |
| 1 | Four seeds have the same original text as another seed on the same product (gaming 58236 / 58239 and 59165 / 59167, mattresses 76023 / 76013, monitors 36941 / 36945); each was given a new Tier-1 form ("this <name>", or without "the") | **Accepted, recorded.** A unit is a pair of products (`rules-v2.md` §6), so both clusters sit in one split: no cross-split leak. The effect is one repeated question within a product, like real repeat traffic; the gate's G3 / W run on the build |
| 2 | Multi-sentence or garbled originals merged or repaired into one question, no fact added (R3) | Accepted |
| 3 | A cut-off original (161830) completed to match its twin (161808) | Accepted: the words come from the twin, not new facts |
| 4 | "refurbished" kept in a gaming seed | Accepted: G5 governs documents; a spec seed is not condition-checked |
| 5 | R10 (v2): "laptop" became the product's short name | Accepted |
| 6 | Lookalikes with a non-yes/no answer, some changing more than a few words | Accepted, noted: a less similar lookalike is a weaker trap, not a wrong one. B-within's reach is measured on the build |
| 7 | D questions on products whose own record states another return or warranty term (4 named); by R8 the answer is the policy document's term | **Accepted, as `v1`:** ADR-012 kept the products whose titles contradict a policy document (the author's decision). The data card says so for `v2` too |
| 8 | Both `except` cells of the gaming warranty pair take the one fitting real question, about an SSD in an Xbox, though the cell's products are games | **Accepted, recorded.** R11 as committed makes a fitting real question binding, and the import enforces it. Two queries of about 2,860 read oddly; the `check` round may drop them |
| 9 | Twin cells use one source on both sides; condition named "US / international version" (gaming) and "US / international model" (mattresses, monitors) | Accepted: W5's minimal-pair idea, on the query side |
| 10 | D questions take one form, a product fact joined with a term question | Accepted |

## Round `check` (5.8, 2026-11-16)

1,761 tasks in 16 imports (blind 1,126, swap 635), 0 rejected, model `claude-opus-5-5`, a new executor. It read the
check sheets, `rules-v2.md`, `build_workload.py`'s code and `v1`'s `build.md` (drop counts only), and not the earlier
sheets, rows or `model-layer.jsonl`. Helpers `scripts/sheet.py`, `scripts/cview.py`, `scripts/mkcheck.py`,
`scripts/run_check.sh`. Its full notes (task keys) are in the session scratch, not in the trail.

**Blind, not fully.** A swap line shows the first product's pass-1 seed answer (R6's design, as in `v1`). When that
product's own `blind` tasks came on a later sheet, the writer had already seen that answer. The same exposure was in
`v1`. It is reported in ADR-035, not fixed.

| # | The writer's call (row refs in its report) | Ruling |
| :---: | :--- | :--- |
| 1 | R2 strict: a brand, series, family or alias does not settle one model → not answerable (about 40 rows) | Accepted: round `label` ruling 1, applied |
| 2 | A record that states a fact for every listed brand answers it for a model of that brand (8 rows, cameras); a model named with an extra descriptor is the named model (2 rows) | Accepted: the record states the fact for the whole brand, the exception in ruling `label` 1 |
| 3 | A category does not settle one member → not answerable; a rule stated for the whole kind → answerable | Accepted: the same reading as 1 and 2 |
| 4 | An item missing from an "includes" list → not answerable | Accepted: R2, "Unsure → not answerable" |
| 5 | A two-part question with one half not in the record, and "easy?", "all models?", "how many years?" with no stated fact → not answerable | Accepted |
| 6 | "Best" with one route named → that route; two routes and none called best → not answerable | Accepted: the plain reading |
| 7 | Plain-meaning readings taken as stated (about 60 rows); an inference from an opposite type → not answerable | Accepted, not checked row by row: the read of 60 (5.11) samples them |
| 8 | An "only" or "exclusively" list settles every other value as No (23 blind, 4 swaps) | Accepted: R2, a yes / no question the record settles either way |
| 9 | A record that contradicts itself: a CPU → not answerable; two focus distances → the feature value; two native resolutions → the spec value | **Partly accepted.** By the strict reading, two stated values do not settle the fact, so the CPU call is right. The other 3 rows cannot change (import never overwrites); recorded, at most 3 queries |
| 10 | Swap `same_answer`: both Yes (or both No) with different details → same; with no polarity, a different value or mechanism → different | Accepted: §8's polarity rule decides first, and the mark agrees with it |
| 11 | A fact whose only field has under 3 words cannot carry evidence → not answerable (1 row) | Accepted, noted: a format limit, not a reading |

The build stopped at 5.10 (25 R12 probes cross the splits; B-cross under its floor). The cause and the fix are in
`design.md` §4.
