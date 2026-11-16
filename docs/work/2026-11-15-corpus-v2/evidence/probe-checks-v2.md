# Carried measurements — v2

Written by `evidence/scripts/probe_checks_v2.py` (a copy of item 3.6's `tools/probe_checks.py`).
Counts only: no qa_id, no question text, no asin.
Recorded, not acted on. U10 and the sibling rate are on validation only (ADR-012).

## Evidence spans (U4)

| what | n |
| :--- | ---: |
| located | 1678 |
| located, over more than one chunk | 197 |

## Retrieved-set sizes (beside G1)

**validation**

| size | scoped | unscoped |
| :--- | ---: | ---: |
| 1 | 200 | 0 |
| 2 | 175 | 0 |
| 3 | 228 | 0 |
| 4 | 198 | 0 |
| 5 | 584 | 1385 |

**test**

| size | scoped | unscoped |
| :--- | ---: | ---: |
| 1 | 231 | 0 |
| 2 | 216 | 0 |
| 3 | 233 | 0 |
| 4 | 157 | 0 |
| 5 | 537 | 1374 |

## U12 (a): J(scoped top-k, partner's scoped top-k), per probe

**validation**

| probe kind | n | no partner | 0 | (0, 0.2] | (0.2, 0.5] | (0.5, 1) | 1 | median |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| condition-department | 16 | 0 | 0 | 0 | 0 | 12 | 4 | 0.667 |
| name-swap | 20 | 0 | 20 | 0 | 0 | 0 | 0 | 0.000 |
| name-swap-same | 6 | 0 | 6 | 0 | 0 | 0 | 0 | 0.000 |
| natural | 12 | 0 | 0 | 0 | 0 | 0 | 12 | 1.000 |
| policy-condition | 40 | 0 | 0 | 0 | 34 | 6 | 0 | 0.429 |
| policy-kind | 12 | 0 | 1 | 4 | 4 | 3 | 0 | 0.286 |
| policy-region | 36 | 0 | 0 | 1 | 9 | 15 | 11 | 0.667 |
| spec-attribute | 96 | 0 | 0 | 0 | 1 | 5 | 90 | 1.000 |

**test**

| probe kind | n | no partner | 0 | (0, 0.2] | (0.2, 0.5] | (0.5, 1) | 1 | median |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| name-swap | 25 | 0 | 25 | 0 | 0 | 0 | 0 | 0.000 |
| name-swap-same | 4 | 0 | 4 | 0 | 0 | 0 | 0 | 0.000 |
| natural | 14 | 0 | 0 | 0 | 0 | 0 | 14 | 1.000 |
| policy-condition | 80 | 0 | 0 | 0 | 40 | 22 | 18 | 0.600 |
| policy-kind | 12 | 0 | 0 | 4 | 8 | 0 | 0 | 0.250 |
| policy-region | 36 | 0 | 0 | 1 | 4 | 14 | 17 | 0.800 |
| spec-attribute | 79 | 0 | 0 | 0 | 0 | 3 | 76 | 1.000 |

## U12 (b): do a probe's evidence span and its partner's share a chunk

`no span`: a policy cell has none, or the span was not found. The per-probe flags are in a
gitignored file; their sha256 is `f9fc195e156831c2b3878f04d7d5dc5e47d8daa592bc62ba9cdd98f58c6612f7`.

**validation**

| probe kind | share a chunk | disjoint | no span |
| :--- | ---: | ---: | ---: |
| condition-department | 0 | 0 | 16 |
| name-swap | 0 | 20 | 0 |
| name-swap-same | 0 | 6 | 0 |
| natural | 10 | 2 | 0 |
| policy-condition | 0 | 0 | 40 |
| policy-kind | 0 | 0 | 12 |
| policy-region | 0 | 0 | 36 |
| spec-attribute | 55 | 41 | 0 |

**test**

| probe kind | share a chunk | disjoint | no span |
| :--- | ---: | ---: | ---: |
| name-swap | 0 | 25 | 0 |
| name-swap-same | 0 | 4 | 0 |
| natural | 10 | 4 | 0 |
| policy-condition | 0 | 0 | 80 |
| policy-kind | 0 | 0 | 12 |
| policy-region | 0 | 0 | 36 |
| spec-attribute | 49 | 30 | 0 |

Probes whose flag is `null` (no span on one side), by cause. A policy cell, a D query and an
unanswerable seed have no span by design.

| cause | probes |
| :--- | ---: |
| own none by design (policy cell) | 232 |

## U11: is the seed's evidence chunk in the top-k

**validation**

| what | n |
| :--- | ---: |
| seeds with an evidence span | 179 |
| span located | 179 |
| any chunk of the span in the scoped top-k | 178 |
| all chunks of the span in the scoped top-k | 174 |
| any chunk of the span in the unscoped top-k | 132 |
| all chunks of the span in the unscoped top-k | 122 |
| span over more than one chunk | 21 |

**test**

| what | n |
| :--- | ---: |
| seeds with an evidence span | 164 |
| span located | 164 |
| span over more than one chunk | 18 |
| any chunk of the span in the scoped top-k | 163 |
| all chunks of the span in the scoped top-k | 163 |
| any chunk of the span in the unscoped top-k | 127 |
| all chunks of the span in the unscoped top-k | 119 |

## U10: `policy_frac` of the retrieval, validation only

**policy queries** (n = 278)

| policy_frac | n |
| :--- | ---: |
| 0.0 | 8 |
| 0.25 | 4 |
| 0.333 | 4 |
| 0.4 | 7 |
| 0.5 | 10 |
| 0.6 | 23 |
| 0.667 | 11 |
| 0.75 | 26 |
| 0.8 | 185 |

| band | SPEC | MIXED | POLICY |
| :--- | ---: | ---: | ---: |
| default, collapsed (Lo = Hi = 0.20) | 8 | 0 | 270 |
| candidate [0.20, 0.60) | 8 | 25 | 245 |

**D queries (a product and a policy)** (n = 153)

| policy_frac | n |
| :--- | ---: |
| 0.0 | 16 |
| 0.2 | 5 |
| 0.25 | 13 |
| 0.333 | 17 |
| 0.4 | 5 |
| 0.5 | 33 |
| 0.6 | 16 |
| 0.667 | 10 |
| 0.75 | 14 |
| 0.8 | 24 |

| band | SPEC | MIXED | POLICY |
| :--- | ---: | ---: | ---: |
| default, collapsed (Lo = Hi = 0.20) | 16 | 0 | 137 |
| candidate [0.20, 0.60) | 16 | 73 | 64 |

**product-only queries** (n = 954)

| policy_frac | n |
| :--- | ---: |
| 0.0 | 938 |
| 0.25 | 1 |
| 0.333 | 1 |
| 0.5 | 11 |
| 0.6 | 1 |
| 0.667 | 1 |
| 0.75 | 1 |

| band | SPEC | MIXED | POLICY |
| :--- | ---: | ---: | ---: |
| default, collapsed (Lo = Hi = 0.20) | 938 | 0 | 16 |
| candidate [0.20, 0.60) | 938 | 13 | 3 |

## Sibling rate, validation only

| what | n |
| :--- | ---: |
| twin records | 56 |
| top-k holds a chunk of its own document | 56 |
| top-k holds a chunk of the other twin's document | 51 |
| top-k holds both | 51 |
| top-k holds the other twin's document and not its own | 0 |

## Policy terms against the gateway's numeric unit list

| what | n |
| :--- | ---: |
| policy terms | 26 |
| terms read by a listed unit | 21 |
| terms read by a currency symbol | 1 |
| terms without a number | 4 |

