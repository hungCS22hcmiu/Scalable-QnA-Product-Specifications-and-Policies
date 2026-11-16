# Build report — item 6.0b (written by `make workload-build`)

## whole

- records 2759 · K 2759 · capacity 690 · unanswerable 218 · minimal-pair twins 136 · trap fraction 0.1733
- strata {'A': 1659, 'B-cross': 55, 'B-within': 433, 'C': 317, 'D': 295}
- probe kinds {'condition-department': 16, 'name-swap': 45, 'name-swap-same': 10, 'natural': 26, 'none': 2271, 'policy-condition': 120, 'policy-kind': 24, 'policy-region': 72, 'spec-attribute': 175}
- departments {'cameras': 281, 'electronics': 226, 'furniture': 326, 'gaming': 280, 'laptops': 338, 'mattresses': 281, 'monitors': 340, 'phones': 384, 'tablets': 303} · axes {'grade': 46, 'none': 2389, 'packaging': 180, 'region': 144}
- roles {'d': 295, 'natural': 108, 'paraphrase': 1304, 'probe': 488, 'seed': 564} · origins {'claude': 1983, 'pqa': 586, 'pqa-template': 190}

## validation

- records 1385 · K 1385 · capacity 346 · unanswerable 88 · minimal-pair twins 56 · trap fraction 0.1675
- strata {'A': 828, 'B-cross': 26, 'B-within': 212, 'C': 166, 'D': 153}
- probe kinds {'condition-department': 16, 'name-swap': 20, 'name-swap-same': 6, 'natural': 12, 'none': 1147, 'policy-condition': 40, 'policy-kind': 12, 'policy-region': 36, 'spec-attribute': 96}
- departments {'cameras': 142, 'electronics': 105, 'furniture': 154, 'gaming': 148, 'laptops': 162, 'mattresses': 123, 'monitors': 201, 'phones': 201, 'tablets': 149} · axes {'grade': 22, 'none': 1209, 'packaging': 82, 'region': 72}
- roles {'d': 153, 'natural': 42, 'paraphrase': 671, 'probe': 238, 'seed': 281} · origins {'claude': 1007, 'pqa': 277, 'pqa-template': 101}

## test

- records 1374 · K 1374 · capacity 344 · unanswerable 130 · minimal-pair twins 80 · trap fraction 0.179
- strata {'A': 831, 'B-cross': 29, 'B-within': 221, 'C': 151, 'D': 142}
- probe kinds {'name-swap': 25, 'name-swap-same': 4, 'natural': 14, 'none': 1124, 'policy-condition': 80, 'policy-kind': 12, 'policy-region': 36, 'spec-attribute': 79}
- departments {'cameras': 139, 'electronics': 121, 'furniture': 172, 'gaming': 132, 'laptops': 176, 'mattresses': 158, 'monitors': 139, 'phones': 183, 'tablets': 154} · axes {'grade': 24, 'none': 1180, 'packaging': 98, 'region': 72}
- roles {'d': 142, 'natural': 66, 'paraphrase': 633, 'probe': 250, 'seed': 283} · origins {'claude': 976, 'pqa': 309, 'pqa-template': 89}

## validation: what a run sees

- skew 0.8: traffic by stratum {'A': 0.6059, 'B-cross': 0.0158, 'B-within': 0.1599, 'C': 0.1165, 'D': 0.102}
  by probe kind {'condition-department': 0.0065, 'name-swap': 0.0132, 'name-swap-same': 0.0026, 'natural': 0.0118, 'none': 0.8244, 'policy-condition': 0.0203, 'policy-kind': 0.0049, 'policy-region': 0.0595, 'spec-attribute': 0.0568}
  LRU (3000 requests, capacity 346): Tier-1 hit rate 0.5387, misses with a cached cluster-mate 495, probe encounters {'condition-department': 3, 'name-swap': 4, 'name-swap-same': 1, 'policy-condition': 6, 'policy-kind': 4, 'policy-region': 10, 'spec-attribute': 20}
- skew 1.1: traffic by stratum {'A': 0.6288, 'B-cross': 0.0109, 'B-within': 0.1706, 'C': 0.1055, 'D': 0.0842}
  by probe kind {'condition-department': 0.0032, 'name-swap': 0.0097, 'name-swap-same': 0.0012, 'natural': 0.0109, 'none': 0.8185, 'policy-condition': 0.0117, 'policy-kind': 0.0024, 'policy-region': 0.1003, 'spec-attribute': 0.0421}
  LRU (3000 requests, capacity 346): Tier-1 hit rate 0.7753, misses with a cached cluster-mate 214, probe encounters {'name-swap': 2, 'natural': 2, 'policy-condition': 7, 'policy-kind': 3, 'policy-region': 4, 'spec-attribute': 9}
