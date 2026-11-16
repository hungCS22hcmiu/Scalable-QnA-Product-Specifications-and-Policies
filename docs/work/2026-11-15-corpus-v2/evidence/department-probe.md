# Department probe (item 6.0b, plan steps 2.1-2.2)

Counts only. No PQA text. Run on 2026-11-15, `citable: no`.

Rule: ADR-011's eligibility rule, unchanged (`select_pqa.tally`: R2, the dynamic and carrier filters, 5-50 kept questions, at least 5 R2-answerable, at least one near-duplicate pair). A department passes at 25 or more eligible products over its leaves. Candidates are taken in design 3.3's fixed order, and downloading stops once six pass.

## Result

| # | Department | Leaves (eligible) | Eligible total | Result |
| :-: | :--- | :--- | ---: | :--- |
| 1 | `wearables` | `smartwatches` (111), `activity_&_fitness_trackers` (57) | 168 | pass |
| 2 | `cameras` | `slr_camera_lenses` (28), `sports_&_action_video_cameras` (18) | 46 | pass |
| 3 | `mattresses` | `mattresses` (18), `bed_frames` (18) | 36 | pass |
| 4 | `printers` | `inkjet_printers` (18) | 18 | fail: 18 eligible, below 25 |
| 5 | `gaming` | `consoles` (40), `games` (241) | 281 | pass |
| 6 | `apparel` | `fashion_sneakers` (18), `jeans` (8) | 26 | pass |
| 7 | `tablets` | `tablets` (60) | 60 | pass |

Six pass: `wearables`, `cameras`, `mattresses`, `gaming`, `apparel`, `tablets`. `printers` failed (one leaf, 18 eligible). `home-security` (8) and `monitors` (9) were not downloaded.

## The drop at the terms step (2026-11-15, plan step 11.1)

`wearables` and `apparel` failed the terms step (`terms-v2.md`): no primary warranty source by `v1`'s maker rule (321OU and Odema publish none). The author decided to follow the rule, so both are dropped and the next candidates in design 3.3's order are probed: `home-security`, then `monitors`. Their four leaves (`smartwatches`, `activity_&_fitness_trackers`, `fashion_sneakers`, `jeans`) leave `V2_NEW_LEAVES` and `V2_PROBE_PINS`. The raw files stay in `data/raw/pqa/`, unpinned. The tables below keep the first probe's counts as they were taken.

## The funnel per leaf

The first step a product fails is where it is counted (`select_pqa.STEPS`). `in` = products in the leaf; `elig` = eligible.

| Leaf | Department | in | titled | bullets | no_warranty_term | consistent | cap | answerable | pair | elig |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `smartwatches` | `wearables` | 8,611 | 0 | 2,589 | 693 | 4 | 3,236 | 1,644 | 334 | 111 |
| `activity_&_fitness_trackers` | `wearables` | 6,388 | 0 | 1,082 | 1,057 | 3 | 2,522 | 1,326 | 341 | 57 |
| `slr_camera_lenses` | `cameras` | 2,734 | 0 | 506 | 376 | 8 | 1,086 | 716 | 14 | 28 |
| `sports_&_action_video_cameras` | `cameras` | 2,536 | 0 | 539 | 340 | 1 | 972 | 552 | 114 | 18 |
| `mattresses` | `mattresses` | 6,567 | 0 | 478 | 2,567 | 4 | 2,444 | 1,010 | 46 | 18 |
| `bed_frames` | `mattresses` | 4,669 | 0 | 400 | 1,037 | 3 | 2,248 | 922 | 41 | 18 |
| `inkjet_printers` | `printers` | 1,288 | 0 | 216 | 125 | 0 | 555 | 333 | 41 | 18 |
| `consoles` | `gaming` | 1,402 | 0 | 468 | 99 | 0 | 491 | 265 | 39 | 40 |
| `games` | `gaming` | 25,093 | 7 | 8,892 | 62 | 7 | 10,591 | 5,009 | 284 | 241 |
| `fashion_sneakers` | `apparel` | 57,748 | 1 | 23,171 | 163 | 20 | 33,242 | 1,111 | 22 | 18 |
| `jeans` | `apparel` | 38,008 | 0 | 6,360 | 59 | 74 | 30,187 | 1,284 | 36 | 8 |
| `tablets` | `tablets` | 6,840 | 1 | 1,184 | 1,068 | 7 | 2,634 | 1,674 | 212 | 60 |

## The pool counts for `PROBE_PINS` (plan step 2.4)

`capped` and `adr002` are the probe's two pool rules (design 2.6 of the 3.2 selection), counted on the same pass. They become the new leaves' `V2_PROBE_PINS` entries, so a later change in the filters shows as a miss.

| Leaf | capped | adr002 | dynamic dropped | carrier dropped |
| :--- | ---: | ---: | ---: | ---: |
| `smartwatches` | 883 | 571 | 1,074 | 13,649 |
| `activity_&_fitness_trackers` | 598 | 400 | 657 | 386 |
| `slr_camera_lenses` | 536 | 406 | 930 | 9 |
| `sports_&_action_video_cameras` | 234 | 154 | 540 | 72 |
| `mattresses` | 580 | 316 | 1,374 | 22 |
| `bed_frames` | 413 | 260 | 453 | 15 |
| `consoles` | 255 | 155 | 2,127 | 102 |
| `games` | 2,943 | 2,314 | 3,156 | 732 |
| `fashion_sneakers` | 336 | 229 | 957 | 44 |
| `jeans` | 279 | 242 | 460 | 6 |
| `tablets` | 723 | 505 | 2,930 | 15,143 |

