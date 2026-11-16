# Model-layer batches — item 6.0b (v2)

One line per imported rows file, written by `make workload-import`. Hashes and counts only: no question
text and no asin. The rows themselves are in `data/v2-draft/workload/model-layer.jsonl` (gitignored),
each stamped with its batch (the first 16 characters of the file's sha256), the model id and the first
16 characters of `rules-v2.md`'s sha256.

| Imported (UTC) | Rows file | sha256 (16) | Model | rules.md (16) | Accepted | Skipped | Rejected |
| :--- | :--- | :--- | :--- | :--- | :--- | ---: | ---: |
| 2026-11-15T14:16:50+00:00 | `label-01.rows.jsonl` | `8494665292a35eae` | claude-opus-5-5 | `25856477c97083d0` | label 69, name 8, natural 12, policy 4 | 0 | 0 |
| 2026-11-15T14:18:26+00:00 | `label-02.rows.jsonl` | `699b7aaa95bb872e` | claude-opus-5-5 | `25856477c97083d0` | label 90, name 8, natural 14, policy 4 | 0 | 0 |
| 2026-11-15T14:20:11+00:00 | `label-03.rows.jsonl` | `85e3ab249bcf42e4` | claude-opus-5-5 | `25856477c97083d0` | label 98, name 8, natural 16, policy 2 | 0 | 0 |
| 2026-11-15T14:21:14+00:00 | `label-04.rows.jsonl` | `aa0b4477554795c6` | claude-opus-5-5 | `25856477c97083d0` | label 74, name 8, natural 16, policy 5 | 0 | 0 |
| 2026-11-15T14:22:09+00:00 | `label-05.rows.jsonl` | `06e2c9d0d55c8f83` | claude-opus-5-5 | `25856477c97083d0` | label 83, name 8, natural 8, policy 2 | 0 | 0 |
| 2026-11-15T14:22:59+00:00 | `label-06.rows.jsonl` | `0dc52a5ff1798f67` | claude-opus-5-5 | `25856477c97083d0` | label 68, name 8, natural 12, policy 3 | 0 | 0 |
| 2026-11-15T14:24:11+00:00 | `label-07.rows.jsonl` | `12c1c002d66402f4` | claude-opus-5-5 | `25856477c97083d0` | label 78, name 8, natural 14, policy 6 | 0 | 0 |
| 2026-11-15T14:25:12+00:00 | `label-08.rows.jsonl` | `820dfda76fdeb860` | claude-opus-5-5 | `25856477c97083d0` | label 68, name 8, natural 15, policy 10 | 0 | 0 |
| 2026-11-15T14:26:15+00:00 | `label-09.rows.jsonl` | `16cdf6a180c340c6` | claude-opus-5-5 | `25856477c97083d0` | label 73, name 8, natural 11, policy 14 | 0 | 0 |
| 2026-11-15T14:27:19+00:00 | `label-10.rows.jsonl` | `e5197989d0be7e96` | claude-opus-5-5 | `25856477c97083d0` | label 86, name 8, natural 11, policy 6 | 0 | 0 |
| 2026-11-15T14:28:12+00:00 | `label-11.rows.jsonl` | `058834a99e9e7fbb` | claude-opus-5-5 | `25856477c97083d0` | label 97, name 8, natural 7, policy 6 | 0 | 0 |
| 2026-11-15T14:29:05+00:00 | `label-12.rows.jsonl` | `81f5a8467154b6ac` | claude-opus-5-5 | `25856477c97083d0` | label 75, name 8, natural 10, policy 5 | 0 | 0 |
| 2026-11-15T14:30:05+00:00 | `label-13.rows.jsonl` | `eb42c70c7cabb86f` | claude-opus-5-5 | `25856477c97083d0` | label 87, name 8, natural 13, policy 3 | 0 | 0 |
| 2026-11-15T14:31:03+00:00 | `label-14.rows.jsonl` | `499fd5d4f1680263` | claude-opus-5-5 | `25856477c97083d0` | label 78, name 7, natural 18, policy 12 | 0 | 1 |
| 2026-11-15T14:31:13+00:00 | `label-14.rows.jsonl` | `5abb8a3a927c78d4` | claude-opus-5-5 | `25856477c97083d0` | name 1 | 115 | 0 |
| 2026-11-15T14:32:14+00:00 | `label-15.rows.jsonl` | `95e0789239e9b279` | claude-opus-5-5 | `25856477c97083d0` | label 91, name 8, natural 20, policy 9 | 0 | 0 |
| 2026-11-15T14:32:50+00:00 | `label-16.rows.jsonl` | `d6577a76a6d3d32d` | claude-opus-5-5 | `25856477c97083d0` | label 38, name 5, natural 7, policy 4 | 0 | 0 |
| 2026-11-15T14:33:18+00:00 | `label-01.rows.jsonl` | `6aa6880383cd6254` | claude-opus-5-5 | `25856477c97083d0` | relabel 8 | 0 | 0 |
| 2026-11-15T14:33:35+00:00 | `label-02.rows.jsonl` | `ed48f9719fe9d1de` | claude-opus-5-5 | `25856477c97083d0` | relabel 8 | 0 | 0 |
| 2026-11-15T14:33:35+00:00 | `label-03.rows.jsonl` | `614c06170b4ef791` | claude-opus-5-5 | `25856477c97083d0` | relabel 2 | 0 | 0 |
| 2026-11-15T14:43:16+00:00 | `write-01.rows.jsonl` | `6d19b74edb51fbee` | claude-opus-5-5 | `25856477c97083d0` | d 16, lookalike 6, para 50, seed 23 | 0 | 0 |
| 2026-11-15T14:45:42+00:00 | `write-02.rows.jsonl` | `ceace2ac0483af2e` | claude-opus-5-5 | `25856477c97083d0` | d 16, lookalike 7, para 53, seed 23 | 0 | 0 |
| 2026-11-15T14:47:43+00:00 | `write-03.rows.jsonl` | `a94608faffe56811` | claude-opus-5-5 | `25856477c97083d0` | d 16, lookalike 5, para 38, seed 25 | 0 | 0 |
| 2026-11-15T14:49:50+00:00 | `write-04.rows.jsonl` | `52d2f197061aa30c` | claude-opus-5-5 | `25856477c97083d0` | d 16, lookalike 7, para 47, seed 16 | 0 | 0 |
| 2026-11-15T14:51:20+00:00 | `write-05.rows.jsonl` | `ae7d6cc776bba435` | claude-opus-5-5 | `25856477c97083d0` | d 16, lookalike 3, para 29, seed 13 | 0 | 0 |
| 2026-11-15T14:53:10+00:00 | `write-06.rows.jsonl` | `9f13068be29974ce` | claude-opus-5-5 | `25856477c97083d0` | d 14, lookalike 6, para 41, seed 18 | 0 | 0 |
| 2026-11-15T14:54:06+00:00 | `write-07.rows.jsonl` | `24fa9ece39eecfc4` | claude-opus-5-5 | `25856477c97083d0` | lookalike 1, para 8, retarget 16, seed 4 | 0 | 0 |
| 2026-11-16T03:32:38+00:00 | `write-08.rows.jsonl` | `0f67782804730570` | claude-opus-5-5 | `25856477c97083d0` | d 16, lookalike 6, para 36, seed 14 | 0 | 0 |
| 2026-11-16T03:34:43+00:00 | `write-09.rows.jsonl` | `e6a68f502d3c2f23` | claude-opus-5-5 | `25856477c97083d0` | d 16, lookalike 7, para 51, seed 23 | 0 | 0 |
| 2026-11-16T03:36:11+00:00 | `write-10.rows.jsonl` | `e2fc0e4e1599a1c4` | claude-opus-5-5 | `25856477c97083d0` | d 16, lookalike 3, para 30, seed 14 | 0 | 0 |
| 2026-11-16T03:38:20+00:00 | `write-11.rows.jsonl` | `abd8933348304d92` | claude-opus-5-5 | `25856477c97083d0` | d 16, lookalike 7, para 60, seed 24 | 0 | 0 |
| 2026-11-16T03:40:13+00:00 | `write-12.rows.jsonl` | `dd1af8b708c26ff9` | claude-opus-5-5 | `25856477c97083d0` | d 16, lookalike 7, para 54, seed 18 | 0 | 0 |
| 2026-11-16T03:42:04+00:00 | `write-13.rows.jsonl` | `f3e505c025e55018` | claude-opus-5-5 | `25856477c97083d0` | d 16, lookalike 6, para 47, seed 16 | 0 | 0 |
| 2026-11-16T03:43:53+00:00 | `write-14.rows.jsonl` | `6a93d134e61a640f` | claude-opus-5-5 | `25856477c97083d0` | d 12, lookalike 8, para 58, seed 29 | 0 | 0 |
| 2026-11-16T03:45:42+00:00 | `write-15.rows.jsonl` | `a2848660d7ed48a3` | claude-opus-5-5 | `25856477c97083d0` | d 6, lookalike 7, para 56, seed 27 | 0 | 0 |
| 2026-11-16T03:47:24+00:00 | `write-16.rows.jsonl` | `38537f8dcf10f502` | claude-opus-5-5 | `25856477c97083d0` | d 14, lookalike 6, para 38, seed 19 | 0 | 0 |
| 2026-11-16T03:48:22+00:00 | `write-17.rows.jsonl` | `3562044f4eafb0df` | claude-opus-5-5 | `25856477c97083d0` | d 4, lookalike 3, para 21, seed 8 | 0 | 0 |
| 2026-11-16T03:49:13+00:00 | `write-18.rows.jsonl` | `72fac10be321ed3c` | claude-opus-5-5 | `25856477c97083d0` | cell 12 | 0 | 0 |
| 2026-11-16T03:50:19+00:00 | `write-19.rows.jsonl` | `40c844a0d6eb6c2c` | claude-opus-5-5 | `25856477c97083d0` | cell 18 | 0 | 0 |
| 2026-11-16T03:50:41+00:00 | `write-20.rows.jsonl` | `eafd1b644ad1d5b9` | claude-opus-5-5 | `25856477c97083d0` | cell 18 | 0 | 0 |
| 2026-11-16T03:51:00+00:00 | `write-21.rows.jsonl` | `14229379c5193e44` | claude-opus-5-5 | `25856477c97083d0` | cell 18 | 0 | 0 |
| 2026-11-16T03:51:18+00:00 | `write-22.rows.jsonl` | `23fc45377b0b1152` | claude-opus-5-5 | `25856477c97083d0` | cell 12 | 0 | 0 |
| 2026-11-16T04:25:42+00:00 | `check-01.rows.jsonl` | `627a7f97d3e99b05` | claude-opus-5-5 | `25856477c97083d0` | blind 79, swap 26 | 0 | 0 |
| 2026-11-16T04:27:14+00:00 | `check-02.rows.jsonl` | `623906cd84fd3739` | claude-opus-5-5 | `25856477c97083d0` | blind 66, swap 32 | 0 | 0 |
| 2026-11-16T04:28:38+00:00 | `check-03.rows.jsonl` | `6d0a015c0c07c8d9` | claude-opus-5-5 | `25856477c97083d0` | blind 85, swap 32 | 0 | 0 |
| 2026-11-16T04:29:46+00:00 | `check-04.rows.jsonl` | `500ebb908c2f4758` | claude-opus-5-5 | `25856477c97083d0` | blind 62, swap 36 | 0 | 0 |
| 2026-11-16T04:30:39+00:00 | `check-05.rows.jsonl` | `3e9e6ccf87c7eb48` | claude-opus-5-5 | `25856477c97083d0` | blind 53, swap 25 | 0 | 0 |
| 2026-11-16T04:31:40+00:00 | `check-06.rows.jsonl` | `2ce0332ccf38072f` | claude-opus-5-5 | `25856477c97083d0` | blind 65, swap 33 | 0 | 0 |
| 2026-11-16T04:32:44+00:00 | `check-07.rows.jsonl` | `b2b412b13768a709` | claude-opus-5-5 | `25856477c97083d0` | blind 56, swap 50 | 0 | 0 |
| 2026-11-16T04:33:38+00:00 | `check-08.rows.jsonl` | `5d9de6c3af968388` | claude-opus-5-5 | `25856477c97083d0` | blind 70, swap 39 | 0 | 0 |
| 2026-11-16T04:34:32+00:00 | `check-09.rows.jsonl` | `c4e70dd3500285fb` | claude-opus-5-5 | `25856477c97083d0` | blind 67, swap 33 | 0 | 0 |
| 2026-11-16T04:35:34+00:00 | `check-10.rows.jsonl` | `65433e99d0a43cf3` | claude-opus-5-5 | `25856477c97083d0` | blind 73, swap 40 | 0 | 0 |
| 2026-11-16T04:37:16+00:00 | `check-11.rows.jsonl` | `80cc7ecb68fa9462` | claude-opus-5-5 | `25856477c97083d0` | blind 88, swap 88 | 0 | 0 |
| 2026-11-16T04:38:13+00:00 | `check-12.rows.jsonl` | `380411a9adee99f6` | claude-opus-5-5 | `25856477c97083d0` | blind 65, swap 42 | 0 | 0 |
| 2026-11-16T04:39:23+00:00 | `check-13.rows.jsonl` | `ce7e6fd3bc9bf111` | claude-opus-5-5 | `25856477c97083d0` | blind 91, swap 35 | 0 | 0 |
| 2026-11-16T04:40:28+00:00 | `check-14.rows.jsonl` | `875b0b9384d5305a` | claude-opus-5-5 | `25856477c97083d0` | blind 100, swap 36 | 0 | 0 |
| 2026-11-16T04:41:35+00:00 | `check-15.rows.jsonl` | `bb6128a183f10d11` | claude-opus-5-5 | `25856477c97083d0` | blind 66, swap 64 | 0 | 0 |
| 2026-11-16T04:42:07+00:00 | `check-16.rows.jsonl` | `7f87f8caf5f97134` | claude-opus-5-5 | `25856477c97083d0` | blind 40, swap 24 | 0 | 0 |