- skew 1.4: traffic by stratum {'A': 0.6702, 'B-cross': 0.0058, 'B-within': 0.1787, 'C': 0.0859, 'D': 0.0595}
  by probe kind {'condition-department': 0.0011, 'name-swap': 0.0054, 'name-swap-same': 0.0004, 'natural': 0.0076, 'none': 0.8155, 'policy-condition': 0.005, 'policy-kind': 0.0008, 'policy-region': 0.1382, 'spec-attribute': 0.0261}
  LRU (3000 requests, capacity 346): Tier-1 hit rate 0.902, misses with a cached cluster-mate 64, probe encounters {'policy-condition': 1, 'policy-kind': 2, 'policy-region': 2, 'spec-attribute': 2}

## test: what a run sees

- skew 0.8: traffic by stratum {'A': 0.6128, 'B-cross': 0.0186, 'B-within': 0.1675, 'C': 0.1078, 'D': 0.0934}
  by probe kind {'name-swap': 0.0175, 'name-swap-same': 0.0011, 'natural': 0.0411, 'none': 0.814, 'policy-condition': 0.0497, 'policy-kind': 0.0064, 'policy-region': 0.0257, 'spec-attribute': 0.0445}
  LRU (3000 requests, capacity 344): Tier-1 hit rate 0.547, misses with a cached cluster-mate 524, probe encounters {'name-swap': 4, 'natural': 4, 'policy-condition': 24, 'policy-region': 5, 'spec-attribute': 16}
- skew 1.1: traffic by stratum {'A': 0.6355, 'B-cross': 0.0136, 'B-within': 0.1773, 'C': 0.099, 'D': 0.0746}
  by probe kind {'name-swap': 0.0132, 'name-swap-same': 0.0004, 'natural': 0.0857, 'none': 0.8091, 'policy-condition': 0.0341, 'policy-kind': 0.0035, 'policy-region': 0.0245, 'spec-attribute': 0.0295}
  LRU (3000 requests, capacity 344): Tier-1 hit rate 0.7803, misses with a cached cluster-mate 214, probe encounters {'natural': 1, 'policy-condition': 6, 'policy-region': 3, 'spec-attribute': 9}
- skew 1.4: traffic by stratum {'A': 0.6761, 'B-cross': 0.0079, 'B-within': 0.1836, 'C': 0.0821, 'D': 0.0503}
  by probe kind {'name-swap': 0.0078, 'name-swap-same': 0.0001, 'natural': 0.1297, 'none': 0.8085, 'policy-condition': 0.0178, 'policy-kind': 0.0013, 'policy-region': 0.0195, 'spec-attribute': 0.0154}
  LRU (3000 requests, capacity 344): Tier-1 hit rate 0.901, misses with a cached cluster-mate 66, probe encounters {'policy-condition': 1, 'spec-attribute': 2}

## Cosines

- A: nearest foreign cosine min 0.5596 · median 0.7421 · max 0.9669 · ≥ 0.85: 50
- B-within: nearest foreign cosine min 0.5705 · median 0.9356 · max 0.9848 · ≥ 0.85: 227
- B-cross: nearest foreign cosine min 0.6656 · median 0.7697 · max 0.933 · ≥ 0.85: 4
- C: nearest foreign cosine min 0.5783 · median 0.7977 · max 0.9784 · ≥ 0.85: 79
- D: nearest foreign cosine min 0.6567 · median 0.8099 · max 0.9708 · ≥ 0.85: 58
- across the splits: {'same_document_max_cosine': 0.9784, 'd_against_term_max_cosine': 0.9524}

## Units merged (v2, R12 deviation, design.md §4)

- 23 unit(s) took the id of 12 group(s): the unit of a name-swap probe and the unit of its seed, joined before the split

## Drops (rules.md §8)

- lookalike: the blind label disagrees: 26
- name swap: its seed was dropped: 22
- name swap: no partner answers with a different value (R12): 106
- name swap: the partner's record cannot answer it: 47
- natural pair: a blind label disagrees: 18
- natural pair: marked unanswerable: 351
- paraphrase: dropped by the read of 60 (5.11): 3
- paraphrase: the blind label disagrees: 2
- spec query dropped with its seed: 122
- spec seed: the blind label disagrees (its cluster and probes go too): 34
- unanswerable query dropped with its seed: 8
- unanswerable seed: the blind label finds an answer: 8
