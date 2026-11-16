# The separate read of the 13 new policy documents (plan step 3.5, done condition 4)

2026-11-15. A fresh Claude agent, with no build context, read the writing rules (`docs/work/2026-10-20-policy-documents/
design.md` §2–§4, W1–W9), `evidence/terms-v2.md` and the 13 new documents only, and edited nothing. **It is not an
independent check** (the same model family wrote the documents); the author does not read them (the author's decision,
2026-11-15). ADR-035 and `data-card.md` say so.

Result: 13 documents read, 22 finding lines (32 counted per document), 0 documents clean. Everything it checked
mechanically passed: schema, `doc_id`, titles, `terms` forms, length (580–710 words), the main term in the opening,
no other digits, no brand or model, ASCII, and no value word of the sibling (W4 region).

## How each finding is closed

**The rule (the main session, before any fix):** the 13 new documents follow `v1`'s 12 accepted documents, so the 25 are
written alike. A finding that `v1`'s documents share, checked by script on `data/policies-v1/`, is **answered**, not
fixed. Changing text only to change how the support gate scores a pair would also break W8. A finding with no `v1`
precedent is **fixed**.

| # | Documents | Finding (short) | Status | Why |
| :---: | :--- | :--- | :--- | :--- |
| 1 | return-mattresses | "time to try a mattress at home": an invented home trial | **fixed**: clause deleted | No precedent. Target's term covers unopened items; a trial is not a term (design §3.4) |
| 2 | return-mattresses | "do not need to roll up or compress the mattress": packaging talk | **fixed**: sentence deleted | It implies an opened mattress comes back. (`v1`'s laptops and electronics returns mention the original carton, so the carton alone would be answered) |
| 3 | return-mattresses | "floor samples cannot be sent back" | answered | `v1`'s furniture return and warranty documents say the same |
| 4 | the 5 returns | "not accepted" outside `terms` | answered | Every `v1` return document says "not accepted" (1–2 times) |
| 5, 6 | warranty-cameras, -tablets | "parts and labor included" | answered | `v1`'s electronics warranty says the same |
| 7 | warranty-cameras, -tablets | "not covered" outside `terms` | answered | `v1`'s electronics, laptops and furniture warranties each say "not covered" |
| 8, 9 | warranty-gaming-domestic, -monitors-domestic | "not covered" in a domestic document | answered | `v1`'s phones-domestic says it too. Removing it to change the support gate's score on the pair would break W8 |
| 10–14 | mattresses and gaming pairs, both sides | "the first days after delivery / purchase" | answered | `v1`'s phones pair has it on both sides |
| 15 | warranty-monitors-international | "faults that appear in the first days after purchase", absent from its domestic sibling | **fixed**: clause deleted | No precedent: `v1`'s phones pair has it on both sides, so this one breaks W5 |
| 16–18 | the 3 international warranties | "a repair by anyone other than an approved service center is not covered either" | answered | `v1`'s phones-international has the same sentence, word for word |
| 19 | the 3 international warranties | a reply "within a few business days" | answered | `v1`'s phones-international says the same; every `v1` document names business days |
| 20–22 | the 3 region pairs | not minimal pairs: other headings, about half the words shared per section | answered | `v1`'s phones region pair has the same shape (other headings; 43/73, 48/70, 41/73 words shared). A "not covered" document cannot keep the claim and coverage text of its sibling, so W5 is read as `v1` read it for this axis. `v1`'s packaging pairs stay near-identical, and so do the new returns (unsplit) |

The three fixes are made in batch D (plan: "3.5's fixes"), then `DATASET_VERSION=v2 make policy-check`, a fresh
`data/v2/` (`corpus-assemble`), `evidence/policies-v2.sha` and `evidence/containment.txt` are redone.

## Not checked by the reader

Outside its allowed files: `category` against `build_pqa.LEAVES`, the chunk-0 boundary, and the §5 word lists.
`make policy-check` checks all three (pass, 2026-11-15).
