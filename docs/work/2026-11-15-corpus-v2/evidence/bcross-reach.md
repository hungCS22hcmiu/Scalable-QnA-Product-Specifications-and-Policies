# B-cross reach (item 6.0b, plan step 14.3)

Counts only. Built by `evidence/scripts/e4_files.py` from `data/workload-v2.json` and the existing
query vectors; no model was loaded. `citable: no`.

Reach is a B-cross probe whose query cosine with its `pair_of` query is at least 0.85.

| split | B-cross | v1 | new | reach v1 | reach new | reach all | floor | corpus max (title cosine) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| validation | 26 | 11 | 15 | 0 | 1 | 1 | 20 | 4 |
| test | 29 | 11 | 18 | 0 | 1 | 1 | 20 | 4 |

Median query cosine with the `pair_of` query, new probes: validation 0.76, test 0.79.

**The corpus maximum** is R12's *Reach* measure: ordered same-leaf product pairs at title cosine >= 0.85 where the first has a kept spec seed, counted in the second's split (`bcross_corpus_max`).

**The query-cosine recount was dropped** (design.md §4, the author's decision of 2026-11-16): it needs an embed run and cannot add a probe. The corpus maximum above is the title-cosine one, so `floors` asks for min(20, corpus max) probes at reach, and they fall short of it.

The shortfall is accepted as measured, not tuned (design.md §4). The split follows the merge of design.md §4, option (e): each new name-swap probe and its seed are in one split, so no pair crosses.
