# The read of 60 rows (done condition 6)

Written by `make workload-author-score` from the marked sheet (gitignored); counts only. A Claude agent with no build context marked it, so it is **not an independent check**. The breaks are reported, never gated.
Sample: the same number of kept rows from each department (one more from the first few departments in hash order when the count does not divide), each department's rows first in `sha256(SEED:author-read:<key>)` order.

| Type | Kept rows | Read | Rule broken | Not a shopper's question |
| :--- | ---: | ---: | ---: | ---: |
| seed | 452 | 9 | 0 | 0 |
| para | 1083 | 31 | 3 | 1 |
| lookalike | 175 | 9 | 1 | 0 |
| swap | 55 | 2 | 0 | 0 |
| d | 295 | 5 | 0 | 0 |
| cell | 152 | 4 | 0 | 0 |
| **all** | 2212 | 60 | 4 | 1 |

Rows breaking their rule: 4 of 60. Reported, not gated.

Notes stay on the sheet: they may quote PQA text.
