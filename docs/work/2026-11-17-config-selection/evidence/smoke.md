# Live smoke, item 6.0 (citable: no)

Counts and labels only. The records and the gateway logs hold question text and are in `evidence/private/` (gitignored).
Corpus `v2`, validation split. Each run: `make cache-reset`, `make dev` with the settings shown and `REUSE_TAU=0.85`, then
`smoke.py` (20 queries drawn with seed 20261118, then 5 of them again word for word), then SIGINT and the line
`gateway: run ended cleanly`. Memory pressure (`sysctl kern.memorystatus_vm_pressure_level`): 1 before the first run, 2
(yellow) before and after every other model-loading command. Every step is `citable: no`, so yellow is allowed; it is
written here because the rule asks for it.

## The six paths (step 6.3)

| Run | Settings | Start line | Records | `cache` counts | The 5 repeats | Probe | Clean end |
| :--- | :--- | :--- | :---: | :--- | :--- | :---: | :---: |
| `smoke-1` | `CONFIG_ID=1` | `config_id=1 search_scope=none cache_writes=off` | 25 | MISS 25 | MISS 5 | exit 0 | yes |
| `smoke-2` | `CONFIG_ID=2` | `config_id=2 search_scope=none cache_writes=on` | 25 | MISS 21, TIER1_HIT 4 | TIER1_HIT 4, MISS 1 | exit 0 | yes |
| `smoke-3` | `CONFIG_ID=3` | `config_id=3 search_scope=cache cache_writes=on` | 25 | MISS 20, TIER1_HIT 5 | TIER1_HIT 5 | exit 0 | yes |
| `smoke-3p` | `CONFIG_ID=3p` | `config_id=3 search_scope=product cache_writes=on` | 25 | MISS 20, TIER1_HIT 5 | TIER1_HIT 5 | exit 0 | yes |
| `smoke-4` | `CONFIG_ID=4 SUPPORT_GATE=off` | `config_id=4 search_scope=namespace cache_writes=on` | 25 | MISS 21, TIER1_HIT 4 | TIER1_HIT 4, MISS 1 | exit 0 | yes |
| `smoke-5` | `CONFIG_ID=5` (gate on, MIXED off) | `config_id=5 search_scope=namespace cache_writes=on` | 25 | MISS 20, TIER1_HIT 5 | TIER1_HIT 5 | exit 0 | yes |

Label sets in the records of each run (one value each, as the start line says): `config_id`, `search_scope`,
`cache_writes` as in the table; `support_gate` `off` and `mixed_lane` `off` for 1, 2, 3, 3p and 4; `support_gate` `on` and
`mixed_lane` `off` for 5. No record contradicts its path: no hit at all in 1, no `TIER2_HIT` in 1 or 2, `similarity`,
`t_embed_ms` and `refusal_cause` null in 1 and 2.

Notes.
- **No `TIER2_HIT` in any run.** The 20 queries are 20 different questions, drawn at random, so none is a paraphrase of
  another. The smoke run shows the labels and the Tier-1 behaviour. The Tier-2 decisions of 3, 3p, 4 and 5 are pinned by
  `config_paths_test.go` against fakes, not by this run.
- **One repeat is a MISS in `smoke-2` and in `smoke-4`.** Its first request got the fallback answer (`no_answer: true`),
  which is never stored (ADR-029), so the repeat generated again and was a MISS. Not a contradiction.
- **The `3p` start was clean.** The gateway made `idx:cache` itself after step 6.1's drop, so the `product_id` field check
  at start passed on the new index (done condition 7).

## The static arm (step 6.4)

On the cache that run `smoke-5` left. `make cache-digest` before and after one write-disabled run
(`CONFIG_ID=3 CACHE_WRITES=off RUN_ID=smoke-static`, then the same probe: `--config 3 --writes off`). Memory pressure 2
(yellow) before and after, `citable: no`.

| | sha256 | `t1:` | `t2:` | `lru:` | `dep:` | `entry:` |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| before (`digest-before.json`) | `82e93d54f2deb5d8714086cc8220be2c60dbf3821dd9373299d44cf6f3a07e84` | 19 | 19 | 19 | 66 | 19 |
| after (`digest-after.json`) | `82e93d54f2deb5d8714086cc8220be2c60dbf3821dd9373299d44cf6f3a07e84` | 19 | 19 | 19 | 66 | 19 |

**Equal.** Start line `config_id=3 search_scope=cache cache_writes=off`. 25 records, every one with `cache_writes` `off`;
`cache` counts TIER1_HIT 24, MISS 1; the one MISS has `entry_id` `""`. The probe exited 0 and the gateway ended cleanly.
The digest of the same cache taken twice with no gateway between is equal too (checked with `cache_digest.digest`).

What this run shows and what it does not. The 25 requests are the same questions that run `smoke-5` had stored, so 24 are
Tier-1 hits, which read and write nothing in this mode. The one MISS is a question that had got the fallback answer, which
is never stored, so it generated and wrote nothing either way. No `TIER2_HIT` was served and no miss with a real answer
was made, and `CACHE_CAPACITY` was unset, so an LRU touch is a no-op in this run. So the equal digest is a true check of
the Tier-1 path and of one generating miss. The other exits of the write-disabled mode (a Tier-2 hit's bump, touch and
promotion, a shed, an abandoned request, a failed generation) are pinned by `writes_off_test.go`, with a writes-on control.