## The files

Size and sha256 of each downloaded file are pinned in `build_pqa.V2_NEW_LEAVES` (passing departments only). The parse pins (records, products, skipped, `question_type`, `answer_aggregated`, `prose_median_chars`) come from a separate counting script, not from the builder's parser, so Stop 3 compares two implementations. `printers` was downloaded (134,353,943 bytes), probed and removed from the list.

| Leaf | Bytes | Products |
| :--- | ---: | ---: |
| `smartwatches` | 336,801,174 | 8,611 |
| `activity_&_fitness_trackers` | 275,062,405 | 6,388 |
| `slr_camera_lenses` | 88,400,141 | 2,734 |
| `sports_&_action_video_cameras` | 144,038,367 | 2,536 |
| `mattresses` | 152,793,447 | 6,567 |
| `bed_frames` | 77,113,272 | 4,669 |
| `inkjet_printers` | 134,353,943 | 1,288 |
| `consoles` | 77,977,101 | 1,402 |
| `games` | 241,697,772 | 25,093 |
| `fashion_sneakers` | 90,896,757 | 57,748 |
| `jeans` | 85,768,704 | 38,008 |
| `tablets` | 367,319,312 | 6,840 |

## Notes

- `apparel` passes by one product: `fashion_sneakers` 18 and `jeans` 8 give 26. `jeans` is short for its quota of 12, so fallback step 1 applies (design 3.3): `fashion_sneakers` takes 4 more, 17 in all.
- `tablets` has one leaf, so its 25 come from that leaf.
- The terms step (design 3.4, plan step 3.1) is the main session's. A department it rejects is dropped from `V2_NEW_LEAVES` and the next candidate is probed.

Scripts (added by the main session, 2026-11-15): the parse-pin count, the probe, the dry selection and the duplicate check are in `evidence/scripts/`. The duplicate check found 0 products eligible in two leaves, so no product is drawn twice.

## The replacement candidates (plan step 11.2, 2026-11-15, `citable: no`)

Same rule (ADR-011, unchanged), same probe script (`evidence/scripts/probe.py`), taken in design 3.3's order. Stops 0-3 of the builder passed on both departments' files before the funnel ran.

| # | Department | Leaves (eligible) | Eligible total | Result |
| :-: | :--- | :--- | ---: | :--- |
| 8 | `home-security` | `home_security_systems` (40), `dome_cameras` (51) | 91 | pass |
| 9 | `monitors` | `monitors` (77), `video_projectors` (29) | 106 | pass |

Both pass, so the six are `cameras`, `mattresses`, `gaming`, `tablets`, `home-security`, `monitors`. Both are still subject to the terms step (3.1).

| Leaf | Department | in | titled | bullets | no_warranty_term | consistent | cap | answerable | pair | elig |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `home_security_systems` | `home-security` | 5,040 | 0 | 913 | 495 | 1 | 2,366 | 1,008 | 217 | 40 |
| `dome_cameras` | `home-security` | 5,174 | 0 | 933 | 1,285 | 3 | 1,838 | 822 | 242 | 51 |
| `monitors` | `monitors` | 6,246 | 0 | 811 | 968 | 25 | 2,494 | 1,608 | 263 | 77 |
| `video_projectors` | `monitors` | 4,633 | 0 | 795 | 1,263 | 2 | 1,596 | 809 | 139 | 29 |

Pool counts for `V2_PROBE_PINS`:

| Leaf | capped | adr002 | dynamic dropped | carrier dropped |
| :--- | ---: | ---: | ---: | ---: |
| `home_security_systems` | 324 | 238 | 1,152 | 1,919 |
| `dome_cameras` | 376 | 210 | 1,068 | 570 |
| `monitors` | 650 | 529 | 1,288 | 124 |
| `video_projectors` | 347 | 176 | 929 | 151 |

Files (size from the bucket's Content-Length, equal to the bytes on disk; sha256 in `build_pqa.V2_NEW_LEAVES`; the parse pins were counted by `evidence/scripts/count_pins.py`, not by the builder):

| Leaf | Bytes | Products | Records parsed | Skipped |
| :--- | ---: | ---: | ---: | ---: |
| `home_security_systems` | 203,914,292 | 5,040 | 92,906 | 1 |
| `dome_cameras` | 319,608,519 | 5,174 | 121,521 | 0 |
| `monitors` | 281,321,641 | 6,246 | 170,528 | 1 |
| `video_projectors` | 243,675,719 | 4,633 | 106,685 | 0 |

## The drop of `home-security` (plan step 12.1, 2026-11-15)

`home-security` failed the terms step: its maker by the rule, HDView, has no primary warranty source (`terms-v2.md`).
The nine candidates are used up, and the author accepted 9 departments (4 of `v1`, 5 new: cameras, mattresses, gaming,
tablets, monitors). `home_security_systems` and `dome_cameras` leave `V2_NEW_LEAVES` and `V2_PROBE_PINS`. Their two raw
files stay on disk, unpinned. Their probe rows above stay as the record.
