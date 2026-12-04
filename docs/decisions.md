# Decision log

**Status:** in force · **Opened:** 2026-09-22 · **Numbering starts at ADR-001.**

This log was opened fresh for the thesis phase. The pre-thesis decision log — a separate
document with its own numbering that reached 041 — was deleted on 2026-09-22 and **nothing here
refers to it**. An `ADR-NNN` in this file means an entry in this file and nothing else.

---

## How to use this file

One entry per architecturally significant choice. Append; never renumber, never delete. A
decision that turns out wrong is superseded by a new entry, and both stay — the write-up's design
chapter is built from this history, and so is the defence.

**Every entry must carry an `Invalidates:` line.** It is the single most important sentence in the
record, because it is the only thing that answers *"are these two numbers comparable?"* months
later. An entry without it is not finished. Write `none — no runs yet` when that is the truth.

```markdown
### ADR-NNN — <title>
**Decided (scope | method | frozen | data)** · <YYYY-MM-DD> · *<documents this touches>*

<one-paragraph statement of the decision>

- **Rationale:** why, and why now.
- **Alternatives:** what was rejected, and on what evidence.
- **Consequences:** what this makes true, and what it costs.
- **Invalidates:** which prior runs or results are now void — or `none — no runs yet`.
```

Nothing enforces this automatically. The hook that used to gate frozen-value edits was removed on
2026-09-22 along with the files it read, so a frozen value can now be changed with no error and no
warning. Writing the entry is the only trace such a change leaves.

---

## Summary

| ADR | Title | Status | Invalidates |
| :--- | :--- | :--- | :--- |
| ADR-001 | Load generation is co-hosted; a co-hosted figure is a bound, an indicative reading or nothing, never a ceiling | in force (one open item: how 7.5 measures μ_gen) | none — no runs yet; relabels the 2026-09-06 μ_hit probes; supersedes the off-box wording in the k6 files, two Makefile banners and `experiments/README.md`, and the "lower bound on h*" wording in CLAUDE.md, super-plan.md and Final_Proposal.md (stale until the author edits it) |
| ADR-002 | `v1` draws from six Amazon-PQA leaves mapped onto four departments | in force (its return windows and "~13 documents" are partly amended by ADR-012; its four departments and six leaves are amended for `v2` by ADR-035: nine departments, 15 leaves; `v1` stays as drawn) | none — no runs yet |
| ADR-003 | The generation envelope serves one slot; the admission pool bounds queueing, not memory | in force (its waiting limit does not hold for a SIC follower: amended for `SIC=on` by ADR-040) | no `run_id`; relabels μ_gen as a one-slot planning figure; voids the spike grid's `NUM_PARALLEL` axis |
| ADR-004 | The unfiltered Tier-2 phase is retired in code | in force | none — no runs yet; logs written before the 1.3 commit carry the old meanings under the same keys |
| ADR-005 | Served answer text is stored content-addressed in `raw/answers/` | in force | none — no runs yet; a log written before the 1.5 commit has no answer store and cannot be judged |
| ADR-006 | `t_generate_ms` means "this request's own `Answer` call was attempted" | in force (one open item: the 1 ms threshold) | none — no runs yet; ABANDONED and GENERATION_FAILED records' `t_generate_ms` is null before the F-H commit and not comparable across it, and any derived overhead is not either |
| ADR-007 | Redis holds only derived state; the corpus of record is the versioned file corpus | in force (one open item: P1 must record `redis_version` + `rdb_last_save_time`) | none — no runs yet; no run ever depended on Redis persistence config, which was unrecorded until this entry; the restart-voids-a-run rule binds forward from P1's manifest |
| ADR-008 | The dataset epoch is sourced from outside the Redis keyspace it guards | in force (built in item 4.2, 2026-10-28: the epoch is the file named by `DATASET_EPOCH_FILE`) | none — no runs yet; `dataset_epoch_at_retrieval` carries no information while `DATASET_EPOCH_STUB = 0` |
| ADR-009 | The support gate is served, and every judged Tier-2 candidate carries one refusal cause | in force (the real-answer sample, `plan.md` steps 1c–1e, **ran 2026-10-14**: `docs/work/2026-10-14-real-answer-sample/`, no stop rule fired, nothing tuned); "the gate is served" amended by ADR-033 | none citable — no runs yet; logs written before the 2.3 commit carry `cache = TIER2_HIT`, `entered_band`, `source_overlap` and `t_search_ms` under an older meaning and lack the five new keys; the 2026-10 item-1.6 Tier-2 hits were served with no gate |
| ADR-010 | The support gate is switchable per run, and every record names the arm | in force (binds forward — no run has taken either arm yet; the real-answer sample of ADR-009 has run, `docs/work/2026-10-14-real-answer-sample/`) | none citable — no runs yet; a log from the 2.3 commit up to the 2.4 commit lacks `support_gate` and is gate-on, and a log from before the 2.3 commit is neither arm |
| ADR-011 | `v1`'s 152 products are drawn by one pre-registered rule; R2 is a pre-filter, not a label | in force (3.4 re-labels every R2-answerable workload query; for `v2` the leaf list and the quota are amended by ADR-035, and the rule, `v1`'s seed and its 152 products are unchanged) | none — no runs yet; replaces the 3.1 manifest `bf0feb48…` with `741d52e3…` |
| ADR-012 | `v1`'s policy corpus is 12 authored documents, one per condition, written to rules fixed before the text; G5 is a lexical scan plus the author's read | in force (item 3.3 done 2026-10-21; 3.6 inherits five checks; 3.4 avoids 10 products; for `v2` the policy set grows from 12 to 25 documents by ADR-035, and `v1`'s 12 stay byte for byte) | none — no runs yet; replaces ADR-002's "14 / 30 / 30 / 90" return windows |
| ADR-013 | `v1`'s workload is 1,274 queries written by Claude under rules fixed before the text, split by unit, with `K` per run file | in force (item 3.4 done 2026-10-22; 3.6 inherits the gate changes; the Phase 5 judge is not Claude; for `v2` the workload grows to 2,759 queries and gains R10 (v2) to R13 by ADR-035, and `v1`'s 1,274 queries keep their split and fields except 16) | none — no runs yet; reads ADR-011's "separate stratum" as "separate population" |
| ADR-014 | `v1` freezes with G1 recorded as failed (21 pairs, floor 50): a corpus finding that bounds C1, not a change to the gate | in force for the form (chosen by the author 2026-10-23; the exit wording was applied at the author's instruction to close Phase 3 — the "How C1 is read" paragraph and the supervisor line are still the author's to accept; G1's allowance is pinned to `v1`'s digest, and `v2` passes G1 without it, ADR-035) | none — no runs yet; changes how 3.6's first gate result is read; 3.6's freeze ADR becomes ADR-015 |
| ADR-015 | `v1` is frozen: 164 corpus files and 3 workload files, 539 chunks, `K` 622 / 652, with G1 recorded as failed | in force (item 3.6 done 2026-10-23; Redis holds `dev-v0` afterwards; the author and the supervisor decide whether a `v2` follows, before Phase 4: it did, ADR-035 froze it on 2026-11-16, and `v1` stays frozen) | none — no runs yet |
| ADR-016 | The MIXED lane is one pinned band, [0.20, 0.60), run as an on/off arm and not swept | in force (binds forward — item 4.5 adds the arm field to the record; no run has taken either arm); the configuration-5 sentence amended by ADR-033 | none — no runs yet; a log from before the arm field reads as MIXED off |
| ADR-017 | The model runner keeps no prompt cache and no context checkpoints; envelope memory is read with `footprint` | in force (amends ADR-003's envelope; `make ollama-env` runs after every reboot; the batch size is open, §F3) | no `run_id`; item 4.4's live runs (`docs/work/2026-10-29-update-set/evidence/live1`–`live3`) ran with the cache on: their completeness and precision stand, any latency or memory reading in them is void |
| ADR-018 | The Tier-1 key includes `product_id` | in force (records a change built on 2026-09-09 without a decision; the code comments in `key.go` and `types.go` now cite it) | none — no runs yet; every log since 2026-09-09 already used this key, and on the frozen `v1` workload it changes no hit |
| ADR-019 | The served Tier-2 rule is similarity ∧ namespace ∧ support; θ is a logged counterfactual; configuration 3 is similarity alone | in force (settles F-K; the restated C1 needs the advisor's view; configuration selection is built by item 6.0) | none — no runs yet; every log since this repository's base commit (2026-09-21) already served the namespace rule, and no `config_id` in any log selected a path |
| ADR-020 | Product-scoped retrieval keeps only the asked product's category of policy | in force (G1 and G2 re-measured with ADR-021 on 2026-10-31: G1 26, still failed) | none — no runs yet; ADR-019's overlap table, the 2026-10-30 condition-routing probe and the freeze's G1 / G2 were measured on the old retrieval |
| ADR-021 | Product-scoped retrieval refills other products' slots with the product's own chunks when no policy chunk ranked | in force (G1 26, still failed; the end-to-end answer checks, `docs/work/2026-10-31-rag-correctness/plan.md` 1.5, failed on two counts, accepted 2026-10-31; the candidate prompt not adopted, §3) | none — no runs yet; one-chunk spec retrievals before it ground every number taken so far on spec questions, all citable: no |
| ADR-022 | The offline judge is `gemma3:4b-it-q4_K_M` with prompt v1 at temperature 0, and a reference is built from the question's gold documents | written 2026-11-01 for the author's review, in force when accepted (the model and the two rubric choices are the author's; the prompt is untested until the sanity pairs, plan step 5.3) | none — no runs yet; `Final_Proposal.md` §5 C1 and §9.3 describe the reference as `LLM(retrieve(q), q)`, which this replaces |
| ADR-023 | References are written by a pinned reference writer, `qwen3.5:4b-q4_K_M` at temperature 0; the served generator stays `qwen3.5:2b-q4_K_M` | in force (the author, 2026-11-01; amends ADR-022's reference definition) | none — no runs yet; Entry 2's 2B reference set is superseded for verdicts and kept as the baseline |
| ADR-024 | With a `product_id`, the POLICY namespace names the product as well as the policy document | decided (the author, 2026-11-07; option (b) of item 5.6, closes F-NAME); **built 2026-11-10** (trail `docs/work/2026-11-10-policy-namespace-product/`, `interfaces.md` v0.32) | no citable run; the cost run `2026-11-01T21-17-56_cfg4_judgecost` (citable: no) and `Tier 2.md` Examples A and B are read as "before ADR-024" |
| ADR-025 | Every `/ask` request must carry a `product_id` | in force (the author, 2026-11-08; built the same day, `interfaces.md` v0.30); **open:** the 16 validation queries with none are dropped (decided 2026-11-08), but the workload is not regenerated yet; it must be before the next replay of validation | none — no citable run; the cost run `2026-11-01T21-17-56_cfg4_judgecost` (citable: no) holds 16 requests that would now get `400` |
| ADR-026 | δ stays 5 %, read through a correction for `judge-v1`'s measured error; the judge alone cannot certify it | in force (the author, 2026-11-12); headline amended by ADR-032 (M08 stays beside it) | none — no M08 rate has been reported against δ |
| ADR-027 | A run's `raw/` and `judge/` are kept as one tar outside the repository, and a tracked hash list proves them unchanged | in force (the author, 2026-11-12) | none — the cost run gets one new tracked file, `archive.sha256`; nothing recorded changes |
| ADR-028 | The policy document of a POLICY namespace is a vote over the retrieved chunks, not the document of the rank-1 chunk | decided (the author, 2026-11-13; amends ADR-024's rank-1 rule; built in the trail `docs/work/2026-11-13-tier2-scope-by-evidence/`, `interfaces.md` v0.37) | no citable run; the cost run `2026-11-01T21-17-56_cfg4_judgecost` (citable: no) is read as "before ADR-028" |
| ADR-029 | The generator prompt is short and direct, the model writes `NO_ANSWER` when the facts do not answer, and the service replaces it with one fixed sentence that is never cached | decided (the author, 2026-11-13; amends ADR-023's prompt coupling; built in the same trail, `interfaces.md` v0.37) | no citable run; the cost run (citable: no) no longer describes the served generator and is read as "before ADR-029"; it stays the basis of item 5.2's labels |
| ADR-030 | A POLICY answer that names nothing of its product is stored once, under its policy document, and shared by the category: the scope arm | decided (the author, 2026-11-13; amends ADR-024's namespace and ADR-025's mechanism; built in the same trail, `interfaces.md` v0.37; the default is `off` until ADR-031 decides) | no citable run; the cost run (citable: no) is read as "before ADR-030"; ADR-025's "before the next replay" is closed by exclusion at replay |
| ADR-031 | The scope arm stays `off`: the trial did not meet the adoption rule of ADR-030 | decided (the rule's verdict, applied 2026-11-14; drafted for the author's review; built in the same trail; `SCOPE_ARM` default stays `off`) | no citable run; the two trial runs are `citable: no`; nothing recorded changes |
| ADR-032 | The headline false-hit rate counts the error the cache adds (form a′) | decided (the author, by approving the design of the trail `docs/work/2026-11-14-sweep-preregistration/`, 2026-11-14; `metrics.md` moves to `counting-v2`) | ADR-026's "every wrong hit counts" as the headline only (M08 stays beside it); no M08 rate and no frontier point has been reported against δ |
| ADR-033 | The support gate is an arm that validation chooses (H1) | decided (the author, by approving the design of the trail `docs/work/2026-11-14-sweep-preregistration/`, 2026-11-14; no code change) | ADR-009's "the gate is served" and ADR-016's "configuration 5 runs with the gate on and MIXED on"; no run |
| ADR-034 | Configuration 3 gets a second arm, 3′ | decided (the author, by approving the design of the trail `docs/work/2026-11-14-sweep-preregistration/`, 2026-11-14; item 6.0 builds the 3′ path and its label) | none — no run |
| ADR-035 | `v2` is the study corpus: nine departments, 25 policy documents, 2,759 queries, frozen with three floors missed and accepted | decided (the author, by approving the design of the trail `docs/work/2026-11-15-corpus-v2/`, 2026-11-15, and at two points in the build, 2026-11-15 and 2026-11-16; written for the author's review; `interfaces.md` v0.38) | no run becomes wrong; no `v2` result may pool with or reuse a `v1` run; the six `v1` runs stay valid as `v1` evidence, all `citable: no` |
| ADR-036 | `CONFIG_ID` chooses the served path: six values, the arms of 1 to 3, invalidation in 5 only, two record keys, one write switch | decided (the author, by approving the design of the trail `docs/work/2026-11-17-config-selection/`, 2026-11-18; built in the same trail, `interfaces.md` v0.39) | none — no run selected a path; the seven runs labelled 4 read as `search_scope: namespace`, `cache_writes: on` |
| ADR-037 | The gateway embeds each question once and passes the vector to retrieval | decided (the author, by approving the design of the trail `docs/work/2026-11-29-embed-once/`, 2026-11-29; built in the same trail, `interfaces.md` v0.41) | none — no run_id; hits, misses, causes and false hits of the seven runs stand; their `t_embed_ms`, `t_overlap_ms` and `t_total_ms` do not pool with any later run |
| ADR-038 | The generator states each case the facts give, and a refusal is kept apart from a real answer | decided (the author, in chat, 2026-11-29; a quick fix outside the task flow, at the author's request) | none — no run_id is a headline run; the seven exploratory runs in experiments/results/ used the old prompt (7a6acf97…), so their generated answers do not pool with any run after this change |
| ADR-039 | The judge's floor is measured again on `v2`, and the two headline points are labelled by hand | decided (the author, in chat, 2026-11-30: 300 hits a point, 3′ not audited, seed 39); built in item 6.2's trail, `design.md` §3 D3; its rules enter the green-rule entry before the first cell | none — no sweep point exists; ADR-026's floor stays the floor of every `v1` run |
| ADR-040 | Semantic in-flight coalescing (SIC) is an arm, off by default and in configuration 5 only; the same-words rule compares epochs; a client that leaves no longer fails the others; four time limits | decided (the author, by approving the design of the trail `docs/work/2026-12-03-semantic-coalescing/`, 2026-12-04; built in the same trail, `interfaces.md` v0.43; amends ADR-003 for `SIC=on` only) | none — no sweep point exists. The seven runs in `experiments/results/` are configuration 4, sent one question at a time: nothing was coalesced and no epoch changed. Two hold a call the new limits would have cut (an embedding of 19.9 s in `2026-11-14T02-18-25_cfg4_scope-on`, an answer of 30.3 s in `2026-11-01T21-17-56_cfg4_judgecost`); they stay as recorded, and the rule covers runs made after this task |

---

## Inherited state — decided before this log existed

These were settled during the pre-thesis phase and are **in force**. They carry no number here
because they were not decided under this log; their full reasoning lives in git history. Treat them
as frozen: changing any one of them invalidates every measurement taken before the change, and
doing so needs a **new numbered entry** in this file saying exactly that.

| What | Value | Why it is frozen |
| :--- | :--- | :--- |
| Generation model | **Qwen 3.5 2B** via Ollama, `q4_K_M`, `think: false` | Chosen by measurement over five candidates. It replaced Gemma 4 E4B, which entered yellow memory pressure at even the lightest config on this machine's real available RAM |
| Embedding model | **`nomic-embed-text`**, 768-dim, served by Ollama | Never an in-process PyTorch stack — ~2 GB resident for a ~400 MB model, which is a whole generation slot |
| Memory envelope | `num_ctx = 8192`, ~~`OLLAMA_NUM_PARALLEL = 4`~~ **one served slot** (**amended by ADR-003**) | The largest cell of the feasibility grid that held macOS green pressure, at 1.7 GB resident (**amended by ADR-017**: 1.7 GB was Ollama's own estimate, `/api/ps` 1.588 GiB; the measured footprint at load is 3.03–3.07 GB, read with `footprint`, and the runner's prompt cache and context checkpoints are now off). ~~μ_gen ≈ 28.2 tok/s aggregate was measured **at this pair**~~ **ADR-003:** the 4 was never served; the grid's parallel axis is void, and μ_gen ≈ 28.2 tok/s is a one-slot planning figure until Phase 7 |
| Vector index | **FLAT (exact)**, COSINE | Approximate retrieval would make `retrieve(q)` nondeterministic and inject overlap noise indistinguishable from the provenance signal. No mid-study HNSW, ever |
| Retrieval depth | `top_k` fixed | It is the denominator of the containment measure; changing it rescales θ silently |
| Cache capacity | `C / K = 0.25` | A ratio of the frozen workload's distinct-query count, so capacity scales with the corpus instead of being a magic number. The **gateway** enforces it; Redis evicts nothing |
| False-hit budget | **δ = 5 %**, final (ADR-026) | The judge's false-alarm rate on hits, 7/52 = 13.5 %, is the noise floor of M08 and is above δ, so `judge-v1` alone cannot certify δ. M08 prints a corrected rate beside the judged one. A point holds δ when its corrected rate is ≤ 5 %; the thesis says "holds δ", never "certified" |
| Support-gate threshold | **`τ_s = 0.6`**, pinned | Taken from the published value. It is **never swept** — sweeping it would turn an adopted mechanism into a tuned one |
| Support-gate lexical score definition | `S_lex = \|content-tokens(a) ∩ tokens(C)\| / \|content-tokens(a)\|`: stopwords = **Lucene `StopAnalyzer.ENGLISH_STOP_WORDS_SET`** (33 words, transcribed in `reuse/support.go`); tokens under 3 characters dropped; lowercase then split on `[^a-z0-9]+` (ASCII-only, deliberately not `cache.Normalize`); **no stemming**; sets, not multisets; refused when `S_lex < τ_s` | `τ_s` is pinned and never swept, so the list, the length rule and the tokenizer carry the leverage a tuned threshold would: an edit to any of them silently rescales every `support_lex` logged before it. **Added 2026-10-12 by item 2.1, not pre-thesis.** The proposal specifies only "a fixed stopword list", so Lucene's is this thesis's choice, not the published system's, and that `τ_s = 0.6` transfers to this definition is **assumed, not measured** (to be checked on ~10–20 real generated answers before item 2.3). Pinned by `TestSupportStopwordsArePinned` and `TestContentTokensRules`; record: `docs/work/2026-10-10-support-gate-lexical-arm/approvals.md`. **After the first logged run, any edit to the list, the length rule or the tokenizer needs a numbered ADR with an `Invalidates:` line.** **"After the first logged run" means the first run on `v1` (a citable run), not a `dev-v0` run, which is not citable; decided in ADR-009, 2026-10-14. The unit list stays draft until the Phase 3 freeze and is frozen before any false-hit sample is looked at.** |
| Support-gate numeric arm definition | Every number in the cached answer must be in **one** evidence chunk that holds the same value and, if a listed unit follows the number, the same unit attached to a number in that chunk; a number the arm cannot read blocks. Number = ASCII digits with `,ddd` groups and a `.d+` part, compared clean (no commas, no leading zeros, no trailing zeros after the point, integer zeros kept). Unit = the word right after the number (glued, after spaces, or after one hyphen; a space is ` `, tab, `U+00A0` or `U+202F`, a hyphen is `-` or `U+2011`, a line break is neither), only if on a **closed list**: second…year · g, kg, mg, lb, oz · mm, cm, km, inch, ft · ml, litre · w, kw, v, mah, wh · hz…db · rpm · percent (`%`) · `$ € £` before; aliases; a plural `s` is dropped only if 2+ letters remain. Letter-digit tokens (`IPX7`, `3rd`) are *codes* and must appear whole. Number words (`zero`…`ninety`, compounds) are read only before a listed unit. Unreadable = refuse: `1,5`, `5.3.1`, `.5`, non-ASCII number characters, `hundred`/`half`/… before a unit. Chunks are read alone, never joined. No threshold | The arm has no threshold, so the grammar is its only knob: an edit to any rule, list or table silently rescales every `support_numeric_ok` logged before it. **Added 2026-10-14 by item 2.2, not pre-thesis.** The rules are this thesis's choice, not the published system's. The unit list is **draft until the Phase 3 corpus freeze** and is frozen before any false-hit sample is looked at. **After the first logged run, any edit needs a numbered ADR with an `Invalidates:` line.** Known gaps, accepted: right number with the wrong unit in the same chunk; words between number and unit (counted in `Unitless`); `a year`; other Unicode spaces and dashes (en dash, `U+2010`, thin space) between number and unit (the answer is then read by value only, and in evidence the unit is lost, so that chunk cannot support a unit). Pinned by `TestNumericReaderGolden`, `TestNumericReaderRules`, `TestNumericUnitListPinned`, `TestNumericNumberWordsPinned`; full text: `docs/work/2026-10-14-numeric-arm/approvals.md` **"After the first logged run" means the first run on `v1` (a citable run), not a `dev-v0` run, which is not citable; decided in ADR-009, 2026-10-14. The unit list stays draft until the Phase 3 freeze and is frozen before any false-hit sample is looked at.** |
| Refusal cause (served Tier-2 rule) | The served rule is similarity ∧ namespace ∧ support **with the gate on, and similarity ∧ namespace with it off** (`SUPPORT_GATE`, ADR-010). One `refusal_cause` per **judged** candidate, in this order: `NAMESPACE` → `SIMILARITY` → `SUPPORT` / `NOT_SCORED` → `NONE`. `null` = no candidate judged (never `NAMESPACE`: a cold cache is a MISS with no candidate). `NOT_SCORED` = chunk IDs with no evidence text: refused, never counted as `SUPPORT`. `CONTAINMENT` is never written (θ is outside the served rule, F-K). A retrieval with no chunks makes no Tier-2 attempt. Serve only on `NONE`. | The order, the strings and the serve rule decide what every figure that reads `refusal_cause` means; a change silently re-labels every record logged before it. **Added 2026-10-14 by item 2.3 (ADR-009).** Pinned by `TestJudgeCauses`, `TestJudgeAgreesWithDecideLane`, `TestJudgeServedIsCauseNoneOnly`, `TestCauseValuesArePinned` and 31 hand mutants (`docs/work/2026-10-14-refusal-cause-code/mutation-check.py`). **Amended 2026-10-14 by ADR-010 (item 2.4): the served rule is per arm, the off-arm returns `NONE` with no support result after the namespace and similarity checks, and the cause order is unchanged.** **After the first run on `v1`, any change needs a numbered ADR with an `Invalidates:` line** |
| Doc-id kind prefix | `policy-` / `product-` | The reuse rule's lane selection depends on it, so it is a contract and not a naming habit |
| Corpus | `v1` from **Amazon-PQA**; redistribution **not granted** | Ship a download-and-build script plus a hash manifest, never the raw corpus. Cite Rozen et al., NAACL-HLT 2021. `dev-v0` is the development corpus and is **not citable in any result** |
| Load generation | **co-hosted**, reported as such (**ratified by ADR-001**) | No second machine exists. The capacity claim is stated as a lower bound rather than a ceiling — see `super-plan.md`, "Measuring without a second machine" |

## Open questions carried into the thesis phase

| # | Question | Blocks |
| :--- | :--- | :--- |
| **F1** — ✅ **resolved by ADR-003, 2026-10-04** | Ollama overrides `OLLAMA_NUM_PARALLEL` to `-np 1` for this model. If the permit pool bounds to a concurrency the model server never offers, every shed rate measured so far describes the harness rather than the gateway | ~~No admission-control number is citable until this resolves.~~ Resolved: one slot frozen, one permit, `make env-check` verifies the live runner. Phase 1, item 1.1 |
| **F-NAME** — ✅ **decided by ADR-024, 2026-11-07: option (b), `product_id` joins the POLICY namespace; built 2026-11-10**; owned by `super-plan.md` item 5.6 | A POLICY-lane answer is shared by every product of its category, but the generator writes the asked product's name into it. A Tier-2 hit can then serve product A an answer that names product B. The support gate does not stop it (`S_lex` 0.60–0.74 on the 3 cases seen), and the judge rubric calls it `INCORRECT`. Seen in the cost run `2026-11-01T21-17-56_cfg4_judgecost` (citable: no): 3 of 94 Tier-2 hits, plus 1 stratum-D hit that served another product's spec | Item 6.1. The fix (the generator prompt, `product_id` in the POLICY namespace, or keep and report) is chosen by an ADR before the sweep is pre-registered |
| **P1** — ✅ **closed 2026-11-01 by ADR-022; the documents are `contracts/metrics.md`, `contracts/interfaces.md` §I and `preregistration.md`; trail `docs/work/2026-10-30-judge-harness/`** | The run-manifest schema, the frozen judge prompt, the operational metric definitions and the pre-registration record were deleted with the old protocol document and exist nowhere — not in the proposal, not in code. `experiments/k6/ask.js` still prints values "for manifest.yaml". **ADR-010:** the manifest must record `SUPPORT_GATE`, taking the arm from the records or checking that the environment and the records agree, never from the environment alone | ~~Phases 5, 6 and 7 all produce artefacts with no defined shape. **Owned by `super-plan.md` item 5.1 since 2026-10-29**, before its first artefact~~ Closed: the three documents are written and dated 2026-11-01, before the judge's first verdict. The harness's live checks (references, sanity pairs, the cost run) are in the trail's plan, Phases 4–6 |

---

## Decisions

### ADR-001 — Load generation is co-hosted; a co-hosted figure is a bound, an indicative reading or nothing, never a ceiling
**Decided (method)** · 2026-10-07 · *`super-plan.md` item 1.6 and "Measuring without a second machine", `experiments/k6/README.md`, `Final_Proposal.md` §7 and §9.4 (read-only); trail `docs/work/2026-10-06-loadgen-footprint/`*

The load generator (k6) runs on the same machine as the system under test, because no second machine exists
and none is dated. This **ratifies** the inherited row "Load generation: co-hosted, reported as such" above,
which was frozen without a numbered entry, and **supersedes** the prose that called a co-hosted run invalid
(`experiments/k6/README.md`, the headers of `ask.js` and `mu_hit.js`, two `Makefile` banners,
`experiments/README.md`). `Final_Proposal.md` §7 and §9.4 already said co-hosted and already named this ADR as
the record of it, so nothing there needs editing for the *decision to co-host*; **but their "lower bound on
`h*`" wording (§7 `:345`, §9.4 `:460`) is superseded by the corrected argument below**, as is the same wording
in `CLAUDE.md` (`:162-167`) and in `super-plan.md` (Phase 7's exit line, item 7.2's Done-when, and "Measuring
without a second machine"). Those edits wait for the author (see **Invalidates**). A figure taken co-hosted is reported as a
**bound**, an **indicative reading**, or **not at all** — never as a ceiling. Item 1.6 measured what the
generator costs: **k6 used 1.0 % → 4.8 % of one core as the offered rate went 2 → 32 req/s (0.6 % of the
8-core machine at 32), and its `phys_footprint` read 21 – 28 MB** (the larger of two spot readings per row;
the exact peak resident set, `ru_maxrss`, was 59 MB). The author's pre-registered rule
(A = 25 % of one core, B = 250 MB, `approvals.md`, set before any file of the recorded runs existed) therefore
says **adopt co-hosting unmitigated**. That is a statement about k6's own cost. It is **not** a measurement of
interference, and the second half of this entry says what follows and what does not.

**What the measurement is** (`evidence/footprint/footprint.md`, run A; `evidence/footprint-mixed/footprint.md`,
run B; the outcome in `evidence/outcome.md`). Steady-state mean over the ticks from 5 s after k6 started to 5 s before its last tick (49 – 50 s of a 60 s row), % of **one**
core, three repetitions per rate, HEAD `17bf221`, `gateway/` and `rag/` unmodified:

| Regime | Offered req/s | Achieved | k6 CPU, mean (spread over reps) | % of the machine | k6 peak RSS | SUT total CPU | Sampler's own cost |
| :--- | ---: | ---: | :--- | ---: | ---: | ---: | ---: |
| all-hit | 2 | 2.01 | 1.01 % (0.88 – 1.10) | 0.13 % | 54 MB | 1.4 – 1.5 % | 2.66 % |
| all-hit | 8 | 8.01 | 1.94 % (1.82 – 2.04) | 0.24 % | 56 MB | 1.9 – 2.0 % | 2.39 % |
| all-hit | 16 | 16.02 | 2.70 % (2.28 – 3.20) | 0.34 % | 56 MB | 2.4 – 3.1 % | 2.29 % |
| all-hit | **32** | 32.02 | **4.80 %** (4.58 – 5.10) | 0.60 % | 59 MB | 4.4 – 4.8 % | 2.75 % |
| mixed | 8 | 8.02 | 1.41 % (1.37 – 1.48) | 0.18 % | 56 MB | 77 – 97 % | 2.33 % |

*All-hit* is the five-question smoke set after a warm-up, so every request is a Tier-1 hit and Ollama is idle.
*Mixed* is a seeded Zipf draw over the smoke set plus 300 suffixed variants, each repetition from a **cold
cache**: it produced Tier-1, Tier-2, MISS and shed outcomes together (tier mix 263 / 84 / 41 in the first
repetition, 63 – 93 sheds per row, the LLM runner at 41 – 55 % of a core and the embedding runner at 24 – 30 %).
k6's cost is linear in the rate: **CPU % = 0.81 + 0.124 × req/s**, about 0.0012 CPU-seconds per request. The two spot
`phys_footprint` readings per row stayed between 21 and 28 MB in every kept row.

- **Rationale:**
  - **The decision was already made; the record was missing.** Every Phase 7 number would otherwise be taken in
    breach of a rule the repository still printed in five places, with nothing on record saying the rule had
    been set aside.
  - **The plan's argument needed one empirical premise** — that at the rates the sweep offers, k6 costs little
    enough to leave the SUT's headroom intact. It holds for k6's own cost: the figure above is small and
    linear. **It does not by itself license the conclusion below it** (see the next section).
  - **The memory pressure was not gated, by the author's decision of 2026-10-06** (development, not a
    benchmark). The consequence is stated in terms below.
- **What is citable co-hosted — one row per quantity, with the direction co-hosting biases it:**

  | Quantity | Co-hosting bias | Status | What Phase 7 must add |
  | :--- | :--- | :--- | :--- |
  | goodput | **lower bound**: the generator takes CPU from the SUT | bound | k6's concurrent CPU from the same run |
  | shed rate | **upper bound** | bound | the same |
  | μ_hit | **lower bound** | bound, **never a ceiling**. The 2026-09-06 Tier-1 figure (≈ 8000 req/s) is **not rescued**: it is a ceiling, and it was taken at *urgent* pressure. The Tier-2 figure (≈ 61 req/s) stays a planning lower bound | per mode and per sweep point (item 7.2) |
  | hit rate under load | **two-sided**: slower generation leaves more duplicate misses in flight (coalesced followers lower the measured hit rate), while `ask.js` computes it over answered requests, which excludes sheds that are always misses (raises it) | indicative | pin `h_r` to the workload's ρ ceiling or a low-load replay |
  | **μ_gen** | co-hosting depresses it, which **raises `h*`**: anti-conservative | **not citable co-hosted for `h*`** | measure it with a sequential closed-loop client and **no** load generator (concurrency 1 saturates one slot, so `b = 1` by construction) — ⟦PENDING: the author confirms that item 7.5 does this⟧ |
  | **p95** | **two-sided**: CPU contention raises it; loopback removes network RTT; k6's `http_req_duration` may omit a request sent late (a reviewer's claim, **unverified here**) | **not a bound of either kind** | reported **only** with k6's concurrent CPU from the same run, and stated as loopback latency |
  | the **1.6 footprint** | biased by pressure (below) | **indicative, unconditionally**; the run is **exploratory** under standing constraint 4 | **not** Phase 7's interference measurement |

- **The `h*` argument, corrected.** `h* > h_r` ⟺ `μ_hit/μ_gen > h_r/(1 − h_r)`, one inequality; at
  `h_r = 0.988` the threshold is **≈ 82.3**. The planning ratio is 61/0.19 ≈ 321, a margin of **3.9×**
  (61/15.6). **That is the plan's 3.8× (61 against ≈ 16 req/s; 3.90 unrounded) restated in μ_gen units, not a second cushion**, and both inputs are
  non-citable (`dev-v0` with no `run_id`; a planning figure, ADR-003). With `a` and `b` the factors by which
  co-hosting depresses μ_hit and μ_gen, a ratio measured with both co-hosted is `R_measured = R_true · a/b`,
  so the claim holds iff **`b/a > 0.257`** (≈ 0.26) at `R_measured = 321`. "A co-hosted figure is a lower bound on `h*`"
  is therefore true of the **μ_hit leg only**. `h_r` is a third term that co-hosting moves in both directions
  (table above).
- **The footprint does not satisfy Phase 7's interference clause** (*"every co-hosted number carries its
  interference measurement"*). CPU share does not measure cache, memory-bandwidth or scheduler contention
  against the embedding server, which is the mechanism the lower-bound argument runs through. A comparison
  "with and without k6" is **not runnable** (no load without a generator). Two candidate methods are not
  designed here: (a) a **matched-burner test**, **assigned to item 7.1 to design** — a synthetic CPU burner
  sized from this footprint, run beside k6, to see whether the measured quantities move; (b) the no-generator
  μ_gen measurement above, which is **item 7.5's**. The sweep's real rate grid is item 7.1's and is not defined yet: **2, 8, 16 and 32 req/s
  bracket it; they do not measure it.**
- **Read the table with its regime.** The all-hit rows run against an **idle** SUT (Ollama near 0 %); the mixed
  row against a **busy** one (77 – 97 % of a core). A footprint judged against an idle SUT says nothing about
  headroom against a busy one. At the same 8 req/s k6 used 1.94 % in run A's all-hit rows and 1.41 % in run B's
  mixed rows (−27 %). That is a **difference between two runs**, taken in different sessions (swap 8.4 – 8.5 GB
  against 9.0 – 9.2 GB, a different gateway process, an LLM runner at 14 MiB against 286 – 968 MiB), and within
  each run the rates ran in ascending order, so drift aliases with rate. It is **not** a measured property of
  the regime and it is no bound: it says only that the all-hit figure was the higher of these two. k6's RSS is set by its VU allocation (`VUS = 40` was fixed; `vus_max` was 40 in every row) and is flat
  across rates by construction; it is an allocation floor, not a response to load.
- **The LLM was mostly not resident, although `ollama ps` listed it as loaded.** The LLM runner's resident set
  (`ps rss`, sampled every fifth tick; the column "LLM runner RSS MiB" in each table) was **2,047 – 2,334 MiB**
  in the three 2 req/s rows, **13 – 19 MiB throughout in 8 of the 12 all-hit rows** (a ninth, `allhit-r8-rep1`,
  rose from 19 to 2,048 MiB inside the row) and **286 – 968 MiB in the mixed rows** while it was generating.
  Its weights were compressed or swapped out for most of the run, and the instrument's `assert_models_loaded`
  reads only `ollama ps`, which cannot tell. This does not change k6's own CPU (k6 never touches the LLM), but
  spec decision 3 ("both models resident") held in name only, the "idle SUT" of the all-hit rows had a
  swapped-out generator, and the mixed rows' 77 – 97 % SUT CPU is the CPU of a generation that was paging its
  own weights. **A later run that needs a resident SUT must gate on the runner's resident set, not on
  `ollama ps`.**
- **The cache was unbounded.** The gateway ran with `CACHE_CAPACITY` unset (unbounded, its default): every kept
  row shows `lru:` at 0 beside non-zero `t2:` counts, and the same invocation's banner in `probes.md` reads
  `cache_capacity=0 UNBOUNDED`. The banner of the recorded gateway itself was not captured, so this is an
  inference. The mixed row's tier mix therefore comes from an unbounded cache, an upper bound on hit rate that
  no deployment reaches, with the capacity ratio (0.25 × K) not in force.
- **The instrument's own cost is the same order as what it measures.** The sampler spent **2.3 – 2.75 % of a
  core per rate (2.1 – 3.1 % per run)**, more than k6 below about 16 req/s (k6: 1.0 % at 2, 1.94 % at 8). It was reduced once during the
  shakedown (SUT processes are sampled every fifth tick; it had been ~3× k6's cost) and is reported beside
  k6's figure in every row. **Phase 7 inherits it** if it runs the sampler at 1 Hz with these calls and
  should state it, or lower the frequency, or replace the `ps` and `sysctl` calls.
- **Pressure.** The reading is **raw and never mapped to a colour**: the repository says `0` is green, the
  sysctl read **2** throughout (one row's minimum was **1**), `memstatus_level` ran 28 – 55 %, **swap in use was
  8.4 – 9.2 GB and growing across the session, and every kept row shows swap-in or page-in activity** (up to
  7,980 swap-ins and 11,512 swap-outs in one row). Background daemons held the CPU at the start
  (`translationd` 46 %, `modelcatalogd` 38 %, `mobileassetd` 30 % in the top-5 before run A). Paging inflates
  CPU readings and shrinks RSS, so **the figure is indicative whatever the zone was**. This is the divergence
  from `Final_Proposal.md` §7 (`:343`) and §9.4 (`:461`), which discard a run that leaves green: **this run was
  not gated and is classified exploratory.** *Exploratory* here means: kept as a development characterisation,
  **not citable and not an input to any result**. It is **not** a run that standing constraint 4 would accept
  (a run outside green is discarded and repeated): that constraint is **unamended**, and this run falls outside
  it only because it is not a thesis run, by the author's decision of 2026-10-06. No number in the results chapter is
  sourced from this table; Phase 7's footprint comes from Phase 7's own runs. The encoding of
  `kern.memorystatus_vm_pressure_level` is **unverified** (the repository's `0 = green` may be wrong; XNU is
  recalled as returning 1 / 2 / 4), and if so `make measure`'s `!= 0` gate can never pass. That is outside this
  decision and is recorded for the author.
- **The pre-registration, and what it is worth.** A and B were fixed before any recorded file existed, so the
  rule could have sent the ADR to a mitigation. The author chose the values **after** being told that the
  exploratory shakedown, which is not evidence, had shown about 1.8 % and about 23 MB, so the rule was unlikely
  to bind, and it did not (margin 5.2× to A, 8.9× to B). The outcome is a statement about k6's own cost and
  nothing more.
- **There is no p95 headroom threshold.** An earlier draft carried one. It was dropped: a value fixed after
  seeing this table is a choice of which rates' p95 become citable. In its place, with no parameter
  (`super-plan.md`'s first option): **every co-hosted p95 is reported with k6's own concurrent CPU from the same
  run.** The sampler wraps any k6 invocation for that reason.
- **Alternatives:**
  - **A second machine.** None exists and none is dated.
  - **Keep the off-box rule and run co-hosted anyway.** Rejected: it leaves every Phase 7 number in breach of a
    frozen rule with nothing on record, which is the silent-deviation failure this log exists to prevent.
  - **Pin k6 to the efficiency cores with `taskpolicy`.** Not evaluated: the pre-registered rule did not call
    for a mitigation. A possible response if a later run exceeds A.
  - **An in-process closed-loop generator.** Rejected: a closed loop cannot saturate the target, which is the
    whole subject of S1.
- **Consequences:**
  - **Not measured, and not claimed:** interference with the embedding server; any rate above 32 req/s; the
    Tier-1 μ_hit probe regime (~400 req/s), which `super-plan.md` calls a different regime and which this entry
    records as **not rescued**; the footprint under green pressure; and the footprint against v1 content (the
    workload was the built-in smoke set and seeded variants; nothing from `data/`).
  - **Item 7.1** designs the interference method; **item 7.5** measures μ_gen without a generator (⟦PENDING⟧
    above); **item 7.2** owns `mu_hit.js`'s verdict logic. Co-hosted, a non-zero `dropped_iterations` cannot
    tell the target saturating from k6 starving itself, and `mu_hit.js`'s verdict line (`mu_hit ~= X`) prints it as if it were a
    ceiling. This entry names that and does not change it.
  - **`interfaces.md:164` records a lost measurement, not merely stale wording.** It promises "off-box
    end-to-end" latency, and that measurement will now not exist: co-hosted p95 is loopback latency and
    excludes the network. The contract is **not** edited here (a v0.13 bump and the contract phase for a
    sentence about a record this item does not touch); this entry is where it is recorded.
  - **Nothing from this footprint reaches a result.** What Phase 7 may cite is the table in this entry's
    second section, with the "what Phase 7 must add" column.
  - **What the sampler does to the SUT's cache.** `make footprint` **deletes** the `t1:`, `t2:` and `lru:`
    keys of the Redis the SUT uses, at the start of a run and before every mixed repetition (never `corpus:`),
    and **refuses to run while `dep:` or `entry:` keys exist** (the dependency region has one writer once C2
    is built; a deletion from outside would leave an unpurgeable entry with no error). The Makefile banner
    and comment now say so, `NO_FLUSH=1` skips it (refused with the mixed row), and the author's confirmation of
    this behaviour, which went beyond the single `make demo-reset` that decision 9 covered, is **pending**
    (`approvals.md`). Item 6.3's pre-populated static-cache arm must not meet this tool.
  - **The instrument changed after the recorded runs, and the numbers did not.** Review added guards (a wrong
    process, sampled CPU far below `wait4`'s total, many discarded ticks, a flush that spares the dependency
    region and follows `--redis-port`), the LLM runner's RSS column, a non-zero exit status when rows are
    excluded, and file hashes in the header. The tables of both runs were **regenerated from the stored CSVs**
    with the changed module and every number, the fit and every exclusion are identical
    (`evidence/provenance.md`). The sampler and `ask.js` were uncommitted when the runs were taken, so the
    headers carry no hash of them; `provenance.md` says what is and is not recoverable.
  - **Run history, kept as it happened.** Run A's three mixed rows died (k6 exit 107: a relative `--out`; k6
    resolves `open()` against the script's directory) and are excluded in its table with their flags; the
    mixed row was taken again as run B, in its own directory, after the fix and a green `/verify`. Neither was
    edited. `ABANDONED` and `GENERATION_FAILED` are **vacuous for the all-hit regime** and are not claimed
    settled for the mixed one (the log counter cannot tell them apart; every kept row had `error_rate = 0` and
    k6 exit 0).
- **Invalidates:** *none — no runs yet.* `experiments/results/` holds no run and no k6 footprint was ever
  recorded. It **relabels** the 2026-09-06 μ_hit probes, which were never citable (co-hosted, `dev-v0`, no
  `run_id`). What it **supersedes** is prose, not a value: the off-box wording listed above, **and the "lower bound on
  `h*`" wording** at `CLAUDE.md:162-167`, in `super-plan.md` (Phase 7's exit line, item 7.2's Done-when and
  "Measuring without a second machine", which now carries a pointer here) and at `Final_Proposal.md` §7 `:345`
  and §9.4 `:460`. Those stand until the author edits them: **read them through the corrected argument above.**

### ADR-002 — `v1` draws from six Amazon-PQA leaves, mapped onto four departments
**Decided (data)** · 2026-10-04 · *`data-card.md` §1–§3, `docs/work/2026-10-03-pqa-category-choice/`*

`v1`'s product catalog and question workload come from six Amazon-PQA leaf files, mapped onto four
store departments. The department is the `category` value that product and policy records share —
the product↔policy join key of `data-card.md` §2 requirement 1. PQA has no department-level file;
every one of its 100 files is a leaf.

| `category` | Leaf file(s) | Pool under the proposed filters |
| :--- | :--- | ---: |
| `phones` | `unlocked_cell_phones` | 1,811 |
| `laptops` | `traditional_laptops` | 1,312 |
| `electronics` | `led_&_lcd_tvs` + `over-ear_headphones` | 302 + 399 |
| `furniture` | `chairs` + `home_office_desks` | 796 + 339 |

About 150 products, ~38 per department. The source bytes are pinned by sha256 in `data-card.md` §1.
*Pool* = products with 5–50 questions after removing price, stock and carrier questions, ≥ 3
bullets, no warranty term in their own prose, and at least one near-duplicate question pair
(content-word Jaccard 0.45–0.99, exact repeats excluded). The filters are proposed, not frozen;
they are fixed at `super-plan.md` item 3.2.

- **Rationale:** The author required departments a shopper recognises over PQA's narrow leaves.
  Every leaf clears the ≥ 50-products-per-category floor (from ~150 products over ≥ 3 categories)
  at least **6×**. Published return windows take **three distinct values** across the four —
  **14 / 30 / 30 / 90 days** for phones / laptops / electronics / furniture on Target's own
  returns page. Laptops and electronics share 30 days by design. `data-card.md` §2 requirement 2
  asks for differing **warranty** windows as well, and on current evidence that holds only weakly:
  ~1 year for phones, laptops and electronics against multi-year furniture, from **secondary**
  sources. A primary citation is owed before authoring, and the authored warranty terms may need
  to differ more than the published ones do. Opposing conditions of G5's kind are available from
  primary sources (opened vs unopened phones and furniture; new vs renewed laptops) and from
  traffic (domestic vs international warranty: 21.6 % of phone and 26.4 % of laptop warranty
  questions).
- **Alternatives:**
  - The leaf set `inkjet_printers`, `quadcopters_&_multirotors`, `chairs`, `mattresses` —
    recommended first on secondary measures and rejected by the author as too narrow. The
    evidence stays in the trail.
  - `carrier_cell_phones` for phones — dominated by `unlocked_cell_phones`: pool 387 against 2,260
    after the carrier filter, at the same carrier-question rate (~33 %).
  - **ePQA** (Amazon Science) as a replacement source — CDLA-Sharing-1.0 permits redistribution,
    which PQA's terms do not, but 2.66 questions per product and 0.3 % near-duplicate clustering
    give no traffic redundancy for a cache study. Kept instead as a **validation set** for the
    answerability filter: 194 questions in these six leaves carry ePQA's human labels.
  - Ten further sources were surveyed (AmazonQA, hetPQA, semiPQA, xPQA, HomeDepotQA, McMarket, JD
    product QA, Flipkart, Bitext, DRIP-R). None combines product content, real questions and
    per-product redundancy.
- **Consequences:**
  - Item 3.2's selection rule must add an **answerability filter**. Only ~20–23 % of real product
    questions are answerable from product specifications (ePQA 22.9 %; Flipkart ~20 %), so every
    pool above is an **upper bound** until that filter exists.
  - Natural within-product paraphrasing is low: 5–14 re-asks per 100 questions at cosine ≥ 0.85
    under the frozen embedding. **Generated paraphrases become Tier 2's volume source.** Natural and
    generated pairs are reported separately, and traffic redundancy is modelled by Zipf, never
    inherited from PQA, whose public Q&A board deduplicates what gets posted.
  - Real paraphrases and traps share the 0.80–0.85 cosine band in natural traffic (*"wifi?"* ~
    *"wi-fi?"* at 0.806 against *"USB ports"* ~ *"Ethernet port"* at 0.801). This is RQ2's premise
    observed before any rule is applied, and the B-within stratum can draw on it.
  - The policy corpus grows from 8 to ~13 documents (fixed at item 3.3). `electronics` contributes
    lookalikes but no primary-sourced condition pair. `laptops` and `electronics` share 30-day
    terms, which is where namespace partitioning refuses a safe reuse.
  - `data-card.md` §3's statement that PQA contains no policy questions is withdrawn. Policy
    *wording* can be sampled (thousands of warranty and return questions per leaf); policy
    *grounding* stays authored.
  - The raw files live in `data/raw/pqa/`, gitignored permanently, and are never redistributed.
    The builder verifies sha256 and a non-zero parse rate; the S3 ETags are multipart with an
    unpublished part size and cannot be checked.
- **Invalidates:** none — no runs yet on `v1`. `dev-v0` results stay non-citable, unchanged.


### ADR-003 — The generation envelope serves one slot; the admission pool bounds queueing, not memory
**Decided (frozen)** · 2026-10-04 · *`Makefile` envelope block, `experiments/scripts/env_check.py`, `gateway/cmd/gateway/main.go`, `admission/pool.go`, `interfaces.md` Versioning, `CLAUDE.md`, `README.md`, `super-plan.md`; trail `docs/work/2026-10-04-resolve-f1/`*

**Amended by ADR-041 (2026-12-04): the frozen Ollama version is 0.40.19, not 0.33.2.** The slot count stays 1.

The frozen generation slot count is **1**, meaning the slots the model runner actually serves, which
`make env-check` verifies against the live runner. The gateway grants one admission permit. Ollama
0.33.2 refuses parallel requests for the `qwen35` architecture (Qwen 3.5 is a hybrid, with Gated
DeltaNet in three of every four layers) and launches its runner at `-np 1` whatever
`OLLAMA_NUM_PARALLEL` requests. **The frozen value 4 was never served.** `num_ctx = 8192` is
unchanged. The Ollama server version (**0.33.2**) and the LLM weights blob
(`sha256-7a3a8d55…6e8f520`) join the envelope. Both are pinned in the Makefile and checked by
`env-check`.

- **Rationale:**
  - **F1, confirmed 2026-10-04 (`docs/work/2026-10-04-resolve-f1/evidence/`).**
    - The live server ran with `OLLAMA_NUM_PARALLEL:4`. In 26 / 26 `qwen35` loads it logged
      `"model architecture does not currently support parallel requests"` and launched
      `-np 1`, with `n_slots = 1`.
    - On the spike build: 5 / 5 `qwen35` runners at `-np 1`, and 9 / 9 server starts
      *requesting* 1. The launchd pin that requested 4 was created on 2026-08-19, four days
      after the spike.
    - Corroboration: a four-request batch submitted at ≈ 19:03:22 on 2026-08-15 completed
      serially, at 11.3 / 16.6 / 26.4 / 30.2 s (`~/.ollama/logs/server-5.log:1142-1245`,
      at `-c 4096`).
    - No surviving log shows a `qwen35` runner with more than one slot.
  - **The W5 spike pre-registered this branch:** *"admission pool admits one generation at a
    time … degenerates to a mutex … proposal §5/§6.2 must be reframed around queueing and
    shedding."* It fired, and this entry takes it.
  - **One slot is the only value where the permit count equals what the server serves.** Any
    surplus permit queues requests inside Ollama, where the gateway can neither see nor shed them.
- **Alternatives:**
  - **Keep requesting 4 and size permits separately.** Rejected: an environment value that has
    no effect.
  - **Make 4 real**, with a model Ollama parallelises or a raw `llama-server -np 4`. Excluded:
    the generation model is frozen, and the second is a serving-stack change. A dense model also
    multiplies KV memory. The frozen model caches only 6 of 24 layers: 12 KiB per token, 96 MiB
    at 8192 (measured). The W5 figures for the dense candidates are unproven at 4 slots for the
    reason above, and Gemma 4 E2B already failed at one slot (7.7 GB).
  - **Upgrade Ollama.** Not now: support is unknown, and it is a mid-study stack change.
  - **A machine-wide launchd pin at 1.** Rejected in favour of removing the pin. It had no effect
    on either thesis model (`nomic-bert` ran 48 / 48 at `-np 1` under 4), and it would take
    parallel slots from other projects' models. The pin, `com.thesis.ollama-env.plist`, was
    therefore removed on 2026-10-04, and a copy is kept in the trail's `evidence/`.
  - **Re-running the W5 batch to test the relabelling.** Dropped: it cannot recover the
    2026-08-15 batch, and it would run on a different build.
- **Consequences:**
  - **S2 is restated.** The admission pool protects **queueing delay and goodput, not memory**.
    Memory is fixed when Ollama loads the runner, at its slot count, and admitting requests adds
    none. Under offered miss load above μ_gen:
    - admitted latency stays ≤ (1 + q) · S, where S is one service time and q the queue budget;
    - overload surfaces as counted `503`s;
    - goodput does not collapse.

    *"Bounds in-flight generation to what memory can hold"* is withdrawn everywhere live.
  - **Four §H fields change meaning:**
    - `shed`: the request would have waited more than q service times;
    - `t_permit_wait_ms`: all of the generation waiting;
    - `permit_queue_depth`: the whole queue;
    - `t_generate_ms`: loses the Ollama-internal wait it absorbed under 4 permits.
  - **The queue default moves 8 → 2** under the unchanged `2 × permits` rule. At one slot, q
    sets the S2 shed rate directly. As an M/M/1/K illustration at ρ = 0.8: ≈ 17 % shed at q = 2,
    against ≈ 3 % at q = 8. So **q is a pre-registered parameter of item 7.5**, recorded per run,
    and no shed rate is read at an unregistered default.
  - **μ_gen ≈ 28.2 tok/s and 0.19 req/s are planning figures until Phase 7.**
    - 0.19 req/s = 28.2 ÷ ~150 output tokens, with no ×4.
    - The label "aggregate at `OLLAMA_NUM_PARALLEL = 4`" is withdrawn.
    - On all surviving evidence, every `qwen35` runner served one slot. The batch that produced
      28.2 is in no surviving log, and its method is unrecorded: the token definition, the prompt
      and the output length.
    - Planning arithmetic only: S1's h\* > 0.988 holds for any μ_gen < 61 × (1/0.988 − 1) ≈
      0.74 req/s at the co-hosted μ_hit.
  - **The spike grid's `NUM_PARALLEL` axis is void,** and with it the "nearly flat footprint"
    memory-proxy rationale. "Largest cell that held green" rests on `num_ctx` alone. The 1.7 GB
    resident is a one-slot figure, consistent with this entry. (**Amended by ADR-017,** read with `footprint`:
    1.7 GB was Ollama's own estimate, `/api/ps` 1.588 GiB; the measured footprint at load is
    3.03–3.07 GB.)
  - **The proposal's promised `OLLAMA_NUM_PARALLEL` sweep (§6.2) cannot be run** on this model and
    stack. It is withdrawn, pending the advisor's view.
  - **Version and identity are checked, and the pin is held.**
    - `env-check` compares `/api/version` and the weights blob in three places: the tag's
      `FROM`, the runner's `--model`, and the runner's `/props` `model_path`.
    - Ollama.app's auto-update is **off** (app DB `auto_update_enabled = 0`, 2026-10-04). It moved
      0.32.13 → 0.33.2 unattended on 2026-09-01.
    - **Restore artifact:** `Ollama-darwin.zip` v0.33.2, 194,977,237 bytes,
      `sha256:2e35765d941f51e6947f6ce33cb6b66d82c287780f5b64d0f71381067e0c1fa6` (the
      GitHub-published digest),
      `https://github.com/ollama/ollama/releases/download/v0.33.2/Ollama-darwin.zip`.
    - **Launch method:** Ollama.app. Its server logs to `~/.ollama/logs/server.log` and runs
      `OLLAMA_CONTEXT_LENGTH 262144`, which the service overrides per request with `num_ctx`.
  - **`env-check` reads the live runner.**
    - It takes the one `llama-server` serving the frozen blob as a child of the server on
      `OLLAMA_BASE_URL`. Its argv (`-np`, `-c`) and its own `/props` (`total_slots`, per-slot
      `n_ctx`) must agree.
    - It loads both models (~2.1 GB) to do so, fails closed when anything cannot be established,
      and prints an `ENVELOPE` line a run can be re-checked against at its end.
    - This deviates from `super-plan.md` item 1.1's wording ("from the Ollama server log"), because
      the log's location depends on how Ollama was launched.
  - **Run rule: no use of the Ollama app during a run.** Its selected model is the frozen model at
    context 262144, so one chat takes the only slot and reloads the runner, with no error.
  - **Forward, for P1:** the run manifest records the `ENVELOPE` line and the gateway's logged
    `permits`, and asserts they agree.
  - **Write-up:**
    - Item 8.2 frames admission control as queueing and shedding at one slot.
    - The limitations state that the backend serves one generation stream, so gains are measured
      against it, not against a batched backend.
    - Affected `Final_Proposal.md` lines (gitignored prose, not edited here): §3 `:105`; §6.0
      `:260`; §6.1 `:275`; §6.2 `:282`, `:284`; §7 `:330`, `:337`, **`:338` (now false)**, `:339`;
      §9.1 `:381`; §9.4 `:469`; §11 `:569`.
- **Invalidates:**
  - **No `run_id`:** none exists.
  - **Relabelled:** μ_gen ≈ 28.2 tok/s and 0.19 req/s become planning figures from a one-slot
    server.
  - **Void:** the W5 spike grid's `NUM_PARALLEL` axis, and the memory-proxy rationale built on it.
  - **No admission number is voided,** because none was recorded. The only one, a 4×200 / 4×503
    mechanism check on `dev-v0`, was never citable.

### ADR-004 — The unfiltered Tier-2 phase is retired in code
**Decided (method)** · 2026-10-05 · *`gateway/internal/httpapi/cascade.go`, `handler.go`, `types.go`, `reuse/rule.go`, `reuse/lane.go`, `telemetry/evallog.go`, `cmd/gateway/main.go`, `Makefile` (demo step 4), `interfaces.md` v0.10; trail `docs/work/2026-10-05-retire-unfiltered-phase/`*

Configuration 4's Tier-2 cascade issues **at most one** vector search, scoped to the query's
namespace, which is derived from that request's retrieval. The unfiltered (global) k=1 search that
used to work the τ gate is removed, together with the `τ_high` short-circuit (`REUSE_TAU_HIGH`)
and the inline `similarity_only_decision` record field. The gateway refuses to start when
`REUSE_TAU_HIGH` is non-empty. This ratifies the retirement that `interfaces.md` v0.9 described and
`Final_Proposal.md` named as awaiting a decision record.

**What this does not ratify.** The served rule stays **similarity ∧ namespace**: θ is computed but
not consulted (finding F-K, `super-plan.md`), and the support gate is not built. `overlap_decision`
is configuration 4's support-off verdict, logged as a counterfactual. A run's TIER2_HIT count is
therefore **not** configuration 4's until F-K is fixed.

- **Rationale:**
  - **v0.9 had already retired the phase in the contract, but the code still ran it.** It searched
    outside the namespace the rule enforces, so on a refusal it could only report an entry the rule
    would never serve. It also cost a second Redis search on every Tier-2 hit.
  - **No served decision changes**, checked twice rather than argued.
    - **Why it holds.** The scoped candidates are a subset of the global ones, and the frozen FLAT
      index is exact. So the scoped nearest's similarity is at most the global nearest's.
    - **The checks.** The impact analysis deleted the phase in a scratch copy. The design review
      implemented the final contract as written. Both ran the item 1.2 suite. Only two reported
      fields of one declared test changed, and every cache outcome, status, answer and side effect
      held.
    - **Preconditions:** one cache snapshot; `REUSE_TAU_HIGH` unset (it was, everywhere); the FLAT
      index. Under HNSW the subset argument fails.
  - **Two reporting defects close with it:**
    - **F-E:** a failed retrieval reported a band entry with a zero overlap.
    - **F-G:** the counterfactual was computed on the global nearest rather than the served entry.
  - **Why `τ_high` was disabled before this:** the reasons `reuse/rule.go` carried, kept here when
    the field went. They were measured on **dev-v0 and are not citable**:
    - across 17 labelled probes, traps and correct reuses interleaved: the worst trap scored
      0.9685, and only one of seven correct reuses (0.9899) sat above it;
    - once retrieval ran concurrently with the embedding, a short-circuit saved no latency;
    - on 2026-09-09, the old default of 1.0 fired live. The byte-identical question asked about two
      products embeds to the same vector (similarity exactly 1.0), and one product's answer was
      served for the other's question with no namespace check.
- **Alternatives:**
  - **Keep the phase, disabled.** Rejected: it still runs the global search and still reports the
    global nearest on every refusal, which the rule never judges.
  - **Keep a display-only global search** so a cross-namespace lookalike still shows a high
    similarity in the demo. Rejected by the author (D1): it would pay a search on every request to
    report a number no decision uses.
  - **Retire `entered_band`** instead of restating it. Rejected: it breaks two item-1.2 tests outside
    the two that 1.2 declared 1.3 may change.
  - **Build configuration 3 now.** Out of scope: that is configuration selection, F-K's item.
- **Consequences:**
  - **What the reported fields now mean** (D1–D7, under unchanged key names):
    - `similarity` is the nearest entry within the query's namespace, or null.
    - `entered_band` means a same-namespace candidate cleared τ.
    - `source_overlap` and `overlap_decision` are computed only for that candidate. They are null on
      a retrieval failure, and on every refusal.
    - `t_search_ms` is one span, null where no search ran.
    - `reuse_rule` in the §H record appears on below-τ refusals too. The HTTP response carries it
      only on a TIER2_HIT.
  - **`entered_band` ≡ TIER2_HIT** while θ and the support gate are outside the served decision.
    This yields two invariants:
    - **I1, the metric.** *% reaching the provenance check* = among records with
      `similarity != null`, the share with `reuse_rule` ∈ {`namespace`, `composite`}. It is 1.0 by
      construction, so a gate re-added before the lane rule drops it.
    - **I2.** `entered_band ∧ cache ≠ TIER2_HIT` never occurs. One would mean the Redis TAG filter
      and Go's `MatchNamespace` disagree.

    I1 rests on the extension field `reuse_rule`, which v0.10 names in §H so that it is not dropped.
    `Final_Proposal.md`'s *"1.0 by construction"* stays true and is not edited.
  - **`refusal_cause = NAMESPACE`** is unreachable in configuration 4 except through a filter/Go
    disagreement. "No in-namespace candidate" is not a namespace refusal (item 2.3 must not code it
    as one).
  - **Configuration 3 has no code path.** `REUSE_TAU_HIGH` was the only way to serve on similarity
    alone over the whole cache. `cache.Store.NearestTier2` is kept as configuration 3's primitive.
    Configuration 3's served rule, the static-cache arm and the join script that *decisions changed
    by provenance* needs have no `super-plan.md` item yet. Until they exist, that metric has no
    derivation.
  - **A filter that matches nothing now looks like a cold cache** (`similarity` null, no Tier-2 hits).
    On a warm cache with a Tier-2 hit rate ≈ 0, rule out the filter first. `make demo` step 3 is its
    live witness.
  - **`make demo` step 4** prints only what the response carries. Its header and its UI hint still
    tell the old cross-namespace story, and are left for a demo pass.
- **Invalidates:** **none — no runs yet.** `experiments/results/` holds no run. Logs written before
  the 1.3 commit carry the old meanings under the same keys, and the `similarity_only_decision` key
  is the only in-log discriminator until P1's manifest records the gateway SHA. **Never mix the two
  in one figure.** The Tier-2 planning figure (≈ 61 req/s) stays a valid lower bound: removing a
  search cannot lower μ_hit.

### ADR-005 — Served answer text is stored content-addressed in `raw/answers/`
**Decided (method)** · 2026-10-06 · *`interfaces.md` §H v0.11, `gateway/internal/telemetry/evallog.go`, `gateway/internal/httpapi/handler.go`, `gateway/cmd/gateway/main.go`, `.gitignore`, `super-plan.md` 5.4; trail `docs/work/2026-10-06-answer-text-storage/`*

The gateway writes the **text of every answer it serves** to
`results/{run_id}/raw/answers/{answer_sha256}.txt`: content-addressed, one file per distinct hash,
byte-exact, written by the evaluation logger's own writer **before** the record line that names it.
A run in which any named hash has no file, any line failed to encode or write, an answer and its hash
disagreed, or the log failed to close, is **INCOMPLETE** and not admissible. `experiments/results/*/raw/`
is **gitignored**. This is the decision `super-plan.md` item 1.5 said §H needed before it could change.

- **Rationale:**
  - **The judge runs offline with the generator unloaded**, and §H recorded `answer_sha256` and never
    the text. The only other copy is the cache, a **bounded LRU** the gateway evicts from
    (`CACHE_CAPACITY = round(0.25·K)`), so by judging time most hashes named nothing. A hash with no
    text behind it is a key to nothing.
  - **Re-generating is not an alternative.** The Modelfile sets `temperature 1` (U8), so a second
    generation can be a different answer, and §H already requires the hash to come from what was served.
  - **Content-addressed**, because 5.1's work list is the set of distinct answers, and a directory of
    them is that list. Under Zipf redundancy hits dominate, so a per-request copy would grow with the
    hit count, not the distinct-answer count.
  - **Written by the logger's writer, before the line**, so the order is structural. Nothing at a
    call site has to be remembered, and a record dropped or skipped loses its line and its file
    together.
  - **A guard** refuses to write a file whose bytes do not hash to the record's hash. It catches a
    call site that sets the hash and skips the text, which would otherwise publish an empty file
    under another text's name: that passes every "file exists" check and is wrong.
- **Alternatives:**
  - **Inline the text in every `requests.jsonl` record.** A record without its text becomes
    unrepresentable, which is its strength. Rejected: the plan names the directory; the file grows
    with the hit count; every analysis that parses it for latency or hit rate would read text it
    never uses.
  - **One `raw/answers.jsonl`**, a `{sha, text}` line per first sighting. The smallest version, and a
    real rival: it drops temp-file publication, the three-step `Open`, the `EEXIST` question and the
    per-file Spotlight and APFS (≥ 4 KB per file) cost. It loses atomic per-answer publication (a full
    disk leaves a torn line, not no file) and open-by-hash. **Rejected by the author's default**
    (2026-10-06), because the plan names the directory and 5.1 reads by hash. Reversible: only the
    writer and the §H layout wording change.
  - **A separate `AnswerStore` called from `Ask`.** Rejected: the handler gains an I/O concern and a
    second failure counter, and the file gets no ordering against the record.
  - **Write at `cache.Put`.** Rejected: it covers MISS only, and a hit on an entry that predates the
    run is exactly the case where this run has never written the text.
  - **Keep the text in Redis.** Rejected: bounded LRU, and the next run may flush it.
- **Consequences:**
  - **The invariant** (§H v0.11, rule 5). It holds in a run that is not INCOMPLETE, not in every run:
    a failed write still writes its line, which then names a hash with no file, and a line that fails
    to encode after its file was linked leaves a file no record names. Both are counted and make the
    run INCOMPLETE.
  - **The INCOMPLETE conditions are a Research Requirement** in the terms of `requirements.md`
    (violating one voids a result silently). The skeleton assigns no IDs yet, so none is numbered. They
    are: dropped records; a failed line write; a named hash with no file; an answer/hash mismatch (a
    **guard refusal**, never cleared by a later retry, because it means a call site skipped
    `SetAnswer`); a failed close.
  - **The verdict lives in the exit status and the log until P1 lands.** *Recoverable from `raw/`
    alone* holds; *admissible from `raw/` alone* does not.
  - **A `Link` that returns `EEXIST` is treated as success (the file already exists), and that is safe because of the directory,
    not because of SHA-256.** `Open` creates `answers/` with a non-recursive `Mkdir` after claiming the
    run id by exclusive create, so the directory is fresh, and the writer goroutine is the only thing
    that creates files in it. A later change that resumes a run or switches to a recursive `MkdirAll`
    would break exactly this and could silently accept a corrupt existing file.
  - **Invalid UTF-8 is unreachable**, not merely excluded: `AnswerChunk.text` is a proto3 `string` and
    protobuf-go validates it on unmarshal; cached answers come from those texts.
  - **Cost on a measured path.** Hit path: one string-header assignment, since the hash was already
    computed. Writer goroutine: a map lookup per record, and per distinct answer one create, write,
    chmod, close, link and remove. **Measured (plan step 7, `evidence/drain-rate.md`; exploratory, pressure level 2, not citable):** an
    already-seen record adds nothing measurable (≈ 4 µs, the pre-1.5 line cost), and a first sighting adds
    ≈ 440 µs (about 110× a line write), so the writer sustains ≈ 2,250 first sightings/s. Distinct answers
    are at most `0.25·K`, so a drop needs a worst-case burst of them at a high offered rate: above ≈
    16,300 req/s for K = 2,000, ≈ 5,200 for K = 5,000, ≈ 1,450 for K = 10,000, and any burst of ≥ 4,096
    first sightings (K ≥ 16,384) overflows on its own. At the planning figures (generation ≈ 0.19 req/s,
    Tier-2 ≈ 61 req/s) the margin is ≥ 35×; **only a Tier-1-heavy phase at thousands of req/s over a
    large K, in its first seconds, can drop.** A Phase 7 run of that kind checks `Dropped()` and
    `AnswersMissing()` first. Spotlight and the gateway under load are not measured. Not a `Dropped()` assertion: a tight `Log` loop would
    manufacture drops with or without this change.
  - **Limits, stated rather than fixed here:**
    - **F-F:** a record logged after `Close` is skipped and uncounted. Not widened: the CAS at the start
      of `Close` fixes the skipped set, not how long `Close` takes.
    - **`Log` racing `Close`** panics inside `Ask`'s deferred emit, where `net/http`'s per-connection
      recover swallows it: a lost record with only "http: panic serving" on stderr.
    - **`SIGKILL`** loses what is still buffered, records and answers together; a killed run is
      discarded either way.
    - The store proves **a file with the right hash exists**; it does not prove the serving path sent
      the client the bytes it logged beyond the paths the tests drive.
  - **Publication.** `experiments/results/*/raw/` is gitignored (decided 2026-10-06). `requests.jsonl`
    already carried verbatim PQA `query_raw`, and this adds LLM text grounded on PQA chunks;
    redistribution is not granted and the remote is public. `manifest.yaml` stays trackable. **Follow-on
    for `super-plan.md` 5.4:** a clean checkout no longer carries `raw/`, so "regenerate every figure
    from `raw/` on a clean checkout" now means *plus the raw archive*; 5.4 designs how that archive is
    kept and restored. With `raw/` outside version control, git no longer enforces that a finished
    run is write-once, and an edit to one would leave no trace; a hash manifest of `raw/` is not
    planned, and belongs with 5.4 and P1.
  - **Spotlight.** `/` is indexed on this machine, so each new `raw/answers/*.txt` is imported by
    `mds`/`mdworker` during the measured window (up to `0.25·K` files in the static-cache arm's
    first-sighting burst). Unmeasured. ⟦PENDING: the author's call: exclude `experiments/results/` from
    Spotlight as a run precondition, or measure it. Needed before Phase 3⟧.
  - **For 5.1** (flagged, not decided): the verdict key must be `(query, answer)`, not the bare hash,
    and the delimiter in `sha256(query ‖ answer)` is unspecified. `super-plan.md` 5.1's "deduped by
    `answer_sha256`" needs rewording. **SOURCE text is not stored**, and under `mutation: on` is
    recoverable only if the mutation harness writes the applied update set with epochs into `raw/`.
  - **U8** (temperature 1): whether it gates item 1.5 is the author's call (`approvals.md`, open
    question 7). This ADR is written on the reading that it does not, because the store keeps whatever
    was served. It bears on 5.1, where hash dedupe saves nothing if every miss produces a new text.
- **Invalidates:** none — no runs yet. A log written before the 1.5 commit has no answer store, so its
  answers are not recoverable and **it cannot be judged**.

### ADR-006 — `t_generate_ms` means "this request's own `Answer` call was attempted"
**Decided (method)** · 2026-10-06 · *`interfaces.md` §H v0.12, `gateway/internal/httpapi/handler.go`, `super-plan.md` finding F-H; trail `docs/work/2026-10-06-fh-generate-ms-on-abandoned/`*

The evaluation log's `t_generate_ms` is non-null **iff this request's own `Answer` call was attempted**,
whether it succeeded or not (for a record with a non-empty `cache`; a leader that panics after `Answer` is
logged with `cache: ""` and no value). The gateway now carries it on `ABANDONED` and `GENERATION_FAILED` leaders
that reached `Answer`, where it previously carried it on a MISS only. §H is amended to say so (v0.12,
doc-only). No field, key, wire shape or frozen value changes.

- **Rationale:**
  - **The code left a stage that ran with no span**, against the intent of §H's note that a `t_*_ms` is
    null where its stage did not run (a one-directional rule, so this is a tightening, not a breach). The
    stage (the gateway's span around `ragclient.Answer`) ran on a failed or cancelled attempt, and the
    closure computed the duration, then dropped it on every non-success path.
  - **It answers two questions that were unanswerable.** *Did an abandoned request's own `Answer` get
    attempted?* Before, only a filter on `permit_queue_depth >= 1` selected one subset and could not see a
    request that took `Acquire`'s fast path and left. *How long did a failed generation take?* The
    duration separates an immediate failure (ms) from a long one (s). It cannot separate an upstream hang
    from a slow generation: under k6 both read ≈ 120 s minus the time before `Answer`, and a hang already
    lands in `ABANDONED`.
  - **Why a contract entry for a one-line fix.** The field's *presence* used to mean exactly
    `cache == MISS ∧ ¬coalesced`. It no longer does. An analyst reading the example comment who selects
    MISS service times by presence would take in ABANDONED durations censored near 120 s and bias μ_gen,
    silently. The selection rule must live where the field is defined, not in a trail.
- **Alternatives:**
  - **Leave §H unchanged and record the rule in the trail.** Rejected by the design review: the example
    comment *"null unless generation ran"* can be read as forbidding the new values (the fast-path
    dead-context request makes no RPC), and a trail is closed when its task is.
  - **A new field** (`reached_server`, an RPC-sent timestamp). Rejected: a new §H field is a contract
    decision this bug does not need, and `t_generate_ms` plus the threshold below is enough.
  - **Also move `rec.Coalesced = shared` above the outcome switch.** Rejected for now: the same flaw, but
    a **second measurement change** (an extension field would appear on SHED, ABANDONED and
    GENERATION_FAILED records, and a follower of a shed leader would read SHED plus `coalesced`). Recorded
    as a finding next to F-D.
  - **Copy the value inside the closure** rather than after `Do`. Rejected: it changes the leader-panics
    path for no gain.
- **Consequences:**
  - **Per-statistic selection** (§H v0.12 field note): service-time and μ_gen select
    `cache == "MISS" ∧ t_generate_ms != null` (a MISS follower's value is null, a leader's is not, so this
    is exactly what presence selected before; `coalesced` is an extension field §H does not define and is
    **absent**, never `false`, on a leader), and while F-L is open that is necessary but **not
    sufficient**; permit-occupancy statistics may select on presence, but `t_generate_ms` is a **lower
    bound** on a MISS's hold (the permit is held through write-back) and no permit exists when admission
    is disabled; filters use `!= null`, never `> 0`.
  - **What a null means after the fix:** on GENERATION_FAILED a follower; on ABANDONED either a request
    that left while queued or a follower (`coalesced` is set only on a served MISS), so the two cannot be
    told apart offline except by a `t1_key` time-interval join. **F-L** is the `super-plan.md` finding that
    `rag.server` keeps generating after its RPC is cancelled; **F-D** is the one that a coalesced follower
    inherits its leader's cancellation.
  - **ABANDONED's value is censored** (F-L): at most the generation's true duration, and silent on
    whether `rag.server` finished. It tightens the orphan upper bound; it does not turn it into a count.
  - **The "RPC never left" split needs a threshold, and the threshold is pre-registered before anyone
    looks at the distribution.** *Default: 1 ms.* The gap defends the split, not the number: microseconds
    for an RPC that never left against seconds for one cancelled during a real generation. The failure
    mode is a never-sent tail above 1 ms (under `-race`, GC pauses, co-hosted CPU contention, a cancel
    during a lazy connect), which would read as "reached `rag.server`" with nothing to flag it. So an
    analysis **reports the count of ABANDONED values in [1 ms, 100 ms] beside the split and calls it
    unresolved if that count is not negligible.** The number is the author's to confirm and belongs in
    P1's manifest. ⟦PENDING: the author confirms or replaces the 1 ms default⟧
  - **Recorded, not fixed here:**
    - `t_permit_wait_ms` is **null on every fast-path request** (`Acquire` returns a permit with
      `Waited == 0` and the gateway renders a zero duration as null), which contradicts §H's *"null
      unless a permit was requested"*;
    - **and on a request that queued and then left**, because the closure returns before it is set;
    - `coalesced` is set only on a served MISS.
  - **Nothing here changes a count or a label.** Item 1.6's `ABANDONED` count is comparable across the
    commit. **1.6's first `RUN_ID` must be taken after this commit**: logs carry no gateway SHA until P1.
- **Invalidates:** none — no runs yet. A log written before the F-H commit has null `t_generate_ms` on
  `ABANDONED` and `GENERATION_FAILED` records; those two fields are **not comparable across it**, and any
  derived overhead is not either.

---

### ADR-007 — Redis holds only derived state; the corpus of record is the versioned file corpus
**Decided (scope | frozen)** · 2026-10-10 · *`docs/architecture.md`, `interfaces.md` §D/§E, `Final_Proposal.md` §7/§9.4, `Makefile` (`redis-check`); trail `docs/work/2026-10-10-redis-as-sole-store/`*

There is **no separate database server, and none will be added.** The store of record is
`data/<dataset_version>/*.json` plus the frozen chunking config — for `v1`, the download-and-build
script plus the hash manifest. Everything Redis holds is **derived**: `corpus::{chunk_id}` text and
vectors are rebuildable by `make ingest`; `t1:*`, `t2:*`, `dep:*` and `lru:entries` are cache state
whose total loss costs hit rate and nothing else. Redis is therefore a **derived-state store**, not
the system's database, and its durability requirements are correspondingly weak.

**What this does not claim.** It does not claim the storage design would scale. It claims only that
losing Redis entirely is recoverable, and that the measurement is unaffected by which store holds
the derived copy. **Recoverable does not mean survivable.** The corpus index shares the process with
the cache, so Redis down is an outage, not a degradation (see the second rationale point below).

- **Rationale:**
  - **A second store would sit on the measured path.** It adds its own latency component to every
    retrieval, consumes part of a memory envelope that is already the binding constraint (~9–10 GB
    before any Ollama test), and moves **neither contribution**: C1 is set intersection over chunk
    IDs computed in Go, C2 is a reverse index. The cost is measurement noise for no movement on the
    claim.
  - **A mutable RDBMS would weaken reproducibility.** A `dataset_version` tag plus a hash manifest
    is what makes a run repeatable; a store that can be edited out of band is the opposite of that.
  - **Durability does not need a second store, and a second store does not provide availability.**
    *(Corrected the same day. The first draft said total loss of Redis degrades to the no-cache arm,
    which is true of the cache keys only; see trail F11.)* Losing Redis loses no data, because
    everything in it is rebuildable. It is still an **outage, not a degradation**: `idx:corpus` and
    `corpus::*` share the process with the cache, and the no-cache arm still retrieves. With Redis
    down, every request fails until Redis returns and, if the keyspace was lost, until `make ingest`
    rebuilds the index. Redis is a single point of failure for availability, not for durability. A
    database server would not change that, because it would be a second single point of failure on
    the retrieval path. Availability needs replicas and failover, which is scale-out (§12). The
    outage is accepted because availability under store failure is not a measured property, and a
    restart already voids the run (Consequences).
- **Alternatives:**
  - **Postgres/pgvector as store of record** — rejected on the measured-path argument above. It is
    the right answer for a deployment and the wrong answer for this measurement.
  - **In-memory vector search + external document store** (the split Category-Aware Semantic
    Caching reports, arXiv 2510.26835, at 30 ms → 2 ms miss cost) — rejected for the same reason,
    and **cited rather than adopted**: it is the industry answer to this question and belongs in the
    write-up as such.
  - **Treating Redis as the store of record and hardening it** (AOF with `F_FULLFSYNC`, replica).
    AOF is rejected because it solves a durability problem that F1 shows does not exist, at a cost in
    write latency on the measured path. A replica would address availability, which is a real
    problem (F11), but a replica is scale-out and out of scope.
- **Consequences:**
  - **Redis durability is deliberately weak, and that is now a recorded position rather than an
    accident.** The live posture on 2026-10-10 was `appendonly no`, `save 3600 1 300 100 60 10000` —
    i.e. the **cask's shipped default**, which no decision had ever examined.
  - **Two costs are accepted and named.** (i) An unclean stop rolls the keyspace back by up to
    1 hour / 5 min / 60 s depending on write volume, which **silently undoes invalidations that had
    already fired** (trail F3, demonstrated). (ii) The config file lives at
    `/opt/homebrew/Caskroom/redis-stack-server/7.4.0-v8/etc/redis-stack.conf` — a version-pinned
    path a `brew upgrade` replaces wholesale, and the LaunchAgent passes no config argument — so the
    posture is mutable by an unrelated upgrade with no announcement.
  - **Therefore: a Redis restart during a run invalidates that run.** The rollback is not visible
    from inside Redis (trail F2: the dependency map comes back consistent with the entries it
    indexes), so this cannot be checked after the fact from `raw/` alone. **P1's run manifest must
    record `redis_version` and `rdb_last_save_time`**, which is the only way the check becomes
    possible. Carried as an **RR**, not an NFR: violating it voids a result silently.
  - **What is *not* a consequence:** correctness invariant 1 is unaffected. An evicted dependency
    record remains the only route to an unpurgeable entry, and `make redis-check` already closes it.
- **Invalidates:** none — no runs yet, and no run has ever depended on Redis persistence
  configuration, which until this entry was unrecorded. The restart-voids-a-run rule is **forward
  only**: it binds from the first run taken under P1's manifest, since no earlier log can be checked
  against it.

---

### ADR-008 — The dataset epoch is sourced from outside the Redis keyspace it guards
**Decided (method | frozen)** · 2026-10-10 · *`interfaces.md` §E, `rag/src/rag/config.py`, `rag/src/rag/retrieve.py`, `gateway/internal/deps/` (unbuilt); trail `docs/work/2026-10-10-redis-as-sole-store/`*

> **Built 2026-10-28 (item 4.2, trail `docs/work/2026-10-28-epoch-guard/`).** The epoch is one integer
> in the file named by `DATASET_EPOCH_FILE`, never a Redis key (`interfaces.md` §E v0.18). Ingest and
> `make epoch-advance` write it; `rag.server` stamps it and the gateway compares it at write-back. The
> "Today it is…" sentence below describes 2026-10-10. Hits do not compare epochs (the epoch is global):
> see that trail's design §3, Unknowns, for what this means for the rollback case below.

When C2 is built in Phase 4, `dataset_epoch` **must not be stored as a Redis key.** It is derived
from the corpus of record — the manifest hash, or a file written by the ingest step — so that
comparing an entry's stamped epoch against the current epoch is a **cross-medium** comparison.
Today it is `DATASET_EPOCH_STUB = 0`, a Python constant (`rag/src/rag/config.py:34`), so the guard
is inert and this entry binds forward rather than describing current behaviour.

- **Rationale:**
  - **An epoch inside the keyspace rolls back with the data it guards, so it cannot see the
    rollback.** This was demonstrated, not argued (trail, `rdb-rollback.sh`, isolated instance on
    port 6399): a purged entry was resurrected by an RDB restore **and** the epoch counter reset
    from 8 to 7 — the same value stamped on the resurrected entry. The guard compares 7 against 7,
    agrees, and admits stale data. Correctness invariant 3 fails **silently**, which is the exact
    failure it exists to close.
  - **Cross-medium is what makes it detectable.** `data/` does not roll back when the Redis
    keyspace does, so an epoch read from the corpus manifest still reads 8 after the restore, and
    the mismatch is visible at the first comparison.
  - **Now is the cheap moment.** `gateway/internal/deps/` is a one-line stub. Retrofitting the
    epoch's source after Phase 4 ships would touch the write-back path, the purge path and §E
    together.
- **Alternatives:**
  - **Epoch as a Redis counter** (`INCR epoch_counter`) — the obvious implementation, and the one
    this entry forbids. Rejected on the measured demonstration above.
  - **Epoch as a Redis counter plus AOF** — narrows the window, does not close it, and puts an
    `fsync` on the write path; on macOS an `fsync` is not durable without `F_FULLFSYNC`
    (`interfaces.md` §H already notes this).
  - **Detect the rollback instead of surviving it** (compare `rdb_last_save_time` at startup) —
    rejected as a weaker guarantee than making the comparison cross-medium in the first place, and
    it would only fire at startup rather than per write-back.
- **Consequences:**
  - §E gains a sourcing requirement, not a new field: the wire format and the `dataset_epoch` field
    on `t2:*` records are unchanged, so **no contract version bump** and no change at the seam.
  - The ingest step becomes the epoch's author. It must write the epoch where both services can
    read it, which makes a corpus rebuild and an epoch advance the same event — the property §E
    already assumes.
  - Phase 4's design must state where the epoch is read from; a design that reads it from Redis is
    refused against this entry.
- **Invalidates:** none — no runs yet. The epoch is a constant stub today, so no prior log's
  `dataset_epoch_at_retrieval` carries information, and none becomes comparable or incomparable
  because of this entry.

### ADR-009 — The support gate is served, and every judged Tier-2 candidate carries one refusal cause
**Decided (method | frozen)** · 2026-10-14 · *`interfaces.md` §A and §H (v0.13), `gateway/internal/reuse/cause.go`, `httpapi/cascade.go`, `httpapi/handler.go`, `telemetry/evallog.go`; trail `docs/work/2026-10-14-refusal-cause-code/`*

From the 2.3 commit the served Tier-2 rule is **similarity ∧ namespace ∧ support**: the cascade runs
both support arms on a candidate that cleared the lane rule and τ, and serves only when the one
refusal cause is `NONE`. Every **judged** candidate carries exactly one `refusal_cause`, chosen in the
order `NAMESPACE` → `SIMILARITY` → `SUPPORT` / `NOT_SCORED` → `NONE`. `null` means no candidate was
judged, and a cold cache is never `NAMESPACE`. `NOT_SCORED` (chunk IDs with no evidence text, a stale
server) is **refused** and never counted as `SUPPORT` or as the gate-off arm; a run with any such record
is not admissible (§H rule 10). `CONTAINMENT` is never written, because θ is outside the served rule
(F-K). A retrieval with **no chunks** makes no Tier-2 attempt, for both arms of configuration 4. §H
gains five keys: `refusal_cause`, `support_lex`, `support_numeric_ok`, and the extensions
`candidate_entry_id` and `candidate_sources`. On a refused record `entry_id` and `entry_sources` name the
entry the miss wrote, not the candidate.

- **Rationale:**
  - **A cause that is not logged cannot be attributed.** Without `refusal_cause` a support refusal is
    indistinguishable from a namespace refusal, and the adopted gate's contribution cannot be
    separated from the namespace rule's. The thesis records exactly that gap against the source
    paper's conjunctive reporting.
  - **One function owns the order** (`Thresholds.Judge`, `reuse/`, standard library only). It is
    tested against `DecideLane` on every input it decides (NaN, equal τ, empty namespaces, a lane
    mismatch with equal strings), so the two cannot drift. The cascade only passes values in.
  - **`NAMESPACE` comes first** because it is an alarm: the namespace is enforced by the search
    (ADR-004), so a namespace refusal means Redis and Go disagree. If `SIMILARITY` won when both
    applied, the alarm would count too few. The order cannot change a false-hit count, since false hits
    are served records and all carry `NONE`.
  - **`NOT_SCORED` refuses** because serving on an unchecked answer would make a stale server look like
    the gate-off arm, and refusing as `SUPPORT` would blame the gate for a broken instrument. It is the
    numeric arm's fail-closed rule applied to the instrument itself.
  - **`candidate_*` exist because of a defect the design review found** (`review.md` F1): on a support
    refusal `source_overlap` belongs to the candidate while `entry_id` and `entry_sources` belong to the
    new entry, whose sources equal `retrieved_chunk_ids`. An offline Jaccard from `entry_sources` reads
    1.0 on every refusal, with no error. `raw/` is write-once, so a field not logged now is missing
    from every run.
  - **The zero-chunk guard** closes a hole items 2.1 and 2.2 left open: with no chunk, the spec lane's
    namespace falls back to the product ID, the search runs, and a hit is served with no evidence behind
    it. It sits in the cascade, not in `reuse.Namespace`, which the write path also calls.
- **Alternatives:**
  - *Serve on `NOT_SCORED` and mark it* — rejected: the run then looks like the gate-off arm.
  - *`SIMILARITY` before `NAMESPACE`* — rejected: it hides the alarm below τ.
  - *Put the cause on the HTTP response* — rejected for 2.3 (no wire change); the response shows a
    high similarity and an overlap on a refused MISS with no reason, which a later demo pass may fix.
  - *A shutdown counter in `cmd/gateway` for rule 10* — rejected: rule 10 is decidable from `raw/`
    alone, and the counter would put a fourth package in a change that touches three.
  - *A guard inside `reuse.Namespace`* — rejected: it would change the write path's partition.
  - *`t_support_ms`* — not added. The gate costs about 30 µs for both arms (benchmark, M1, not a
    measurement of the system), about 0.2 % of a Tier-2 request, **inferred**: the 16 ms it divides by
    has no `RUN_ID`. It lands in `t_total − Σ t_*`. Phase 7's μ_hit with the gate on against off
    measures it.
- **Consequences:**
  - **Four keys keep their name and change meaning:** `cache = TIER2_HIT` (also passed the gate),
    `entered_band` (no longer equal to the hit indicator), `source_overlap` on a MISS (present on a
    support refusal), and `similarity`, `reuse_rule`, `t_search_ms` on a zero-chunk retrieval (null).
    Compute *% entering the cascade band* from `entered_band` alone.
  - **This supersedes three statements of ADR-004** without editing it: that `source_overlap` is null "on
    every refusal", its invariant I2 (`entered_band ∧ cache ≠ TIER2_HIT` never occurs), now I2′, and
    that "the support gate is not built" (it is served since the 2.3 commit). It
    also extends ADR-004's diagnostic *"Tier-2 hit rate ≈ 0 → rule out the filter first"*: a high
    `SUPPORT` or `NOT_SCORED` share is now a cheaper first explanation, read from the log.
  - **Phase 2 exit clause 1 is not shown through the cascade.** In configuration 4 the namespace search
    already refuses the measured warranty case before the gate, so that case is a MISS with cause
    `null`. The arms separate the measured pair only at unit level, on the pinned dev-v0 texts and an
    **authored** cached answer (items 2.1, 2.2). Whether that meets the clause is the author's call; this
    entry does not claim it.
  - **Known limit, not fixed:** the search is `k=1`. A refused entry is never touched, so it can stay
    the nearest entry for its paraphrases and refuse each in turn. It shows as one `candidate_entry_id`
    refused many times in a run.
  - **Open at the time:** the real-answer sample (`plan.md` steps 1c–1e) had not run, because memory
    pressure was level 2. `τ_s = 0.6` is not changed by it whatever it shows: a bad result is a finding for
    the author, not a reason to tune. **Update 2026-10-14: it ran** (`docs/work/2026-10-14-real-answer-sample/`,
    dev-v0, n = 27, not citable). The second pre-registered null did not occur (0 of 5 paraphrases refused);
    2 of 21 answers fell below `τ_s`; `τ_s` and the lexical definition were **not** changed. Two findings are
    carried to item 6.1: about one answer in ten is refused against its own evidence, and the lexical arm
    penalises answers that narrate "the context".
  - **The reading of "after the first logged run"** in the two support-gate frozen rows is now fixed:
    it means the first run on `v1`. A `dev-v0` run is not citable, so the Phase 3 unit-list edit needs
    no ADR, and must still come before any false-hit sample is looked at.
  - Item 2.4 adds **one parameter to `Judge`** for the gate-off arm; the consistency test then runs with
    both values, and there is no second code path.
  - **Forward note for Phase 4 (C2), from `/ai-review` F7.** While the gate is on, it can hide a missed
    purge: if an edit changes "30 days" to "14 days" and the purge misses the entry, the numeric arm
    refuses the stale entry, so a completeness check that counts stale entries *served* after an edit looks
    clean. Phase 4's completeness run must therefore use the **gate-off arm** (item 2.4), or read the
    `dep:*` and `entry:*` state directly. This is recorded here and in `super-plan.md` Phase 4.
  - **`make demo` step 3 asserts nothing** (it prints what `cache` returns), so a real answer refused by
    the gate shows as MISS there, and a MISS is now ambiguous between a filter fault (cause `null`) and a
    support refusal. The HTTP response cannot tell them apart (Q10 was "no"); the evaluation log can.
    `mu_hit.js` tier2 mode does assert `TIER2_HIT`, so it fails loudly. The Makefile was not unlocked for
    this item, so the demo comment and an assertion are left to the author (`approvals.md`).
- **Invalidates:** none citable — `experiments/results/` holds no run. Item 1.6's `footprint-20261006-b`
  (dev-v0, indicative, logs no longer on disk) served 250 `TIER2_HIT` with no gate and is not comparable
  across the 2.3 commit; ADR-001's k6-cost conclusion does not depend on what the gateway served. A log
  written before the 2.3 commit has none of the five keys and the older meanings above; do not mix the
  two derivations in one figure.

### ADR-010 — The support gate is switchable per run, and every record names the arm
**Decided (method | frozen)** · 2026-10-14 · *`interfaces.md` §H (v0.14), `gateway/internal/reuse/gate.go` and `cause.go`, `httpapi/cascade.go` and `handler.go`, `telemetry/evallog.go`, `cmd/gateway/main.go`; trail `docs/work/2026-10-14-support-gate-switch/`*

Configuration 4 is two ablation arms, the support gate **off** and **on**, and a gateway process runs
exactly one of them. The arm is chosen by the environment variable `SUPPORT_GATE`: `on`, `off`, or unset
meaning `on`. Any other value, including a set-but-empty one, stops the process before it opens Redis,
the RAG connection or the evaluation log. The arm is a typed value, `reuse.Gate` (`GateOn` is the zero
value), passed as the **first** parameter of `Thresholds.Judge`; only the exact value `GateOff` skips the
gate. It lives in **one** field, `Handler.SupportGate`, which feeds both the `Judge` call and the new
required record key `support_gate` (`"on"` or `"off"`, on every record, never null, no `omitempty`). With
the gate off, `Judge` returns cause `NONE` with no support result **after** the namespace and similarity
checks, so both support fields are null and every cause that comes before the gate is the same on both
arms. The served Tier-2 rule is now **per arm**: *similarity ∧ namespace ∧ support* with the gate on,
*similarity ∧ namespace* with it off. **Row 2.4's Done-when** ("`support_gate` in the run manifest
selects the arm") is met by this reading: there is no run manifest (P1), the gateway reads `SUPPORT_GATE`,
and P1's manifest must record it.

- **Rationale:**
  - **A switch with no label cannot be read.** After ADR-009 many records have null support fields
    (refused before the gate, `NOT_SCORED`, no candidate), so null does not name the off-arm. A run with
    no served Tier-2 hit could not be told gate-on from gate-off at all. `raw/` is write-once and there is
    no manifest, so the record is the only durable place for the arm.
  - **The zero value is the safe one.** The test harness builds `Handler` as a struct literal and never
    sets the field, as would any future literal. A zero value that meant "off" would silently ablate the
    gate. `GateOn` is `0` and a test pins it; `Judge` runs the gate for any value other than `GateOff`.
  - **One field, so the label and the behaviour cannot differ.** The parameter is required and first: a
    wrapper that kept the old signature would compile and ignore the switch, and a `bool` at a call site
    cannot be read without the signature.
  - **Parsed first, so a typo cannot burn a run id.** `gateFromEnv` takes `os.LookupEnv`'s shape,
    because `getenv` reads an empty value as unset and `make dev SUPPORT_GATE=` would quietly pick the
    default. The startup line is printed after the field is set and from it, so a forgotten assignment
    would show.
  - **A stale RAG server is not a gap on the off-arm.** The only non-test reader of `retrieved.Texts` is
    the `Judge` call, and the off-arm returns before it. So the off-arm serves the same entries with or
    without a stale server, and rule 10 (which exists because the on-arm's hit rate would describe the
    server) has nothing to check there. This is stated in §H and pinned by a test.
  - **Rule 11 is about the start state, not the arm.** The off-arm writes Tier-2 entries and Tier-1
    promotions that no gate checked, and they outlive the process; a later gate-on process serves them as
    `TIER1_HIT`, which runs no rule. The arm that wrote a foreign entry can never be known, not even with
    P1's manifest. But the start state can be checked from `raw/` alone: every `entry_id` on a hit and
    every `candidate_entry_id` is the `entry_id` of some `MISS` record of the same run (invariant I9).
- **Alternatives:**
  - *A `bool` parameter, or a wrapper keeping the old `Judge`* — rejected: both compile when the switch is
    forgotten.
  - *A minimal run manifest now* — rejected: it is P1's work and fixes the shape of every later run.
  - *Shadow scoring on the off-arm* (compute and log the gate's verdict without enforcing it) — rejected:
    a different measurement, it puts gate code on a path labelled gate-off, and the Done-when says null.
  - *Separate lexical-only and numeric-only modes* — rejected: nothing in the plan needs a third mode, and
    on a gate-on run the two logged values already show what each arm alone would have refused (not
    exactly: a different refusal leaves a different cache behind).
  - *A Redis marker key, or a `SCAN` check at start, to detect a cross-arm cache* — rejected: a marker adds
    schema and breaks "Redis holds only derived state" (ADR-007); a check at start guards the wrong side
    (the false hits come from an **on-arm** process serving off-arm entries) and would block every
    deliberate warm start.
  - *`support_gate` or `refusal_cause` in the HTTP response* — rejected: the arm belongs to the process.
  - *A `CONFIG_ID` cross-check at start* — out of scope: `CONFIG_ID` selects no behaviour yet (F-K).
- **Consequences:**
  - **This supersedes, without editing them:** ADR-009's "always on" and its forward note that 2.4 "adds
    one parameter to `Judge`" (done). The frozen-table row for the refusal cause is **amended in place**
    to the per-arm rule; its own trigger ("after the first run on `v1`") has not happened.
  - **Run identity.** A configuration-4 run is identified by `(config_id, mutation, support_gate)`.
    Configuration 5 is defined with the gate on (invariant I8). `CLAUDE.md:202-203` and
    `Final_Proposal.md:391` still say `(config_id, mutation)`; they are the author's files and are **not
    edited by this entry**, so this entry is the authority until the author edits them.
  - **Every reader of `support_gate` also filters `config_id ∈ {4, 5}`.** Configuration 3 will have no
    gate and will log cause `NONE` with null support fields; labelled `on`, it would break invariant I7's
    on-clause in a healthy run and enter the refusal-rate denominator with zero refusals. What
    configurations 1–3 write is left to the owner of F-K (recommended: `off`).
  - **Joins name their arm.** *Decisions changed by provenance* is the **3 ⋈ 4-off** join (provenance
    alone); 3 ⋈ 4-on mixes provenance with the support gate. A per-request join **between** 4-off and 4-on
    is valid only on the static-cache arm (item 6.3), because online the two caches drift apart. Online, the
    arms are compared in aggregate only.
  - **The price of the gate is read from the gap between the arms' hit rates, and part of that gap is
    ADR-009's `k=1` effect:** a refused entry stays the nearest one and refuses each paraphrase in turn.
    Report the share of `SUPPORT` refusals whose `candidate_entry_id` repeats, next to the gap. The second
    pre-registered null (the gate refuses so much that the hit rate collapses) is read from that gap.
  - **Phase 7** compares μ_hit with the gate on against off **on a probe set the gate admits**, so both arms
    serve the same hits; the arms otherwise differ in hit mix and in the background writes each hit
    triggers (`BumpHitCount` and the Tier-1 promotion), so an unmatched comparison is not the gate's cost
    alone. The gate itself costs about 30 µs per judged candidate (a benchmark, not a measurement of the
    system).
  - **Phase 4** — the completeness run must use the off-arm (or read `dep:*` and `entry:*` directly),
    because the on-arm's numeric check can hide a missed purge (ADR-009); and Phase 4 **defines the cache
    reset** that rule 11 needs once `dep:` and `entry:` exist.
  - **P1's manifest records `SUPPORT_GATE`**, taking the arm from the records or checking that the
    environment and the records agree, never from the environment alone.
  - **Known limits, not fixed:** I9 cannot see old entries that are never touched (it matters only once
    capacity is bounded), and gives a false alarm only when a MISS record never reached the log (F-F: a
    request in flight at SIGTERM can vanish with `Dropped()` at 0). It does **not** give one for a MISS
    leader whose client left: that record still names its entry (corrected after `/ai-review`, which found
    the first wording of this limit false, `docs/work/2026-10-14-support-gate-switch/review.md`);
    `main()` has no test, so "`main.go` assigns the field" is a manual check; the real-answer
    sample of ADR-009 (`τ_s = 0.6` on generated answers) is still open and decides whether the two arms
    differ at all on real answers.
- **Invalidates:** none citable — `experiments/results/` holds only `.gitkeep` and no `requests.jsonl`
  exists. A log from the 2.3 commit `94ed44b` up to the 2.4 commit has `refusal_cause` and no
  `support_gate`: it is **gate-on**. A log from before `94ed44b` has neither key: it had no gate and is
  **neither arm**; never pool it with an off-arm log. No frozen value changes: `τ_s`, the stopword list, the
  tokenizer, the numeric rules and the unit list are untouched.

### ADR-011 — `v1`'s 152 products are drawn by one pre-registered rule, and R2 is a pre-filter, not a label
**Decided (data)** · 2026-10-20 · *`data-card.md` §1, §3 and Schemas; `experiments/scripts/select_pqa.py`, `build_pqa.py` (`MANIFEST_VERSION` 2), `answerability_check.py`; `data/pqa-selection.json`; trail `docs/work/2026-10-19-pqa-thick-tail-selection/`*

`v1`'s products are the output of `make pqa-select`, which reads the 3.1 interim only through
`iter_interim` and applies one rule, committed (`ea63e5d`) before any live run and before ePQA was
fetched. **Questions:** price and stock, then carrier, questions are dropped; warranty and return
questions are tagged `policy`; every other question is `spec`, tagged answerable by **R2**: at least
half of its content tokens (the 2026-10-03 probe's tokenizer) are in the product record, after the
tokens found in ≥ 10 % of the leaf's titles are removed. **Products** are eligible with a title, ≥ 3
bullets, no warranty term in the title or the prose, consistent records (the 78 flagged by
`fields_conflict` are out), 5 – 50 kept questions, ≥ 5 R2-answerable spec questions, and a
near-duplicate pair (Jaccard 0.45 – 0.99) among them. **The draw:** per leaf, rank by
`sha256("v1-item-3.2:" + asin)` and take the quota: 38 per department, split evenly over its leaves,
except that **fallback step 1** was applied after the first live run (TVs had 13 eligible of 19): TVs
13, headphones 25. Result: **152 products and 4,706 pool questions**, consuming the 3.1 manifest
`741d52e3…`. **The reproducibility anchor is the products digest `d373c4b0…`** (the sorted file names and
hashes of the 152 records) with the pool digest `50cdcb03…`; the selection manifest's own sha256 also covers
the selector file and the llama-index-core version, so it moves with them and is not the anchor.
**R2's per-question tag is a pre-filter:** in a model audit of 100 selected questions its precision is 35 %
(21 of 60, Wilson [24, 48]) and its negative predictive value 97.5 % (39 / 40, a single false negative);
against ePQA's human labels its precision is 21 % (4 / 19), its recall 33 % (4 / 12, [14, 61]) and its NPV
93.5 % (116 / 124). Every R2-answerable question that item 3.4 turns into a workload query is labelled again,
and a sample of the R2-unanswerable ones too; spec questions the record cannot answer form a separate
stratum, reported apart and never in the headline. The pool field is named `r2_answerable`, not
`answerable`, for that reason.

- **Rationale:**
  - **The thick tail is required, not chosen:** a uniform draw returns single-question products, from
    which no stratum A or C pair can be built (`data-card.md` §1).
  - **Answerability is required (F17):** a question the record cannot answer gets "not available" as
    its reference, so reuse between two such questions is safe by construction and inflates the safe-hit
    rate of every configuration.
  - **R2 over R1, decided before any data:** R1 passes "How tall is the chair?" on "chair" alone, a
    silent failure that fills every quota. R2's failure (too strict) is loud: a short leaf stops the run.
  - **The copied filters are shown to act like the probe:** the probe's own two pool rules are counted
    on the same pass and pinned, and all twelve numbers reproduce, after `example_product.py` was re-run
    unchanged on the raw leaves (`evidence/probe-pins.md`).
  - **R2 stays for the draw, not for the label:** its "unanswerable" tag is usually right (NPV 97.5 % in
    the model audit, 93.5 % against ePQA), so the draw seldom loses a product to it; with 35 % precision its
    "answerable" tag cannot label a question. The selected products are rich in R2-tagged questions **by
    construction**; how many of those are truly answerable is estimated below, not measured.
- **Alternatives:**
  - *Thickest products first:* pushes products to the 50-question cap and raises `K` (≈ 1.5 h of
    reference generation per 1,000 distinct queries); unrepresentative of the eligible pool.
  - *An LLM label, or hand curation of every question:* hours locally, or PQA text sent to an outside
    API, or a filter coupled to the generator; hand curation cannot be re-run.
  - *Tightening R2 after the audit:* post hoc, in-sample, and it needs a fresh audit; rejected in favour
    of re-labelling at 3.4, where only workload queries need a label.
  - *Keep the first record of the 78:* then not even the number of affected selected products is known.
  - *Fallback step 2 (the pair among all kept questions):* not needed; step 1 filled every quota.
- **Consequences:**
  - ADR-002's filters were "proposed, not frozen; fixed at item 3.2": this fixes them and adds two. Its
    pool sizes describe **the probe's rule only**; the eligible pool is 452.
  - **The audit departs from its pre-registration:** the author had no time and asked Claude to mark the
    100 questions, so it is a model audit, not human-verified, by a marker who wrote R2 and read by a strict
    rule, which flatters the NPV. ePQA's labels (precision 4 / 19 = 21 %, recall 4 / 12, κ 0.17; of the 143
    spec units 93 are phones, 39 TVs or headphones, and only 11 laptops or furniture) agree in direction and
    give the weaker recall.
  - **Expected yield:** at 35 % precision, about **410** (roughly 285 – 560) of the 1,180 R2-answerable pool
    questions are truly answerable, and many selected products will have fewer than 5. It is an input to
    3.4's workload and to `K` at 3.6, where it must be measured, not assumed.
  - **A test was amended** with the fallback: `test_the_quota_is_38_per_department_split_evenly_over_its_leaves`
    now pins `QUOTA_PREREGISTERED`, and a new test pins the applied change. The spec changed (the author
    applied a pre-registered step), not the code under test, and no assertion was weakened; the author
    approved the step, and the amendment was stated in the same turn (task `approvals.md`).
  - **The selection favours long product text:** 2 – 5 chunks per selected product against 1 – 2 for the
    probe's pool. More chunks give containment more gradient, in the headline's direction. It is a
    limitation of C1 and goes into the threats to validity.
  - **One record in the TV probe pool cannot be chunked** (a 1,353-character title makes the metadata
    longer than the 256-token chunk); `make ingest` would fail on it. None is selected, and the selector
    now stops if one ever is.
  - **For 3.4:** read the drafts only through `iter_selection`; re-label every R2-answerable question it
    uses, and a sample of the R2-unanswerable ones; keep the unanswerable stratum; do not label strata with the probe's tokenizer ("Windows 7" and
    "Windows 8" share a token set); only 127 policy questions exist in the pool (92 warranty, 35 return),
    "return key" is mis-tagged as policy, and there is no shipping tag.
- **Invalidates:** none — no runs yet. As an artefact, the 3.1 manifest `bf0feb48…` is replaced by
  `741d52e3…` (`MANIFEST_VERSION` 2: every interim line gains `fields_conflict`).


### ADR-012 — `v1`'s policy corpus is 12 authored documents, one per condition, written to rules fixed before the text
**Decided (data)** · 2026-10-21 · *`data-card.md` §1, §2, Schemas, §7 and Ethics; `experiments/scripts/corpus_gate.py` (G5), `check_policies.py`; `data/policies-v1/`; trail `docs/work/2026-10-20-policy-documents/`*

`v1`'s policy half is **12 documents**, one per (kind, department, condition): returns and warranty
for phones, laptops, electronics and furniture, with **phones returns** (opened / unopened),
**laptops returns** (new / renewed), **furniture returns** (opened / unopened) and **phones
warranty** (domestic / international service) each split into two documents. There is no shipping
document and no global policy. Each record carries, beside `doc_id`, `title`, `category` and `text`,
three fields read **offline only**: `policy_kind`, `condition` and `terms`. The `doc_id` is derived
from them. The writing rules W1–W9, the condition word list and the checker were committed
(`c9a93f6`) **before the first document existed**. The terms come from the best page reached for
each, one retailer or maker per department (three are weak: Consequences), chosen by a rule fixed
before any warranty page was fetched: Best Buy,
Amazon, Target and IKEA for returns; Samsung, HP, Sony and IKEA for warranty. **G5 is
`corpus_gate.check_g5`**: a document may name only the condition it declares, over the word list
`CONDITION_AXES` (`packaging`, `grade`, `region`, `kind`). It is lexical, so **the author's read of
every document is the other half of G5**. The texts were drafted by a model (Claude) from the term
table only; the author read and approved all 12 on 2026-10-21 (P8); the 8 that `/ai-review` then
changed were re-read and approved the same day (task `approvals.md`). **The phones warranty pair is not a minimal pair** (`/ai-review` F3):
"covered" against "not covered" cannot share one text, so W5 is waived for that family by the
author, and each document is written to be true on its own.

- **Rationale:**
  - **Document granularity is required for the namespace to see a condition** (`data-card.md` §7):
    `reuse.Namespace` takes the rank-1 policy chunk's `doc_id`, so a chunk-level split leaves all
    four conjuncts blind.
  - **A both-values rule would miss the natural violation** (design review H1): a domestic warranty
    that says "not valid outside the United States" names one value and still holds two answers.
    So G5 fails any undeclared value, and `kind` is an axis too.
  - **Rules before text**, because the measured residual depends on how the conditions were
    written (`data-card.md` §3). **Siblings are minimal pairs** (the same text, the condition word
    once per section), so which sibling ranks first turns on the condition word, which is what RQ2a
    asks.
  - **No shipping:** the pool has no shipping tag, and shipping has no condition to split.
- **Alternatives:**
  - Siblings worded freely, with only the opening naming the condition: closer to a real page, but
    drafting would then move the result (review H3).
  - Invented warranty terms that differ by department: rejected; nothing is invented. Requirement 2
    then holds only in part (Consequences).
  - Excluding the 10 products whose titles contradict a policy document: rejected by the author,
    because it would reopen ADR-011's frozen selection.
  - G5 as a separate item 3.5, with a second copy of the scan in the checker: rejected; one
    implementation, two callers (the G3 lesson).
- **Consequences:**
  - **The return windows replace ADR-002's "14 / 30 / 30 / 90":** phones 14 (opened: a $45
    restocking fee), laptops 30 / renewed 90, electronics 30, furniture unopened 365 / opened 180.
    The store combines four retailers' policies, one per department.
  - **The laptops region split was dropped** by the pre-registered fallback: HP's warranty "is
    applicable in all countries", so both sides would carry one term. **`data-card.md` §2
    requirement 2 holds only in part:** warranty differs through furniture (10 years) and the phones
    region pair; phones (12 months), laptops and electronics (1 year) share one duration.
  - **The pre-registered maker rule was amended twice by the author, both times before the page it
    selects was fetched:** the Brand field was empty on most products, so the title's first word
    fills it; for electronics the top word ("Bluetooth") is not a maker, so non-maker words are
    skipped (Sony). Sony's TV and headphone terms differ (1 year / 90 days in an old manual); the
    author picked 1 year (W6).
  - **Three sources are weak and flagged:** Amazon (HTTP 503; laptops rest on the 2026-10-03
    reading, and some Renewed items get 30 days plus an 11-month warranty), HP (timeouts; a search
    summary and a 2004 PDF), Sony (blocked; old manuals on third-party sites).
  - **Reading the support gate per pair:** laptops and furniture differ by a number both ways;
    phones returns and phones warranty only one way ("no fee" and "not covered" carry no number,
    and `no` / `not` are stopwords), so in that direction both arms are expected to be blind.
  - **Two kinds only, on evidence:** a keyword probe and a 72-row sample marked by a model at the
    author's request (rule committed first) found about 6 – 10 stable store-policy questions outside
    returns and warranty in the 4,706-question pool ("do you ship to <country>?", buying a
    protection plan); delivery dates, fees and duties are dynamic and bypass the cache. The author
    kept two kinds (`evidence/policy-scope.md`).
  - **The condition fields never reach the hit path.** A condition tag on chunks is the rule term
    `Final_Proposal.md:435` rejected; `test_the_new_fields_never_reach_chunk_metadata` pins that
    `record_to_document` copies only `doc_id`, `kind`, `category`, `title`.
  - **For 3.4:** no policy-lane or stratum-D query names one of the 10 products whose titles say
    Renewed, International Version or No warranty; condition questions will mostly be constructed
    (the pool has none tagged by condition); the grade pair feeds no natural same-product pair.
  - **For 3.6:** assert `data/v1/`'s policy files equal `data/policies-v1/` byte for byte; record a
    digest of (chunk id, chunk-text sha256) and pin `llama-index-core` (0.14.23 at writing); measure
    how often the fresh top-k holds a sibling's term chunk; sweep the lane band on v1 (48 policy
    chunks against dev-v0's 4); freeze the numeric unit list (v1's terms use days, months, years
    and `$`); re-run `make policy-check` at the freeze.
  - **`/ai-review` (2026-10-21) found three text defects after the author's first read:** a
    template placeholder (`For {v} service`) left in both phones warranty documents (F1; the
    checker now fails any `{ } < >`), the international document contradicting its own term
    (F3), and gift / receipt sentences against W7 (F4). The word list was widened after the text
    existed (F2: none of the 12 hit an added word), G5 now fails a corpus with no policy
    documents (F7), and its wiring into the gate is tested (F8).
- **Invalidates:** none — no runs yet. `v1` is not frozen, and `data/dev-v0/` is untouched. As a
  record, ADR-002's return windows are replaced.


### ADR-013 — `v1`'s workload is 1,274 queries written by Claude under rules fixed before the text, split by unit, with `K` per run file
**Decided (data)** · 2026-10-22 · *`data-card.md` §3, §4, §6, §7 and Schemas; `contracts/interfaces.md` §D (v0.15); `experiments/scripts/build_workload.py`, `corpus_gate.py`; `data/workload-manifest.json`; trail `docs/work/2026-10-21-workload-generator/`*

`v1`'s query workload is **1,274 queries** (validation 622, test 652), built by
`experiments/scripts/build_workload.py`. The script uses no model and is deterministic: two builds
gave one manifest sha256, `7ee717a846a2…`. It reads a **model layer** that Claude
(`claude-opus-5-5`) wrote in this session from sheets that a script prepared: which spec questions
the product text answers, one short name per product, the rewrites of the seeds, and the
paraphrases, lookalikes, name swaps, D questions and policy wordings. Claude then labelled every
written spec query again, **blind, without its seed**, and a disagreement drops the query. The
rules (`rules.md`, sha256 `f4035be73a56…`) and every constant were committed (`98c4689`) **before
the first sheet was read**, after a pilot on synthetic text. The split is by whole **units**:
pairs of products for spec queries, and (shape group, department) for policy queries. The four
minimal-pair groups put their two sides in opposite splits. The popularity rank is per record and
stratified. **`K` is the distinct-query count of the file a run draws from**, and a run draws from a
split file: 622 and 652, with capacity `round(0.25 × K)` = 156 and 163. The whole file (1,274; 318)
is the gate's input, not a run file. The gate counts G1 inside
a split, requires G2 inside each split, retrieves scoped by `product_id` as a run does, and hashes
the whole file with its two split files. The 94 queries the record cannot answer ride in the run
files with `answerable: false`: ADR-011's "separate stratum" is read as **"separate population"**.
**The labeller is not the judge:** the Phase 5 judge (item 5.1) is not Claude, and the ~100
human-verified pairs are not Claude-marked.

- **Rationale:**
  - **Redundancy and traps must be made.** PQA has 5 – 14 re-asks per 100 questions and few
    traps (`data-card.md` §3), so Tier 2 needs written paraphrases, and C1 needs written lookalikes
    and condition twins. Qwen is the system under test, so it does not write (the author,
    2026-10-21).
  - **In this session, from scratchpad sheets.** No new dependency, no key, and PQA text never
    enters git. The price is repeatability: a re-run would write new text and so give a new `K`,
    new strata and a new split. So the model layer is hashed into the manifest and written once.
  - **Units, because a random split of clusters would separate a probe from its target.** Then no
    run would hold the trap. A product-free policy unit also stops the same question about two
    products reaching both splits. Each split holds at least 30 minimal-pair twins (56 and 80).
  - **`K` per file, because a run draws from one file.** A capacity taken from the whole file
    would be about twice too large for a split run (318 against 156 or 163). The whole file is not a
    run file at all: its popularity ranks restart at the split boundary, so `ask.js` would put 17 %,
    6.4 % and 1.6 % of its traffic on test records at skews 0.8, 1.1 and 1.4.
  - **G1 within split and G2 per split** (stricter than the table in `data-card.md` §7), because a
    pair across the splits is never in one run.
  - **Unanswerable queries stay in the run files** because shoppers ask them, so the cache should
    see them. They are reported apart by their own `answerable`.
- **Alternatives:**
  - The API path: adds a dependency and a key, and is no more repeatable. Both paths send PQA text
    to Anthropic.
  - Qwen as the writer: rejected by the author.
  - A split by seed-question cluster alone (`Final_Proposal.md:454`): rejected; a product-pair unit
    is a union of whole clusters, so no cluster crosses, which is what that line asks.
  - Rank per cluster, a sixth stratum for unanswerable queries, and unanswerable queries in runs of
    their own: all proposed and not taken (`design.md` §10).
- **Consequences:**
  - **The counts** (`evidence/build.md`): strata A 761, B-within 272, C 150, D 69, B-cross 22;
    94 unanswerable; 136 minimal-pair twins; trap fraction 0.2229 (validation 0.2074, test 0.2377).
    Pass 1 gave a yield of 448 (R2 precision 0.362, NPV 0.869; the repeat agreed on 38 of 40), so
    pass 2 had **214 answerable spec seeds, not the ~304 the design expected**. The blind check
    then dropped 16 spec seeds, 5 unanswerable seeds, 17 lookalikes, 2 paraphrases, 10 natural pairs
    and 47 name swaps (the partner's record cannot answer), plus what went with a dropped seed.
  - **Thin where C1 and RQ2 need it.** B-cross has 22 records (12 `name-swap`, 10 `name-swap-same`).
    Natural B-within traps are 10 of 272, and none of the 163 policy ones. All 16
    `condition-department` records are in validation, so the test split reads RQ2a from
    `policy-condition` (80) alone. Intervals on these will be wide.
  - **PQA text went to Anthropic** through the Claude session, in the sheets. The author accepted
    the path at the experiment approval (2026-10-21). Anthropic's own terms for that use were not
    checked in this item. Nothing derived is tracked: the three workload files and the model layer
    are gitignored, and `data/workload-manifest.json` holds hashes and counts only.
  - **Claude is on both sides: it wrote the policies (ADR-012) and the workload.** A habit of the
    writer is shared by both, and a cache that matches the writer's phrasing would look better than
    it is. The controls: the rules before the text; built policy questions start from real pool
    wording (`origin: pqa-template`); R10, no shared 4-token sequence with any policy text beyond
    the name, the term and the condition word; the headline reported by `origin` as a pre-registered
    row (A3); the blind check; the 30-row read; and a judge that is not Claude.
  - **Two of those controls are weaker than the plan meant.** The blind check ran in a new context
    window but is the same model, so it is not an independent labeller. **The 30-row read was done
    by Claude at the author's instruction, not by the author** (0 of 30 broke their rule; 1 was
    not a shopper's question). It cannot show that Claude's reading of a rule is wrong. The author
    can mark the same sheet later; if 3 or more break, the stop rule applies as written. The
    labelling conventions of pass 1 and of the check round (for example, a worldwide claim makes a
    country question answerable, a hedged one does not) were applied by Claude and were not checked
    by anyone else.
  - **The reject counts of the import measure little.** Rows went through a read-only pre-check
    first, so the import rejected 1 of 1,097 write rows and none of 1,028 check rows. The drop
    counts above are the measure.
  - **Found at the `/ai-review` of 2026-10-22 (trail `review.md`, F1 – F10), and recorded here:**
    - **Not every trap can fire.** Only 182 of the 284 traps have a cosine of at least 0.85 with
      their partner: the reachable fraction is 0.143 (validation 0.119, test 0.166) against the
      trap fraction 0.2229. None of the 22 B-cross probes reaches 0.85 (the highest is 0.804);
      23 of 99 lookalikes, 4 of 10 natural traps and 1 of 9 `policy-kind` probes do; all 154
      condition and region twins do. B-cross is labelled by construction, not measured as A and C
      are. The analysis reads results by the logged pair similarity (`rules.md` A1) and reports
      the reachable fraction beside the trap fraction (`evidence/partner-cosine.md`). The twin
      floor of 30 counts records: validation has 56 (28 pairs), test 80 (40 pairs).
    - **Natural pairs are rewrites.** The 64 natural-pair queries were rewritten to name their
      product (R3); none equals the pool text. The 30-row read left them out on the wrong belief that
      they are real text, so none of the 64 (including the 10 natural traps) was read.
    - **The model id is nominal.** `claude-opus-5-5` in `batches.md` and the manifest is the
      importer's default and was never checked against the model that wrote a batch. `make
      workload-import MODEL=<id>` now records a real one. "Written by `claude-opus-5-5`" above means
      "recorded as".
    - **Cross-split near-duplicates on policy documents:** 74 pairs of policy-cell queries and 8
      pairs with a D query are on one policy document in different splits at cosine ≥ 0.85. The
      policy unit keeps one cell in one split, not the different shapes of one document, and not D.
    - **`pqa-template` covers 22 name swaps** (spec wording re-targeted) as well as 72 policy
      queries, so the A3 row "origin in pqa, pqa-template" includes the B-cross probes.
    - **`workload-verify` now recomputes** the counts of each file and compares the current input
      hashes with the manifest; before, it re-hashed only the outputs.
    - **The contract sentence was narrowed:** `interfaces.md` v0.15 says a run draws from one of the
      two split files (the approved wording also allowed the whole file). `CLAUDE.md` still gives the
      single-`K` meaning ("the frozen workload's distinct-query count"); it is the author's to edit.
  - **Carried forward** (`design.md` §11): to 3.6, the digest over three files, `K` for each file,
    G1 and G2 per split on the ingested `v1` (scoped, with unscoped beside), and per-probe retrieval
    checks; to 5.1 and 5.2, the judge rule and the rubric for a wrong-product answer; to 6.1 and
    6.3, the analysis rules A1 – A4 in `rules.md`; to 7.2, the probe file for `mu_hit.js`; to P1,
    the run names its run file and sets `CACHE_CAPACITY` from that file's `K`. The comment at
    `gateway/cmd/gateway/main.go:267-268` still gives the old meaning of `K`; P1 changes the
    comment with the wiring. `ask.js` is unchanged.
  - **Binds forward.** After 3.6, changing the rank seed, the split unit or its seed, the A / C
    rule, the model layer or the "`K` per run file" rule needs a new `dataset_version`. Undoing the
    labeller-is-not-the-judge rule needs a later ADR that says why one model may do both.
- **Invalidates:** none — no runs yet. `experiments/results/` holds only `.gitkeep`, and
  `data/dev-v0/` is untouched. As a record, ADR-011's "separate stratum" for unanswerable queries is
  replaced by "separate population", and `interfaces.md` §D's definition of `K` changes (v0.15).

---

### ADR-014 — `v1` freezes with G1 recorded as failed: 21 pairs against a floor of 50, kept as a corpus finding that bounds C1
**Decided (data)** · 2026-10-23 · *`data-card.md` §7; `Final_Proposal.md` lines 436, 438, 497, 499; `experiments/scripts/corpus_gate.py`, `freeze_corpus.py`, `Makefile`, `verify_admission.sh`; trail `docs/work/2026-10-22-g1-finding/`; item 3.6 (`docs/work/2026-10-22-corpus-freeze/`)*

The first gate run on the ingested `v1` failed **G1**: **21** pairs inside a split (13 validation,
8 test) against a floor of **50**. G1's rule, its threshold (cosine ≥ 0.85, Jaccard ≤ 0.2, at least
50), its pair definition and this result are **kept exactly as they are**. `v1` is frozen **with G1
recorded as FAILED**. The gate keeps `passed: false`, the freeze record carries `known_failures`,
and the failure is reported as a **corpus finding that bounds C1's applicability**, which is what
`Final_Proposal.md:497` says to do. A narrow, opt-in allowance in the gate and the freeze tool
makes this possible, and nothing else.

**This is a fourth option.** Item 3.6's stop rule S1 named three next steps "and no other": (1)
accept the failure as the result and report it; (2) reopen item 3.3 or 3.4; (3) change the gate
statistic. Freezing with the failure on record is none of them. The author chose it on 2026-10-23,
**after seeing the number 21**. The proposal's row was written before; the choice between this and
a rework was made after.

- **Rationale:**
  - **The proposal pre-registered this case.** The falsifier row "The corpus itself"
    (`Final_Proposal.md:497`): *"The corpus gate cannot pass **G1** (enough qualifying pairs) or
    **G2** (any within-product pair) even after the structural requirements of the `v1` corpus
    model and the B-within / B-cross split are met. Thresholds in `data-card.md` §7"* — response:
    *"The phenomenon is genuinely thin in this domain. Reported as a **corpus finding** that bounds
    C1's applicability — not engineered around with further corpus manipulation"*. Line 499:
    *"**No success criterion is redefined after seeing results.** If a threshold above is missed,
    the row's right-hand column is what gets written."* Both structural requirements are met: all
    12 policy documents are 4 chunks (≥ 3), and B-within and B-cross are built.
  - **The authority conflict is named, and settled.** Line 438 says *"`data-card.md` §7 is the
    authority for the procedure, the thresholds, and the failure actions"* and *"the standing
    instruction on any failure is **fix the corpus, not the rule**"*. §7 says the same
    (`data-card.md:306`: *"Fix the corpus, not the rule — add categories, differentiate policy
    windows per category, re-run"*; `:327`: *"Fix the corpus, re-run all five. Do not proceed to
    ingestion"*). Line 438 is the general instruction. Line 497 is the specific case, written for
    this exact failure, and line 499 says its right-hand column "is what gets written". The
    specific case governs. §7 is still the authority for the thresholds, and none of them moves.
  - **The shortfall has three parts, and the ADR does not call all of it structural.**
    - *Products: structural.* Retrieval is scoped to a product and a product has about 3 chunks, so
      two questions about one product share chunks (J = 1). Only questions about *different*
      products can have J ≤ 0.2. All 24 such pairs at cosine ≥ 0.85 come from **5 product pairs**.
      If every one of the 39 pairs (21 + 18 across the splits) sat inside a split the total would be
      39, still below 50 (`evidence/l2-feasibility.md`). Choosing partners by name similarity has no
      support in the data: the 36 most similar short names contain none of the 5 productive pairs.
    - *Policy: a choice.* Most chunks shared by the reachable twin pairs are policy chunks (81 of
      127 in validation, 106 of 188 in test; the design review's count, `review.md` finding 2).
      The author controls those documents. The gate's own advice, "lengthen policy documents"
      (`corpus_gate.py:823-825`; `data-card.md:306`), was **never tried**. It is **declined**, after
      the count was seen, because ADR-012 writes sibling twins as minimal pairs (rule W5, waived only
      for the phones warranty pair) and because line 497 says not to engineer around the finding.
    - *The 50: no derivation.* `data-card.md:306` writes "≥ ~50" and nothing derives it. That is a
      weakness of the criterion, and it is a reason to report the failure with its caveats, not to
      change the criterion after seeing 21.
  - **A passing G1 by redefinition would carry a claim the data cannot back.** Line 436 says G1
    *"requires enough high-similarity / low-overlap pairs to detect a signal at all"*. An existence
    check ("at least one") would read that as something it does not say.
  - **Memory-scale correction, in this task.** See "The memory scale" below. This ADR says "run 1
    stands" because of it, so it cannot wait for a later task.
- **Alternatives:**
  - **S1 (1) alone, nothing frozen.** Rejected: the later phases need a frozen corpus, and line 497
    says the finding is *reported*, not that work stops.
  - **S1 (2), reopen 3.3 or 3.4.** A workload lever (more cross-product look-alikes) has no support
    in the data (above). Longer policy documents are declined (above).
  - **S1 (3), change the gate statistic** (rule R2: an existence check), **or lower the 50.**
    Rejected: it moves the line that 497 names and 499 forbids, after the result was seen.
  - **Run the reachable-trap count through a power calculation.** Rejected: the proposal counts the
    false-hit rate over hits (`:408`), dropped sample-size planning (`:79`), and expects the RQ2a
    residual to be non-zero (`:412`). A zero-error yardstick would start from the wrong premise.
- **The facts** (item 3.6's run 1; all 53 memory readings were `1`, the normal level, so the run
  stands; counts only, no file name, asin or qa_id):
  - **G1: 21 inside a split (13 + 8)**, plus 18 across the splits (not gated), 1,342 pairs at
    cosine ≥ 0.85 in all, floor 50. **Not met.**
  - **G2: B-within 3 in each split** (validation: 1 built trap + 2 paraphrase pairs; test: 2 built
    traps + 1 coincidence). Met, thinly. S5 was not raised. G3, G4, G5, `W`, `S`: met. 539 chunks,
    164 documents, 1,274 queries.
  - **Reachable traps** (a probe with a partner whose kind is a trap kind, not `name-swap-same`, and
    whose cosine to the partner is ≥ 0.85; 3.4's definition, `partner_cosine.py:72`). **As records:
    74 of 129 in validation, 108 of 155 in test, 182 of 284** (ADR-013 has the split by kind: 23 of
    99 lookalikes, 4 of 10 natural traps, 1 of 9 policy-kind, all 154 condition and region twins,
    none of the 22 B-cross). **As unique pairs** (146 of the 284 records are mutual twins that name
    each other): **45 in validation, 67 in test** — the design review's count; Block C of the trail
    reproduces it with the gate's function before the code is accepted.
  - **No sample size and no power claim stands beside these numbers.**
- **How C1 is read, in both directions** *(proposed text, **not yet accepted by the author**; it
  is the author's wording in the end, and it is fixed before any C1 run)*. A null result is
  reported as "no difference resolvable on a corpus where the phenomenon is thin, at these
  counts", never as "the rule fails" and never as "the corpus is at fault". A positive result is
  reported with the trap counts (records and unique pairs) and Wilson intervals, never as "enough
  traps". Neither reading is changed after the first C1 run.
- **What the finding bounds, and what it does not show.** It bounds C1: the phenomenon is present
  in `v1` but thin, so the comparison of the reuse rule with the best fixed threshold can be
  resolved only as finely as those counts allow, and its intervals must be reported. It does **not**
  show that the rule works or that it fails, that `v1` is a bad corpus, that 50 is the right number,
  or that a corpus with longer policy documents would not pass.
- **The mechanism and its limits** (built in this task, after this ADR is committed):
  - `corpus_gate.py --accept-failed G1`. Nothing is accepted by default. Only `G1` is a legal value,
    only for `dataset_version v1`, and **only when the snapshot digest equals the pinned
    constant** below. If any corpus or workload file changes, the allowance stops working and a new
    decision is needed. With it, a run where G1 is the only failed criterion and no flag (S3, S4,
    S5) is raised prints the digest under "FREEZE WITH A RECORDED FAILURE (G1, ADR-014)", exits
    with code **3**, and writes `passed: false`, `freezable: true`, `accepted_failures: ["G1"]`.
    Without the flag, behaviour is today's.
  - `freeze_corpus.py freeze` accepts a report only if its failed criteria **equal** a non-empty
    `accepted_failures` set `{G1}`, its digest equals the pin, and **both runs** accept the same
    set. The freeze record gets `known_failures` (criterion, ADR, counts, floor).
  - The gate reports the reachable traps per split and probe kind, as records and as unique pairs,
    "reported, not gated".
  - **Pinned snapshot digest** (164 corpus files and 3 workload files):
    `a5708fefa62cec0aef5505e9e5242bc04bf351fd02a2efb5da54a98f211bb2e4`. Run 1 printed its first 12
    characters, `a5708fefa62c`. **Run 1's files**, copied on 2026-10-23 to
    `data/v1-draft/gate/first-run/` (gitignored), sha256: `report.json`
    `c1ad09eeb2b6ac8cd0cc9d07dbe5d022d473a0486bc27bb927c71c05fe2ff039`;
    `retrieval-validation.json`
    `1e2e17357c456c296e0b01a9178013e0f3ff523cc23135fead3306910da7bc57`; `retrieval-test.json`
    `7a90de70423cf89ec46ef041a7c640395324bec09e679631f5c6314a8c7ced5f`.
  - Item 3.6's two runs write to **new folders**, never `run1/`, and are compared by hand with the
    preserved copy: 21 = 13 + 8, 18 across, 1,342 pairs. Any other count stops the work.
- **The memory scale.** On macOS `kern.memorystatus_vm_pressure_level` is **1 = normal (green), 2 =
  warn, 4 = critical**; the SDK header defines `DISPATCH_MEMORYPRESSURE_NORMAL 0x01`, `_WARN 0x02`,
  `_CRITICAL 0x04`. The machine read `1` with 47 % free, and the Activity Monitor graph was green
  at that reading. The repository's rule "`0` = green" (`CLAUDE.md:44`, `README.md:227`, the
  `Makefile`, `corpus_gate.py`, `freeze_corpus.py`, `verify_admission.sh`) is wrong, and it was
  stricter than needed, never looser: it could not accept the level the sensor reports as normal.
  Run 1 therefore stands, and item 3.6's records that called it "yellow" are corrected. From Block
  A0 of this task, `1` is green, held in one named constant. The test edits that follow are the
  numbers only (green `0 → 1`, the old yellow `1 → 2`) and are made only after the author confirms
  the list. `CLAUDE.md` and `README.md` are the author's to correct.
- **Consequences:**
  - **Phase 3's exit line cannot be met as written** ("G1…G5 all pass"). *Proposed wording, not yet
    accepted by the author; the author edits `docs/super-plan.md`, which `.claude/hooks/lib.sh`
    reads:* "G2…G5 pass, G1 is recorded as ADR-014's finding with its counts, and `make
    gate-corpus` prints the snapshot digest under a recorded failure · `K`, the derived capacity
    and every frozen corpus statistic are recorded in `data-card.md` · the validation/test splits
    are frozen with the dataset."
  - **Item 3.6 reopens** after this task: its S1 text, A3 (ii), A5 and the lines that say "G1 ≥ 50
    must pass" change; its two runs use `ACCEPT_FAILED=G1`; `data-card.md` §7 (including line
    258, "refuses to print a snapshot hash unless all five…", which becomes false) gets the status
    paragraph; its freeze ADR is **ADR-015**.
  - **The thesis text on C1's applicability** is the author's and the supervisor's.
  - **Has the supervisor seen this?** *Not recorded yet.* Whether they see it before the first C1
    run is the author's decision; this line is updated when that is known.
  - **Binds forward.** After the freeze, changing G1, the 50, the pair definition or the allowance's
    files needs a new ADR. A reader must never take the pinned digest as a pass: the banner,
    exit code 3, `known_failures`, `passed: false` and this ADR all say it is not.
- **Invalidates:** none — no runs yet. `experiments/results/` holds only `.gitkeep`, and Redis
  holds `dev-v0` and no cache key. It changes how item 3.6's first gate result is read (a finding,
  not a stop for rework) and which numbers 3.6's trail cites. It replaces no corpus file, no
  workload file and no digest input: the pinned digest is the digest of the files as they stand.

---

### ADR-015 — `v1` is frozen: 164 corpus files and 3 workload files, with G1 recorded as failed
**Decided (data)** · 2026-10-23 · *`data/v1-freeze.json`; `data-card.md` §1, §7; `experiments/scripts/freeze_corpus.py`, `corpus_gate.py`; trail `docs/work/2026-10-23-corpus-freeze-run/` (item 3.6, second part)*

`v1` is frozen on 2026-10-23: **152 product and 12 policy documents (164 files), the whole workload file and its two split files (167 files in
all)**, snapshot digest `a5708fefa62cec0aef5505e9e5242bc04bf351fd02a2efb5da54a98f211bb2e4`, **539 chunks** (chunk digest `6eea2238…b9bb3`),
`K` = **622** (validation) and **652** (test) with cache capacity `round(0.25 × K)` = **156** and **163**. The stack is `nomic-embed-text`
(digest `0a109f42…e59f`, Ollama 0.33.2), FLAT / COSINE / 768 dimensions / `top_k` 5, chunks 256 / 40; the record holds the full values.
It was frozen **with G1 recorded as FAILED** (ADR-014): 21 pairs inside a split (13 validation, 8 test) against a floor of 50. The gate reports
`passed: false`, `data/v1-freeze.json` lists the failure under `known_failures`, and this is **not a pass**. Two gate runs from fresh ingests
(`ACCEPT_FAILED=G1`, commit `a09b48d`, 53 memory readings each, all `1`) agree on every count and digest, and the first run, taken before the
allowance existed, agrees with them: the two retrieval exports are byte-identical to the first run's (`evidence/run-a.md`, `run-b.md`).

- **What it binds.** After this freeze, changing a corpus or workload file, the rank seed, the split unit or its seed, the A / C rule, the model
  layer, the "`K` per run file" rule, the 3.1 skip rules (first parsed record wins; lone surrogates replaced and counted; non-strings counted, not
  coerced), the chunking, `top_k`, the embedding model or the retrieval config needs a **new `dataset_version`** and an ADR. `make corpus-verify`
  checks the files, chunks, model and config against the record. **Redis holds `dev-v0` after this item**, so every `v1` run starts with
  `DATASET_VERSION=v1 make ingest` and `make corpus-index-check`.
- **Rationale.** Phase 4 onward (the update set, the judge, every run) needs a fixed corpus, and nothing is measured on an unfrozen one. The
  proposal pre-registered the response to a G1 failure (`Final_Proposal.md:497`): report it, do not engineer around it. ADR-014 has the reasons.
- **Alternatives.** Wait for the supervisor before freezing: not taken, because a freeze is cheap to supersede (a `v2` is a new `dataset_version`,
  not an edit of `v1`) and the supervisor can still decide it before Phase 4 and before any C1 run. Build a `v2` now (more products, longer
  policy documents): not in this item; it would redo items 3.2, 3.4 and 3.6, and it is a decision for the author and the supervisor. If it is taken,
  it needs its own ADR that says why, keeps `v1`'s finding in the thesis, and applies the same G1 threshold of 50 (the allowance of ADR-014 is pinned
  to `v1`'s digest and does not carry over).
- **Consequences.**
  - **Carried measurements, recorded and not acted on** (counts; `2026-10-22-corpus-freeze/evidence/probe-checks.md`). Evidence spans located: 777,
    of which 94 lie over more than one chunk. The seed's evidence chunk is in the scoped top-k for 75 of 101 validation seeds (all chunks: 68) and 66
    of 97 test seeds (61). Policy queries (158, validation): `policy_frac` is 0.8 for 99 of them; with the default collapsed lane band
    (Lo = Hi = 0.20) 156 are POLICY, 2 SPEC and **none MIXED**, and the candidate band [0.20, 0.60) would make 9 MIXED; of 33 D queries, 27 are POLICY
    and 6 SPEC under the default band; of 431 product-only queries, 428 are SPEC. Twins (validation): 51 of 56 hold both twin documents in the top-k.
    Units: of 13 policy terms, 11 are read by a listed unit, 1 by a currency symbol and 1 has no number, so **no unit is missing** from the
    gateway's list. The lane band is a gateway constant and stays as it is; a change is a task of its own.
  - **The corpus bounds C1** as ADR-014 says. The reachable traps are 74 / 129 (validation), 108 / 155 (test) and 182 / 284 as records, and 45, 67
    and 112 of 211 as unique pairs; no sample size stands beside them.
  - **Claude is on both sides.** Claude wrote the policy documents (ADR-012) and the workload (ADR-013). The controls of ADR-013 carry over: rules
    before text, R10, the headline by `origin`, the blind check, the 30-row read, and a judge that is not Claude. Two of them are weaker than the
    plan meant (the blind check is the same model; the 30-row read was done by Claude), as ADR-013 says.
  - **There is no restore path for `data/v1/`** (it has no git). `freeze_corpus.py assemble` rebuilds it from the gitignored drafts byte for byte
    (checked on 2026-10-23 into a scratch directory), but a `--restore` command is not built. It is carried to Phase 4, with `data/v1-draft/`.
  - **The memory scale.** Green is the sensor level `1`: the Activity Monitor graph was green at 1 and yellow at 2 on this machine
    (`evidence/memory-scale.md`), as the SDK header says. `GREEN_LEVEL` in `corpus_gate.py` holds it (ADR-014).
  - **The Phase 3 exit line** was amended on 2026-10-23, at the author's instruction to close the phase, to the wording ADR-014 proposed.
- **Invalidates:** none — no runs yet. `experiments/results/` holds only `.gitkeep`. Item 3.6's first gate run stands as ADR-014's finding.

---

### ADR-016 — The MIXED lane is one pinned band, [0.20, 0.60), run as an on/off arm and not swept
**Decided (method)** · 2026-10-27 · *`super-plan.md` items 4.0, 6.1, 6.2; `interfaces.md` §H; `Final_Proposal.md` §9.2, §9.4; `gateway/internal/reuse/lane.go`, `gateway/cmd/gateway/main.go`*

The study takes option (a) of item 4.0, chosen by the author on 2026-10-27. The lane band is pinned at **σ_lo = 0.20, σ_hi = 0.60**: a
grounding that holds both a product and a policy chunk is MIXED when 0.20 ≤ `policy_frac` < 0.60, and its namespace is the pair
`{product}|{policy}` (`reuse/lane.go`). The MIXED lane runs as an **on/off ablation arm**, like the support gate (ADR-010). **Off** is the
closed band σ_lo = σ_hi = 0.20, which stays the gateway default; **on** is `LANE_SIGMA_HI=0.60`. The band is **not swept**. Configuration 4
runs **three arms**: (gate off, MIXED off), (gate on, MIXED off), (gate on, MIXED on). Each step adds one mechanism, so the gate's share
and the MIXED lane's share are read apart. Configuration 5 runs with the gate on and MIXED on. The test split was not read to choose.

- **Rationale.** The author wants the composite key as a measured result, not a design note. With the band closed, a question about a
  product and a policy is read as POLICY and its product drops out of the key, so two such questions about different products can share
  one entry: a false hit the lane rule creates and containment does not have (`lane.go`, `LaneMixed`). An arm measures what the
  composite key buys; a sweep would add two parameters against the baseline's one. The MIXED arm sits on top of the gate because the
  gate's numeric arm may already refuse part of these false hits (a number in the old answer checked against the new product's evidence;
  not measured), so the useful question is what MIXED adds once the gate is on. [0.20, 0.60) is the candidate measured on `dev-v0` on
  2026-09-06, before `v1` existed (`main.go`: `policy_frac` 0.00 for 10 of 10 spec questions, 0.20–0.40 for 5 of 6 mixed, 0.60–0.80 for 10
  of 10 policy). The `v1` validation counts (U10, `docs/work/2026-10-22-corpus-freeze/evidence/probe-checks.md`) were read to report its
  effect, not to search for a band.
- **Alternatives.** (b), keep the band closed and report stratum D as a limitation: cheaper (no code, no extra runs), not taken because it
  leaves the composite key unmeasured. Four arms (gate × MIXED in full): not taken; it also measures MIXED with the gate off, but doubles
  configuration 4's runs. A wider band: not taken, because no band on `policy_frac` separates D from policy queries (both peak at 0.8: 8 of
  33 D, 99 of 158 policy), and widening moves policy queries faster than D queries: [0.20, 0.70) makes 17 of 33 D MIXED and also 29 of 158
  policy. Sweeping σ_lo and σ_hi: not taken (the unequal-tuning threat, `Final_Proposal.md` §9.4).
- **Consequences.**
  - **What the band does on `v1` validation (U10).** On: D 12 MIXED, 15 POLICY, 6 SPEC (n = 33); policy 147 POLICY, 9 MIXED, 2 SPEC
    (n = 158); product-only 428 SPEC, 3 MIXED (n = 431). Off: D 27 POLICY, 6 SPEC; policy 156 POLICY, 2 SPEC; product-only 428 SPEC,
    3 POLICY.
  - **It does not remove the failure.** 15 of 33 D queries stay POLICY without their product, and the 6 that retrieve no policy chunk
    stay SPEC with their policy half ungrounded; no band reaches either. Telling them apart would need the query text, which the rule
    must not read as a predictive signal. The 9 policy and 3 product-only queries moved to MIXED lose reuse (false misses, not false
    hits). Stratum D is reported per arm with these counts.
  - **σ_lo.** Retrieved sets hold 1 to 5 chunks, so the smallest non-zero `policy_frac` is 0.20 and σ_lo = 0.20 is the lowest cut with
    any effect.
  - **Parameters the frontier sweeps: two, τ and θ,** against the baseline's one (τ). σ_lo and σ_hi leave the sweep; `τ_s` stays pinned
    at 0.6. While F-K is open θ moves no served decision, so the served sweep is τ alone. The arm is two fixed values, not a parameter.
    Item 6.1's lane-band part is discharged.
  - **The record must name the arm.** No field in `interfaces.md` §H names the band today. A task adds it (contract and gateway)
    **before any run**, as ADR-010 did for `support_gate`. Item 4.5 of `super-plan.md` owns it, before 4.1.
  - **Cost.** Configuration 4 goes from two arms to three, so its run time grows by half on the one-slot envelope (ADR-003).
  - **Stale text.** `Final_Proposal.md` §9.2 (configuration 4's two arms) and §9.4 ("four swept parameters"; limitation 4's
    "unspecified" lane-band bounds), the author's to edit; `lane.go:94` ("Both bounds are swept") and `main.go`'s "the operating point
    belongs to the sweep", fixed by item 4.5. `super-plan.md` items 6.1 and 6.2 were updated the same day.
- **Invalidates:** none — no runs yet (`experiments/results/` holds only `.gitkeep`). A log written before the arm field exists names no
  arm; every such log ran with the band closed and reads as MIXED off. All of them are `dev-v0` and not citable.

### ADR-017 — The model runner keeps no prompt cache and no context checkpoints; envelope memory is read with `footprint`
**Decided (frozen)** · 2026-10-29 · *`Makefile` (envelope block, `env-check`, new `ollama-env`), `experiments/scripts/env_check.py`, `experiments/tests/test_env_check_runner_cache.py`, `docs/contracts/interfaces.md` (Versioning, v0.22), `README.md`; amends ADR-003; trail `docs/work/2026-10-29-ollama-prompt-cache/`*

Ollama 0.33.2 starts the bundled `llama-server` with no `--cache-ram`, so the runner's prompt cache is on at its default limit of 8192 MiB. After
every request the runner saves the slot's state to host RAM as a new entry, and distinct RAG prompts never reuse each other's entries. The study
turns off both the prompt cache and the context checkpoints: **`LLAMA_ARG_CACHE_RAM=0` and `LLAMA_ARG_CTX_CHECKPOINTS=0`**, set in Ollama.app's
launchd environment by `make ollama-env`. `make env-check` reads both settings from the live runner (its argv first, then its environment, then
llama-server's default) and fails if either is not exactly 0, or cannot be read. Memory in the envelope is read with macOS `footprint -p <runner
pid>`, never with RSS and never with `/api/ps`.

- **Rationale.** The root cause and every number below are in `docs/work/2026-10-29-ollama-prompt-cache/evidence/rca/` (cited here as `E/`).
  - **The leak.** 50 distinct `v1` RAG prompts grew the runner's `footprint` from 3,066 to 7,088 MB, about 82 MB per prompt, at pressure 2
    (`E/on-samples.jsonl`). The server log said "49 prompts, 4044.763 MiB". Each entry is the KV for its tokens (12 KiB per token), one
    recurrent state (19.27 MiB) and two context checkpoints (19.27 MiB each): 65.8 MiB for a 684-token prompt. All 47 restores reused
    `n_past = 1`, so the entries were never useful.
  - **Why nobody saw it.** macOS compresses these pages, so RSS stayed near 2.3 GB while the footprint reached 7 GB. `make env-check` checked
    only the values the Makefile freezes, never the runner's own defaults, and it passed this runner (`E/env-check-cache-on.txt`).
  - **A smaller reuse from the same root.** With the cache off, the slot still keeps context checkpoints of its last prompt. A repeat of the same
    prompt then took 0.05 s of prefill instead of 1.29 s, while Ollama still reported `prompt_eval_count = 658` (`E/off-repeat.txt`).
    `LLAMA_ARG_CTX_CHECKPOINTS=0` stops it (`E/nockpt-repeat.txt`). Left on, it would give the `no-cache` configuration free prefill on
    back-to-back duplicates under Zipf, so it is off too (the author, 2026-10-29).
  - **The fix works.** With both variables set, both reach the runner (`E/off2-env.txt`), the log says "prompt cache is disabled" and "context
    checkpoints disabled", and over the same 50 prompts the footprint went 3,071 → 2,685 MB at pressure 1 (`E/off2-samples.jsonl`). Median
    prefill and decode did not drop: 479 → 508 tok/s and 35.5 → 36.9 tok/s (`E/compare-on-off2.txt`; the cache-on arm ran in yellow).
  - **The 300-request check.** `docs/work/2026-10-29-ollama-prompt-cache/evidence/probe/verdict.txt` is the record: 300 distinct prompts, one
    runner pid, footprint of samples 251–300 within 100 MB of samples 1–50, the "disabled" log lines present and no "cache state:" line, no
    hidden reuse on a repeat, and median speed at least 0.9 × the cache-on medians. Its numbers are in the trail's `deliverables.md`.
  - **Why the check is switched on by arguments.** The immutable `test_env_check.py` runs `main()` with the old argv. So `env_check.py` runs the
    cache check only when it gets `--cache-ram` and `--ctx-checkpoints`, and the Makefile always passes them. A test takes its argv from
    `make -n env-check`, so a Makefile that stops passing them fails a test.
- **Alternatives.**
  - **A small `LLAMA_ARG_CACHE_RAM` (for example 512).** Memory would be bounded, but the `no-cache` configuration would still sit on a hidden
    second cache.
  - **Turning off only the cache.** Rejected: the checkpoints still give free prefill on a repeated prompt.
  - **Reading the server log for "prompt cache is disabled" in `env-check`.** Rejected: where the log is depends on how Ollama was launched,
    which is why ADR-003 did not use the log either.
  - **A login LaunchAgent to set the variables.** Not built (the author, 2026-10-29): `make ollama-env` runs after every reboot instead, and
    `env-check` fails until it has.
  - **A newer Ollama, or `llama-server` run directly.** It could also drop the vision encoder, but ADR-003 ruled out changing the serving stack
    mid-study.
- **Consequences.**
  - **S2 holds again, as a measured number.** ADR-003 said "memory is fixed when Ollama loads the runner, and admitting requests adds none".
    That was false on the live stack. With the cache off it holds, and the 300-request run measures it.
  - **The "1.7 GB resident" figure was Ollama's own estimate** (`/api/ps`: 1.588 GiB), not a measurement. The measured footprint at load is
    **3.03–3.07 GB** (`E/api-ps.txt`, `E/off2-samples.jsonl`). It is corrected where it appears in `README.md` and in this file; the old text
    stays, struck or annotated, as ADR-003 left it.
  - **The vision encoder stays: 855 MB.** Ollama 0.33.2 passes `--mmproj` on argv, which beats `LLAMA_ARG_MMPROJ_AUTO=0` (`E/nomm-*`). The cost
    is fixed at load (`E/manual-mmproj-{yes,no}-footprint.txt`). Turning it off needs a serving-stack change, which is out of scope.
  - **`make ollama-env` must run after every reboot** (`launchctl setenv` is lost on reboot), and never during a run: it restarts Ollama.app.
    It relaunches the app through `env -i`, because a plain `open` hands the caller's whole shell environment to the app and so to every runner
    (the RCA's own relaunches did this: 75–77 variables, among them tokens). With `env -i` only launchd's environment arrives. `make env-check`
    fails until it has run.
  - **Other projects' Ollama models also run without the prompt cache** while the variables are set.
  - **Residual: a build that ignores the variable.** `env-check` would pass while the cache is on. The version pin is the guard: on 0.33.2 the
    RCA showed the variable works (`E/off-server-log.txt`), and any other version fails `env-check` first.
  - **Memory is read with `footprint`, never RSS and never `/api/ps`.** This is method. Any memory reading in an earlier trail that used RSS or
    `/api/ps` is not a footprint.
  - **`no-cache` is now honest.** Before, a back-to-back duplicate question got its prefill almost free (0.05 s against 1.29 s), which was
    invisible in `prompt_eval_count`. Now every generation pays full prefill, and the gateway cache's gain can only be read against that.
  - **Open, for the author (design §4 F3).** The runner Ollama started at login had `-b 512 -ub 512`; every runner since the RCA's first
    restart had `-b 1024 -ub 1024`. `env-check` neither pins nor records the batch size, and it changes prefill speed and compute memory.
    Suggestion: record `-b` and `-ub` in the envelope before Phase 7, as a separate decision. The cache-on medians used here came from a
    `-b 512` runner.
  - **Not measured.** A leak under 0.4 MB per request is below what the 300-request check can see; the Phase 7 sweeps record the runner's
    footprint to settle it. The embedding runner gets the same environment, but its memory under load is not measured.
  - **Stale text, listed and not edited** (the author's files): `CLAUDE.md`, the hardware-envelope bullet (it does not list the two settings)
    and `:185–186` ("admitting requests adds none" was false until this entry); `Final_Proposal.md` `:280`, `:333` and `:340` (the 1.6–1.7 GB
    figure, which is not the measured footprint, and the fixed-memory claim).
- **Invalidates:** no `run_id` (`experiments/results/` is empty). Item 4.4's live runs (`docs/work/2026-10-29-update-set/evidence/live1`–`live3`)
  ran with the prompt cache on. Their completeness (1) and precision (0.695) count purged entries, which prompt reuse cannot change, so they
  stand. Any latency or memory reading in their evidence is void.

### ADR-018 — The Tier-1 key includes `product_id`
**Decided (frozen)** · 2026-10-29 · *`gateway/internal/cache/key.go` (built 2026-09-09), `interfaces.md` §A and §D (v0.23), `Final_Proposal.md` (design table row 7, the stack table, §9's isolation controls, the workload bullet)*

Tier 1 is keyed by `sha256(normalized_query "\x00" product_id)`. An empty `product_id` is its own partition, never a
wildcard. This supersedes the alternative the proposal rejected ("adding `product_id` to the Tier-1 key — it moves C1's
work into the cache key"). It records a change that was built on 2026-09-09 for an MVP demo without a decision; the code
said so itself ("a superseding ADR is still owed before this is citable or mergeable", `key.go`).

- **Rationale.**
  - **Tier 1 runs no reuse rule.** A generic question asked on two product pages, such as "is it waterproof?", has the
    same normalized text and different answers. Without `product_id` in the key, Tier 1 would serve product A's answer
    to product B: a false hit that no rule ever sees. The author chose to keep the key for this reason (2026-10-29).
  - **It moves none of C1's work on the frozen workload.** On `v1`, every normalized question belongs to exactly one
    product: 622 forms in 622 validation queries and 652 in 652 test queries, with 0 shared across products. That was
    checked on 2026-10-29 with a Python copy of `cache.Normalize`. The proposal's worry holds only for a workload with
    the same normalized text on different products, and `v1` has none, because its queries are self-contained and name
    their product.
- **Alternatives.**
  - **Remove `product_id` from the key, as the proposal said.** Rejected by the author: unsafe in real traffic, and no
    difference on the frozen workload.
  - **Keep the code and leave the record as it was.** Rejected: the contract said "keyed by `sha256(normalized_query)`"
    and "not a cache key", so contract and code disagreed, and the code itself called the result not citable.
- **Consequences.**
  - **Configuration 2 (exact-only) measures exact repeats within a product.** The write-up says so.
  - **G3 still matters within a product.** No two queries with different answers may share a normalized form. Across
    products, the key now separates them.
  - **Policy questions are scoped too.** A policy question that carries a `product_id` gets one Tier-1 entry per
    product: the capacity cost `interfaces.md` §A warns of for the policy lane. That cost is 0 on `v1` (no shared forms).
    Any future workload must be checked again, and if it has cross-product identical questions, this cost and the
    B-cross reading must be reported.
  - **Stale text, corrected 2026-10-29:** `interfaces.md` §A and §D, the proposal, and the comments in
    `gateway/internal/cache/key.go` and `gateway/internal/httpapi/types.go`, which had said an ADR was owed.
- **Invalidates:** none — no `run_id` exists. The key has included `product_id` since 2026-09-09, before any run, and on
  the frozen `v1` workload it changes no Tier-1 hit.

### ADR-019 — The served Tier-2 rule is similarity ∧ namespace ∧ support; θ is a logged counterfactual; configuration 3 is similarity alone
**Decided (scope)** · 2026-10-30 · *`gateway/internal/reuse/lane.go` (`DecideNamespace`), `httpapi/cascade.go` (the counterfactual), `reuse/cause.go`; `super-plan.md` F-K, items 6.0, 6.1 and 6.2; `Final_Proposal.md` and `CLAUDE.md` (listed, not edited); evidence `docs/work/2026-10-30-adr-019-theta-overlap/`*

> **Clarified 2026-10-30 (no change of decision).** Where the counterfactual is written, precisely:
> `source_overlap` is a field of the **evaluation record** (§H) and of the `/ask` response; `overlap_decision` is a
> field of the **`/ask` response only** (`httpapi/types.go`), not of the record. An analysis that needs the
> counterfactual decision computes it from the record as `source_overlap ≥ θ`, with the run's θ (`REUSE_THETA`,
> logged at start). Found while writing `docs/1-System Docs/Codebase/gateway/reuse.md`.

The served Tier-2 reuse rule is `sim(q,e) ≥ τ ∧ namespace(q) = namespace(e) ∧ support(answer(e), text(retrieve(q)))`,
with the support gate switchable per run (ADR-010) and the MIXED lane's composite key (ADR-016). The containment
conjunct `overlap(retrieve(q), sources(e)) ≥ θ` is **not served**. It is computed for every candidate that clears τ
and logged as a counterfactual (`overlap_decision`, `source_overlap`), never as a serve decision, and **θ is not
swept**. **Configuration 3**, the fixed-threshold baseline and GPTCache's decision rule, is **similarity alone**: the
nearest Tier-2 entry overall (k = 1, `cache.Store.NearestTier2`) and τ, with no namespace, no containment and no
support gate. Configuration 4 is the served rule in its three arms (ADR-016). This settles F-K, which had been open
since 2026-10-04 (`super-plan.md`, "Found while closing 1.2").

- **Rationale.**
  - **The structural reason (the author, 2026-10-26).** Retrieval is scoped by `product_id` (`interfaces.md` §B
    v0.8): it keeps one product's chunks and all policy chunks. A product has about 3.2 chunks (491 product chunks
    over 152 products), and `top_k = 5`. So two questions about one product retrieve nearly the same chunks, and
    their overlap is about 1 whatever is asked. Containment then cannot tell a paraphrase from a same-product trap.
    It is the same fact as G1's failure (ADR-014), seen from the rule's side.
  - **Measured on 2026-10-30, on the `v1` validation split** (416 pairs, pressure 2, citable: no; evidence above).
    The overlap was computed as `rule.go` computes it, on product-scoped retrievals:

    | Pairs | n | mean overlap | overlap = 1.0 | overlap ≥ 0.6 |
    | :--- | ---: | ---: | ---: | ---: |
    | paraphrase with its seed (should reuse) | 281 | 0.876 | 75 % | 86 % |
    | B-within probe with its pair (should refuse) | 124 | 0.784 | 47 % | 85 % |
    | B-cross probe with its pair (should refuse) | 11 | 0.000 | 0 % | 0 % |

    No θ separates the first two rows. At θ = 0.6, containment admits 86 % of paraphrases and 85 % of B-within
    traps. At θ = 1.0, it admits 75 % and 47 %. The B-cross traps are already separated by the namespace, because
    the two questions are about different products.
  - **Consistent with the earlier record.** The code comment in `reuse/lane.go` cites 2026-09-06, on `dev-v0`
    (not citable): namespace beat containment in 4 of 4 disagreements.
  - **Why configuration 3 is similarity alone.** Similarity within the namespace is exactly configuration 4's
    gate-off arm, so a configuration 3 "with namespace" would duplicate an arm. Similarity alone is also the state
    of practice that the baseline exists to represent. The ladder 3 → 4 (gate off) → 4 (gate on) then reads each
    part directly: namespace's share on B-cross, and the support gate's share on B-within.
- **Alternatives.**
  - **Serve θ, making the rule four conjuncts as the proposal and `CLAUDE.md` state.** Rejected on the
    measurement above: at every θ it either admits most same-product traps or refuses many paraphrases, so it
    adds a sweep dimension with no power to separate.
  - **Unscoped retrieval, so that containment could see differences.** Rejected: product scoping fixed a measured
    cross-product grounding failure (`interfaces.md` §B v0.8). Reverting it trades a real failure for a parameter
    that can be swept.
  - **Configuration 3 with the namespace.** Rejected: that is configuration 4 with the gate off, and it would
    fold the namespace's B-cross gain into the baseline.
- **Consequences.**
  - **C1 is restated around the served rule.** The claim becomes: similarity within a namespace partition,
    plus a deterministic answer–evidence support gate, sustains more reuse than the best fixed similarity
    threshold at the stated false-hit budget. Containment is not part of the served claim.
    - On B-cross, the gain comes from the namespace partition, by construction: different products never share
      a namespace.
    - On B-within, only the support gate can refuse a trap, and the gate is adopted from prior work, not claimed.
    - So what is new is the combination and its evaluation: the frontier at a stated budget, measured on a
      governed platform. **This needs the advisor's view before Phase 6.**
  - **Stale text, listed and not edited** (the author's files):
    - `Final_Proposal.md`: the claim's "source-containment rule" wording in §1 and §2, and configuration 4's
      definition in the §9.2 table (`sim ≥ τ ∧ namespace ∧ overlap ≥ θ`);
    - `CLAUDE.md`: "the reuse decision is four conjuncts", and "θ and τ are swept".
  - **θ is not swept.** Item 6.1's pre-registration covers τ's granularity and the selection objective. The lane
    band is pinned by ADR-016, and θ's range is no longer needed.
  - **The overlap stays logged at decision time** (`interfaces.md` §H). The write-up reports its distribution by
    stratum as the evidence for this decision, using the same method on the test split. `CauseContainment` stays
    unreturned. The metric definitions (P1, item 5.1) must say that `cache` and `cause` are the served decision
    and that the overlap fields are counterfactual.
  - **Configuration selection does not exist in code.**
    - `CONFIG_ID` only labels records.
    - Configuration 3 has had no code path since ADR-004.
    - Configurations 1 and 2 need their paths too.
    - The static-cache arm and the 3 ⋈ 4 (gate off) join have no item.

    **New `super-plan.md` item 6.0 owns all of these**, before 6.1 and 6.2. Item 7.1's ladder needs
    configurations 1, 2 and 5.
- **Invalidates:** none — no `run_id` exists. Every log since this repository's base commit (2026-09-21, the earliest
  history that can be checked) already served the namespace rule, and no `config_id` in any log selected a path: it
  was a label only.

### ADR-020 — Product-scoped retrieval keeps only the asked product's category of policy
**Decided (method)** · 2026-10-31 · *`rag/src/rag/retrieve.py` (`_ensure_category_policies`, `_swap_foreign_policies`), `rag/tests/test_retrieve_category.py`; `interfaces.md` §B v0.26; `gateway/internal/ragclient/retrieve.go` (comment); no task trail (done in chat at the author's instruction); evidence `docs/work/2026-10-31-category-scoping-probe/`*

When a request carries `product_id`, retrieval runs as before: the natural top-k search, then drop other products'
chunks, then splice in the product's own chunk. **Then each policy chunk whose `category` differs from the asked
product's category is replaced** by the best unused policy chunk of the product's category, from one more search
filtered on `kind = policy ∧ category`. The policy slots are refilled in score order. The **number** of policy chunks
stays the natural ranking's, so `PolicyFraction` and the lane do not move. A policy with no category applies to every
product and is kept. An unknown product, or a request without `product_id`, is unchanged.

- **Rationale.**
  - **The policy corpus is per category, and the ranking did not know the category.** Each of the 12 policy
    documents has one `category` (ADR-012), the windows differ (laptops new 30 days, phones 14, furniture opened
    180), and the `category` tag was already on every chunk (`rag/store.py`). But nothing in the search used it.
  - **Measured before the change, on the `v1` validation split** (embedding model only, pressure 1, citable: no):
    of 170 POLICY-lane questions with a `product_id`, **58** had another category's policy chunk in the top 5,
    and **13** ranked another category's policy first (11 of them in stratum C). Rank-1 policy is the POLICY
    lane's namespace, so each of those was a wrong answer and a wrong cache partition at once.
  - **A question that does not name its category always failed.** "How long is the warranty on this?" ranked
    `policy-warranty-laptops` first for 12 of 12 electronics, furniture and phones products, and "can I return
    this if I opened it?" ranked `policy-return-furniture-opened` first for 12 of 12 products in each other
    category. The workload names its category (`Final_Proposal.md` §9.3), so its 13 understate what a real
    user meets.
  - **Why now:** item 5.1's reference answers are `LLM(retrieve(q), q)`. Built on the old retrieval, a reference
    would share the cached answer's wrong policy, and the judge would call the reuse correct. No run exists yet.
- **Alternatives.**
  - **Drop foreign policy chunks and replace nothing.** Rejected: for a question that does not name its category
    the right policy is rarely in the natural top 5, so it would lose every policy chunk and move to the SPEC lane.
    That changes `PolicyFraction`, which this decision keeps fixed.
  - **Pre-filter to this product and its category's policies.** Rejected: about 3 product chunks and 8 – 12 policy
    chunks against `top_k = 5` is the too-small pool that flooded `PolicyFraction` in v0.8 (`interfaces.md` §B).
  - **Put the category in the POLICY namespace only.** Rejected: the LLM would still read the wrong policy, so the
    first answer is already wrong.
  - **Keep retrieval and report it as a limitation.** Rejected by the author: it would build 5.1's reference set
    on a retrieval known to be wrong.
- **Consequences.**
  - **Measured after the change** (same split and probe; pressure 1 before, 2 at the end; citable: no): foreign
    policy chunks 58 → **0**, foreign rank-1 13 → **0**, rank-1 document not the gold one 38 → **26**. The lane
    counts are identical (MIXED off: SPEC 436, POLICY 186; MIXED on: 436 / 24 / 162).
    The three questions that do not name their category now rank their own category's policy first for 12 of 12
    products in every category, and none loses its policy chunks. The 2026-10-30 condition-routing probe gives
    99 / 121 (was 98) and 9 / 13 with and without the condition word, and 24 / 43 synonyms (unchanged): every
    case left is inside one category (pressure 2, citable: no).
  - **What is left is inside one category.** 21 of the 26 are B-within traps (opened against unopened, new
    against renewed): RQ2a's residual, which this does not touch and is not meant to.
  - **Cost.** One more filtered vector search, and one more query embedding inside `Retrieve`, only when a foreign
    policy chunk is present (58 of 170 above; every question that does not name its category). `Retrieve` runs
    beside the gateway's embedding on every Tier-1 miss, so this can add to Tier-2 hit-path latency. Phase 7
    measures it, with item 7.0.
  - **Checked:** 8 new pure tests and 2 new live tests (each live test also shows the old ranking failing with the
    swap turned off); the 5 existing scoping tests unchanged; `make seam-check` and `make verify` pass
    (2026-10-31).
  - **Frozen corpus statistics measured on the old retrieval.** The corpus files, the snapshot and chunk digests,
    `K` and the capacity do not change, and `data/v1-freeze.json` is write-once and not rewritten. But
    `corpus_gate.py` retrieves through the same scoped `retrieve`, so the freeze's **G1 (21 of 50) and G2** were
    measured on the old retrieval. **Open:** re-run `make gate-corpus` in green pressure into a new folder and
    record G1 and G2 here. ADR-019's overlap table and the 2026-10-30 condition-routing probe are read as "before
    ADR-020".
  - **Item 5.1** (trail `docs/work/2026-10-30-judge-harness/`, open at `spec`) generates its references after this
    change. Its judge decision becomes ADR-022 and its contract change v0.28 (ADR-021 and v0.27 went to the
    own-product refill, 2026-10-31).
  - **Stale text, listed and not edited** (the author's files): `Final_Proposal.md` §9.3 ("scopes retrieval to that
    product plus all policy content"), ADR-019's rationale ("all policy chunks"), and the retrieval descriptions in
    `docs/1-System Docs/` (`Codebase/gateway/ragclient.md:39` says "every policy chunk").
- **Invalidates:** none — no `run_id` exists. Item 4.4's live runs (not citable) used the old retrieval; their
  completeness and precision are computed from each run's own `entry_sources`, so they stand as functional results.

### ADR-021 — Product-scoped retrieval refills other products' slots with the product's own chunks when no policy chunk ranked
**Decided (method)** · 2026-10-31 · *`rag/src/rag/retrieve.py` (`_refill_own`, `_ensure_own_chunks`, `_REFILL_POLICY_FREE_ONLY`), `rag/tests/test_retrieve_own_chunks.py`; `interfaces.md` §B v0.27; plan and evidence `docs/work/2026-10-31-rag-correctness/` (not a task trail: a light plan chosen by the author)*

When a request carries `product_id` and the natural top k holds **no policy chunk**, each slot that held another
product's chunk is refilled with this product's best unused chunk, from one search filtered on its `doc_id`, and the
product slots are put in score order. When the natural top k holds any policy chunk, retrieval is unchanged: other
products' chunks are dropped as before (v0.8). The splice of the product's own chunk and ADR-020's category swap run
after it, as before.

- **Rationale.**
  - **Spec questions kept one chunk.** The natural top k is taken over the whole corpus, so for a spec question it is
    mostly other products' chunks, and dropping them left **231 of 431** `v1` validation spec questions with a
    single chunk of their own product, against 1 – 8 chunks per product.
  - **That chunk often did not hold the answer**, so the answer was wrong at the MISS, before any reuse, and was
    then cached. Five cases were seen on 2026-10-31, among them "What comes in the box?" (the box list is in
    `#chunk-5`; only `#chunk-0` was retrieved) and "What is the standby time?" ("I don't know"; 400 hours is in
    `#chunk-1`). Two paraphrases also kept two different single chunks, so the support gate refused correct reuse.
  - **The author's priority** (2026-10-31, with the mentor): answers must be right at the RAG before the cache is
    measured.
- **Alternatives** (measured on the validation split, embedding only, pressure 1, citable: no;
  `variant-probe-output.txt` in the plan folder).
  - **V1, refill every product-scoped retrieval.** One-chunk spec questions 96, but it moved the MIXED-on lane
    counts (MIXED 24 → 30, POLICY 162 → 156). Rejected by the choice rule written before the measurement.
  - **Raise `top_k`.** Rejected: `top_k` is frozen.
  - **Keep it and report it.** Rejected by the author: it leaves wrong answers at the MISS.
- **Consequences.**
  - **Measured after** (same split, pressure 1): one-chunk spec questions **231 → 98**; the five cases retrieve the
    chunk that holds their answer (0 / 5 → 5 / 5); lane counts unchanged under both MIXED arms, by construction;
    category probe 0, rank-1 policy not the gold one 26 / 167, condition-routing 99 / 121, 9 / 13, 24 / 43, all as
    before. 11 new tests (6 pure, 5 live; the live ones failed on the ADR-020 retrieval first, `red-run.txt`);
    existing tests unchanged; `make seam-check` and `make verify` pass.
  - **Stratum D gets no refill.** A question about a product and a policy keeps the old behaviour, so its product
    half can still miss its chunk. A limitation, chosen to keep every lane fixed.
  - **Cost.** One more filtered vector search, and one more query embedding inside `Retrieve`, for a spec question
    whose natural top k held another product's chunk. It is on the Tier-2 hit path (retrieval runs beside the
    gateway's embedding); Phase 7 measures it, with item 7.0.
  - **Numbers measured on the old retrieval** are read as "before ADR-021": ADR-019's overlap table (spec
    retrievals now hold more chunks), the 2026-10-31 manual probes, and the freeze's G1 / G2, which the plan's §2
    re-measures once for ADR-020 and ADR-021 together.
  - **G1 and G2 on the ADR-020 + ADR-021 retrieval** (`make gate-corpus`, 2026-10-31, pressure 1 in all 53
    readings; report `data/v1-draft/gate/after-adr-021/report.json`). G1 **26** pairs (validation 17, test 9)
    against the floor of 50: still FAILED, so ADR-014's reading of C1 stands. G2 B-within 7 and 4, B-cross 10
    and 5. Source overlap over the 1,342 high-similarity pairs: mean 0.835, variance 0.0713 (was 0.797,
    0.0769). The corpus is unchanged: the index check passes and the snapshot digest is the frozen one.
  - **End-to-end answer checks** (plan 1.5, 2026-10-31, the demo gateway, pressure 1 – 2, every run from a cold
    cache, citable: no; outputs in the plan folder, those quoting corpus text under its gitignored
    `evidence/private/`). **Failed on two counts**, accepted by the author the same day
    as failed with known causes:
    - **One case fails at the generator, not at retrieval.** Each of the five cases was asked three times. Four
      state the fact in at least 2 of 3. "Is a carrying case included?" answers "No" in 3 of 3, although
      `#chunk-1` ("provided EVA carrying bag") is retrieved every time. The plan's §3 is the lever.
    - **Trap T2 became a TIER2_HIT.** "15 hours", the answer to the Bluetooth-only question, was served to the
      question with noise cancelling on (12 hours). Similarity 0.907, as before ADR-021. `S_lex` 1.00: the answer
      is two words, and tokens under three characters are dropped, so only "hours" is scored. The numeric arm
      admitted it too, as the evidence is the same product's chunks. This is the same-evidence,
      opposite-condition residual, not an effect of the retrieval: before ADR-021 it was refused only because
      that answer was longer (`S_lex` 0.43).
    - Paraphrases served 2 / 8 (before 0 / 8). Self-support 19 / 29 (before 16 / 30): spec 10 / 16 (was 7 / 17),
      policy 9 / 13 unchanged.
  - **The generator's prompt, measured** (plan §3.1, 2026-10-31, validation split, τ 0.85, gate on with both arms,
    MIXED off, one sample per arm, the gateway's own `embed` and `reuse` code; pressure 1 in 438 of 440 readings;
    citable: no). The candidate prompt was **not adopted**: the paraphrase pass rate rose 5.0 points (88 → 102 of
    281, 31.3 % → 36.3 %) against the 15 the rule needed, and the B-within pass rate did not move (42 of 124 under
    both). **The old prompt's measured cost:** of the 220 paraphrase pairs that clear τ and the namespace, the
    support gate refuses 132 (118 with the candidate), more than τ refuses (57). "Don't know" on answerable first
    questions 17 / 200 (candidate 14); median answer 44 words (candidate 29).
  - **B-within pairs served at τ 0.85: 42 of 124, under either prompt.** 36 are policy-condition pairs in which one
    of the two questions retrieved the other condition's policy document first (18 each way), so both share a
    namespace and evidence. A condition-routing effect of the ADR-020 + ADR-021 retrieval, not of the prompt.
    Whether each served answer is wrong is for item 5.1's judge.
  - **Item 5.1's numbers move:** its judge decision is ADR-022 and its contract change v0.28 (the plan closed
    2026-10-31). Its `RETRIEVAL_VERSION` starts at this retrieval.
- **Invalidates:** none — no `run_id` exists.

### ADR-022 — The offline judge is `gemma3:4b-it-q4_K_M` with prompt v1 at temperature 0, and a reference is built from the question's gold documents
**Decided (frozen)** · 2026-11-01 · *`experiments/judge/judge-v1.json`, `prompt-v1.txt`; `experiments/scripts/judge.py`, `judge_references.py`, `run_manifest.py`, `replay.py`; `contracts/interfaces.md` §H and §I (v0.28); `contracts/metrics.md`; `preregistration.md`; `rag/src/rag/config.py` (`RETRIEVAL_VERSION`); trail `docs/work/2026-10-30-judge-harness/`*

The judge that labels every served answer is **`gemma3:4b-it-q4_K_M`**, digest
`a2af6cc3eb7fa8be8504abaf9b04e88f17a119ec3f04a3addf55f92841195f5a`, run in Ollama alone after the generator is
unloaded. Its prompt is `experiments/judge/prompt-v1.txt`, sha256
`5e827704cdcbabaab800173b3588dc2a266c0c17559600502ea96b0615d3e57a`. Its options are `temperature 0`, `seed 20261031`,
`num_ctx 4096` and `num_predict 8`. gemma3 lists no thinking mode, so no `think` field is sent; the scripts send
`think: false` only to a model whose `/api/show` lists `thinking`. A reply counts only if it equals `CORRECT` or
`INCORRECT` once white space is trimmed at both ends. Anything else is `UNPARSED`, and the raw reply is stored.
`experiments/judge/judge-v1.json` holds all of this (its sha256 is `1beb1fbd864f919994e9588852cbbaf8f6448b5ede16f547471a022150594d11`,
and `preregistration.md` holds the same hash).

Each served answer is judged against a **reference** built from the question's **gold documents**:
`Answer(query, product_id, gold evidence)`, the served generator and prompt, where the gold evidence is every chunk of
the query's `doc_ids` in document order, passed as `retrieved_chunk_ids`. One reference is generated per distinct
`(question, product_id)` and stored. A verdict is keyed by `vk1` (`interfaces.md` §H), and each `INCORRECT` record gets
one error layer (`metrics.md` R7). The counting rules are `counting-v1`.

- **Rationale.**
  - **The judge is not the generator.** A judge from the generator's family would agree with itself (`Final_Proposal.md`
    §9.3). Qwen's family is out, and so is Claude (ADR-013). `gemma3:4b-it-q4_K_M` is Google's, 3.3 GB on disk, and
    already pulled.
  - **It fits the envelope.** The envelope cannot hold two models, so the generator is unloaded first and the judge
    runs alone. Its 3.3 GB on disk should fit the ~5–6 GB that is free; that is reasoned, and the cost run reads the
    judge's footprint. An API judge would send PQA-derived text off the machine, and redistribution of that text is not
    granted.
  - **Gold evidence, not the run's retrieval.** `Final_Proposal.md` §9.3 defines the reference as
    `LLM(retrieve(q), q)`. A request that retrieved the wrong policy document would get a reference with the same
    error, and the judge would call the reuse correct. After ADR-020 the rank-1 policy document is still not the gold
    one for **26 of 167** validation policy questions (21 in B-within). On the ADR-021 retrieval, **42 of 124**
    validation B-within pairs pass the full gate at τ 0.85 (either prompt), and **36 of the 42** are policy-condition
    pairs in which one question ranked the other condition's document first (ADR-021, its plan's §3.1; citable: no).
    Gold evidence removes that loop.
  - **The rubric covers three cases that decide the false-hit rate:** a wrong product or policy is `INCORRECT`; a bare
    "Yes." or "No." is `CORRECT` when the reference gives the same yes or no; and for an unanswerable question a
    "don't know" is `CORRECT` and an invented answer is `INCORRECT`.
  - **The parse reads exact tokens only.** `INCORRECT` contains `CORRECT`, so a substring test would call every wrong
    answer right.
  - **The key is a netstring over three fields.** A key on the answer alone merges `(q1, A)` and `(q2, A)`, and the
    false-hit rate takes whichever verdict came first.
- **Alternatives.** None was measured: how good a judge is, is item 5.2's measurement.
  - **`qwen2.5:3b` and `qwen3:4b`.** Qwen's family. Rejected by the first rule above.
  - **`gemma3:1b`.** 0.8 GB and likely a weaker judge. Rejected.
  - **`gemma4:e2b`.** 7.2 GB on disk. It does not fit the ~5–6 GB that is free. Rejected.
  - **An API judge.** Rejected: it sends PQA-derived text off the machine.
  - **A reference built from the run's own retrieval**, as `Final_Proposal.md` §9.3 says. Rejected on the numbers above.
  - **Calling a separate `rag.server` over gRPC for the references.** Rejected: the in-process `Answer` handler is the
    same code, with no port or process to manage.
- **Consequences.**
  - **The reference definition changes** from `LLM(retrieve(q), q)` to `LLM(gold(q), q)`. `Final_Proposal.md` §5 C1 and
    §9.3 describe the old one and are stale (the author's file, not edited).
  - **Two rubric choices are the author's:** a bare same-polarity "Yes." is `CORRECT`, and so is a partial answer that
    says nothing wrong. Either choice moves the false-hit rate, so the author confirms both.
  - **Not known yet.** How good `gemma3:4b` is as a judge: the 12 sanity pairs (plan step 5.3) catch gross errors only,
    and item 5.2 measures agreement with the author's labels. Whether `temperature 0` with a seed repeats on Ollama
    0.33.2: the cost run re-judges 30 keys and counts the flips. The `UNPARSED` share: above 2 % stops the work, and a
    prompt v2 would use Ollama's `format` with an enum of the two words.
  - **A prompt change is a new version.** Any change to the model, the prompt or the options is `judge-v2`, with a new
    entry in `preregistration.md`. A wrong sanity verdict stops the work and does not edit the prompt.
  - **A reference is one sample** of a generator at `temperature 1` (U8), so it can be wrong. Item 5.2 measures that
    noise (`metrics.md`, layer 5).
  - **New frozen values:** the judge and its digest, the prompt version and hash, the options, the verdict key, the
    counting rules, the reference definition, and the reference set's hash (a second entry in `preregistration.md`,
    before the first verdict). No existing frozen value changes: the generator, the embedding model, `τ_s`, δ
    (provisional until 5.3), the capacity ratio and `top_k` stay as they are.
  - **`RETRIEVAL_VERSION`** is new in `rag/src/rag/config.py`, `adr-021` first. Every ADR that changes retrieval bumps
    it, and the run manifest and the reference set record it. The judge refuses a run whose retrieval is not the
    reference set's.
  - **P1 closes.** The metric definitions are `contracts/metrics.md`, the run manifest is `interfaces.md` §I, and the
    pre-registration record is `preregistration.md`.
  - **Out of scope here:** judging under `mutation: on` (item 6.5, where the gold text depends on the epoch), the
    test split's references, and δ (item 5.3).
  - **Cost.** One model, loaded alone. A guess of 1–3 s per key and about 600 keys per run; the cost run measures it.
- **Invalidates:** none — no `run_id` exists.

---

### ADR-023 — References are written by a pinned reference writer, `qwen3.5:4b-q4_K_M` at temperature 0; the served generator stays `qwen3.5:2b-q4_K_M`
**Decided (frozen)** · 2026-11-01 · the author · *amends ADR-022's reference definition; `experiments/judge/reference-writer-v1.json`; `experiments/scripts/judge_references.py`, `judge.py`; `contracts/interfaces.md` §I (v0.29); `contracts/metrics.md` layer 5; `preregistration.md` Entry 4; trails `docs/work/2026-10-30-judge-harness/` (design §4, plan Phase 10) and `docs/work/2026-11-01-generator-selection/`*

A reference is `LLM_w(gold(q), q)`. `LLM_w` is the **reference writer**: `qwen3.5:4b-q4_K_M`, digest
`2a654d98e6fba55d452b7043684e9b57a947e393bbffa62485a7aac05ee4eefd`, with `think: false`, `num_ctx` 8192, `temperature`
0 and `seed` 20261101. It uses the served prompt (`generate._PROMPT_TEMPLATE`, sha256 `3e224f45…`) and the same gold
evidence as before: every chunk of the query's `doc_ids`, in order. `experiments/judge/reference-writer-v1.json` holds
these values. The **served generator does not change**: `qwen3.5:2b-q4_K_M` (CLAUDE.md, `rag/src/rag/config.py`),
the model every run measures.

- **Rationale.**
  - **The reference is the measuring instrument, and the generator is not the research object.** The author read
    30 of the 2B references (the judge-harness plan, step 4.6). Five were wrong: 17 %, Wilson 95 % [7.3, 33.6],
    citable: no. Even the low end of that interval is above δ = 5 %, so the false-hit rate could not be told apart
    from reference error.
  - **The 2B errors are the model, not the sampling.** At temperature 0, 2B keeps the same errors. Three of the five
    are one template: an opened phone's $45 fee, answered "the model is not mentioned".
  - **4B wrote 2 wrong of the same 30** (rows 17 and 25) in the generator comparison. That reading is provisional and
    the main session's, not blind. 4B invented no fact and repeated byte for byte across two runs. The comparison's
    other candidates were rejected for memory (Gemma 4 E2B, 7.0 GB, and the judge's family), for unhonoured
    `think: false` (Granite 4.2 3B), and for invented facts (Phi-4-mini, Ministral 3 3B).
  - **Serving stays on 2B** because the machine bounds it (the author, 2026-11-01). 4B decodes at about half the
    speed (16.9 against 35.9 tok/s), which would halve μ_gen and double every Phase 6 run. The writer runs offline,
    once per split, so its speed costs nothing at run time.
  - **Judge independence holds.** The writer is Qwen and the judge is Gemma.
- **Alternatives.**
  - **Switch the served generator to 4B.** Rejected by the author: the model is outside the thesis's scope, and the
    run time would double.
  - **An evidence-based judge, with no reference.** Not chosen now. It needs a new judge prompt and gives the 4B judge
    a harder task, unmeasured. Item 5.2's reference-free labels measure that scheme anyway.
  - **Keep the 2B references** and report 17 % as the noise floor. Rejected: δ = 5 % could not be finalised.
- **Consequences.**
  - **The reference set is rebuilt** with the writer (Phase 10). Entry 2's 2B set is kept as the baseline at
    `experiments/references/validation-qwen2b-t1/`, renamed and not edited. Entry 4 of `preregistration.md` records
    the new set's hash before the first verdict.
  - **`version.json` gains a `reference_writer` block**, and `make judge` refuses a set whose writer differs from
    `reference-writer-v1.json`. The `generator` comparison between the manifest and `version.json` stays: it ties the
    references to the study state (the served generator) they were frozen beside.
  - **The miss path will read worse.** 2B answers on a MISS are now judged against a stronger reference, so more of
    them are `INCORRECT`. That is 2B's real error, reported as the miss-path baseline (M20).
  - **Layer 5 (`metrics.md`) still applies.** A reference can still be wrong. The noise is now one temperature-0
    writer's, and item 5.2 measures it.
  - **The author re-marks only `reference right`** on the same 30 rows (`sufficiency-v3.md`, blind), and step 4.7's
    stop rule applies to it.
  - **New frozen values:** the reference writer, its digest and its options. **Changed:** ADR-022's reference
    definition. **Unchanged:** the served generator, the judge, the prompt, the counting rules and every other
    frozen value.
- **Invalidates:** none — no `run_id` exists. Entry 2's reference set is superseded for verdicts and kept as the
  baseline.

### ADR-024 — With a `product_id`, the POLICY namespace names the product as well as the policy document
**Decided (method)** · 2026-11-07 · the author · *`super-plan.md` item 5.6; open question F-NAME; `gateway/internal/reuse/lane.go` (`Namespace`); `contracts/interfaces.md` §A (`product_id`) and §D; `docs/1-System Docs/Tier 2.md` Step 4, Examples A and B*

The study takes option (b) of item 5.6. When a request carries a `product_id`, the POLICY namespace is built from
**the product and the rank-1 policy document**, not from the policy document alone. Without a `product_id`, it stays
the rank-1 policy document, as today. A POLICY namespace and a MIXED namespace must still never be equal, so the
lanes cannot meet through the namespace (the property `lane.go` states for `mixedSeparator`). The format is the
build task's choice: `{policy_doc}@{product_id}`. **Built 2026-11-10** (trail
`docs/work/2026-11-10-policy-namespace-product/`, `interfaces.md` v0.32).

- **Rationale.**
  - **It is the largest false-hit cause measured so far.** In the cost run `2026-11-01T21-17-56_cfg4_judgecost`
    (configuration 4, gate on, MIXED off, validation, τ 0.85, citable: no), 6 of 94 Tier-2 hits came from another
    product's entry. The judge called 4 of them `INCORRECT`: 3 named the other product, and 1 was a stratum-D hit
    with another desk's finish. The support gate passed all 4 (`S_lex` 0.60–0.74). 4 of 94 is about 4.3 %, close
    to the provisional δ = 5 % from one cause alone.
  - **It was seen again live.** In `Tier 2.md` Example B (e) (7 Nov 2026, citable: no), a warranty question asked on
    one pair of headphones was served the answer written for another pair, which says "Soundcore store". The gate
    passed it at 0.8421: the brand is 1 word of 38.
  - **It changes no answer.** The served prompt, the references (ADR-022, ADR-023) and item 5.2's pairs stay valid.
- **Alternatives.**
  - **(a) A prompt that keeps product names out of policy answers.** Rejected. It changes the served prompt, which
    the reference writer also uses (ADR-023, hash `3e224f45…`), so the references and item 5.2 would be redone.
    A prompt also gives no guarantee: a 2B model can still copy the name.
  - **(c) Keep it and report it.** Rejected. One cause would use most of the false-hit budget.
  - **(d) A provenance check in the gate:** refuse when the cached answer holds a word that appears only in the
    entry's own product chunks and not in the new evidence. It would keep the 2 correct cross-product hits. Not
    taken: it is a new mechanism with n = 6 behind it, and it changes the gate the thesis adopts from prior work.
    Future work.
- **Consequences.**
  - **No reuse across products in the POLICY lane** when a `product_id` is present. In the cost run that removes
    2 correct and 4 wrong hits. Each product now writes its own policy answers, so the cache holds more entries and
    the model generates more often. On `v1` the cost is small. With real traffic, where many products share one
    policy, it would be larger: the write-up reports it as a limit.
  - **Framing.** Separation across products now comes from `product_id`, request metadata, in every lane.
    Retrieval provenance still decides the policy half (which kind, condition or region document) and feeds the
    gate. So the claim rests on the B-within stratum, as `data-card.md` §2 ("Why B is split") already warns, and the write-up must not
    credit provenance for B-cross.
  - **MIXED (ADR-016) shrinks.** With a `product_id`, POLICY and MIXED both carry the product, so the MIXED arm's
    measured effect is mostly lane separation. ADR-016 stands, and its arms still run.
  - **The check that shows the fix works** (item 5.6): (1) a unit test: the same policy chunks with two
    `product_id`s give two POLICY namespaces, no `product_id` gives the policy document, and a POLICY and a MIXED
    namespace built from the same pair differ; (2) a live replay of `Tier 2.md` Example B, Question 4, now ends as a
    MISS with nothing judged; (3) Phase 6 counts POLICY-lane hits whose entry was written for another `product_id`,
    and the count is 0 for requests that carry one.
  - **Tests.** The existing lane tests build POLICY namespaces with no `product_id`, so they keep their meaning. A
    test that pins a POLICY namespace with a `product_id` becomes stale, and changing it needs the author's approval
    in the task's `design.md` §4.
  - **Stale text, updated by the build task:** `interfaces.md` §A ("the policy lane ignores it") and §D, a contract
    change (v0.32; v0.30 went to ADR-025, v0.31 to F-L); `Tier 2.md` Step 4 ("Why are policy answers not split by product?"), Example A Question 5 and
    Example B (e); the false-miss row 6 of `Tier 2.md` §12a, which now applies to the POLICY lane too;
    `Final_Proposal.md`, the author's to edit.
  - **Unchanged:** Tier 1 (its key already holds `product_id`, ADR-018), the lane rule and its band, the gate, τ,
    the dependency map and every other frozen value.
- **Invalidates:** no citable run. The cost run `2026-11-01T21-17-56_cfg4_judgecost` (citable: no) ran the old
  POLICY namespace and is read as "before ADR-024". So are `Tier 2.md` Examples A and B, and the 2026-10-31 prompt
  probe's cross-product pairs, if any.

### ADR-025 — Every `/ask` request must carry a `product_id`
**Decided (interface)** · 2026-11-08 · the author · *`contracts/interfaces.md` §A (v0.30); `gateway/internal/httpapi/handler.go` (`Ask`); `data/workload-v1-validation.json`*

The gateway refuses a request whose `product_id` is absent, empty or blank, with `400`. The check sits on the
malformed-request path, before any record exists, so no new outcome enters the evaluation log (§H). It does not
check that the id names a real product. **Built 2026-11-08**, with the new test `TestRejectsMissingProductID`;
`make test-go` passed.

- **Rationale.**
  - **Every real caller has one.** The demo UI sends the product of the page. All 652 test queries and 606 of the
    622 validation queries carry one.
  - **A request with no product takes the weak path.** Retrieval is not scoped, so it can return other products'
    chunks (`Tier 2.md` Example A as first written), and the SPEC namespace falls back to the rank-1 product chunk,
    which drifts across paraphrases (`interfaces.md` §A, v0.6).
- **Alternatives.**
  - **Keep it optional and trust the clients.** Rejected: a client that forgets it takes the weak path with no error.
  - **Also refuse an unknown id.** Not taken: it needs the corpus on the `/ask` path, and `catalog/` is kept off it
    on purpose. A wrong id still gets an answer, but retrieval drops every product chunk (none is its own) and
    refills none, so only the policy chunks of the top k are left, and there may be none.
- **Consequences.**
  - **Open: the workload is out of step.** 16 validation queries have no `product_id`: the `condition-department`
    probes of `policy-return-laptops-new` and `policy-return-laptops-renewed`, 8 each, all stratum B-within (16 of
    the 124 B-within validation queries). The test split has none. Until this is fixed, `replay.py` and k6 send
    them with no `product_id` and get `400`. **Decided 2026-11-08 (the author): drop them**, because that question
    can no longer reach the system. The rejected fix gave each a laptop `product_id`, which turns the probe into a
    `policy-condition` probe (a kind the workload already has) and means redoing their references. **Not done
    yet:** the workload is regenerated later, through `make workload-build`, which rewrites
    `data/workload-manifest.json`, and the corpus freeze reads that manifest (`freeze_corpus.py`). **It must be
    done before the next replay of validation.** After it, validation has 606 queries and 108 B-within; the
    `condition-department` probe kind is gone.
  - **Callers fixed in the same change:** `make ask` now needs `P=<product_id>`; `make demo` sends `Tier 2.md`
    Example A's `v1` products.
  - **Callers not fixed:** the smoke fallback of `experiments/k6/ask.js` and `SMOKE_QUESTIONS` in
    `experiments/scripts/loadgen_footprint.py` hold `dev-v0` questions with no product, so each now gets `400`.
    `update_set_check.py` sends a query's `product_id` when it has one, so it fails only if it picks one of the 16
    (it can: the update set edits `policy-return-laptops-renewed`).
  - **Code kept:** the lane code and the RAG service still handle `""`, and their tests use it, but `/ask` no
    longer reaches them that way. ADR-024's "without a `product_id`" case is unreachable for the same reason.
    ADR-024's contract change becomes v0.31.
  - **Stale text:** the sentences of `interfaces.md` §A about the absent case (marked in place); `Tier 2.md`
    wherever it describes a request with no `product_id`; `super-plan.md` item 5.5 ("this is the only input guard
    built"). The `types.go` comment is updated.
- **Invalidates:** no citable run. The cost run `2026-11-01T21-17-56_cfg4_judgecost` (citable: no) holds the 16
  requests with no `product_id`; under ADR-025 they would get `400`.

### ADR-026 — δ stays 5 %, read through a correction for `judge-v1`'s measured error; the judge alone cannot certify it
**Decided (method)** · 2026-11-12 · the author · *super-plan.md item 5.3; metrics.md M08; preregistration.md Entry 7; trail docs/work/2026-11-12-delta-noise-floor/*

**δ = 5 %, and it is final.** The value does not change; it stops being provisional. The judge's own error on hits is
the noise floor of M08, and that floor is above 5 %. So `judge-v1` alone cannot certify δ. M08 prints two numbers
side by side: the judged rate, and a corrected rate with an interval.

- **Two rules.** A point **holds δ** when its corrected rate is ≤ 5 %. A point is **certified at δ** only when the
  upper end of its corrected interval is ≤ 5 %.
- **The floor** (`ablation/floor.json`, sha256 `ca82488e3f51b46314ea9631af30f85fdad6ea6b1b76f0d004ff0b6404e36204`).
  Source: the 79 hits of item 5.2 in the cost run `2026-11-01T21-17-56_cfg4_judgecost` (configuration 4, gate on,
  MIXED off, `v1` validation, τ 0.85, `citable: no`), judged by `judge-v1` and labelled by the author. Wilson 95 %:
  - **False alarm** (judge `INCORRECT`, author `correct`): 7/52 = 13.5 % [6.7, 25.3]. This is **the** noise floor: the
    rate the judge gives a cache with no false hits. All 7 are in the `1.0` overlap bucket (7/51).
  - **Miss** (judge `CORRECT`, author `incorrect`): 7/27 = 25.9 % [13.2, 44.7].
  - **Disagreement:** 14/79 = 17.7 % [10.9, 27.6]. One of the 14 is a wrong reference (layer 5), so reference error is
    already inside this number.
- **The correction** (the Rogan–Gladen estimator). For `k` of `n` hits judged `INCORRECT`, with `FA` = 7/52 and
  `MI` = 7/27: `corrected = (k/n − FA) / (1 − MI − FA)`, clipped to [0, 1]. The value before the clip is kept as
  `unclipped`. The interval is the min and max of the clipped formula over the 8 corners of a box: the Wilson
  interval of `k/n`, of `FA` and of `MI`, each at `z` = 2.394 (95 % shared over three intervals, Bonferroni). It is
  refused when `1 − MI − FA` is not positive at any corner (here its smallest value is 0.226). It is `consistent:
  false`, with no corrected rate and no interval, when the judged interval lies wholly below `FA`'s lower end or
  wholly above `1 − MI_lo`: the data then contradict the floor.
- **Worked value.** 165 of 1000 judged `INCORRECT` gives 0.0501 [0, 0.3038]. 134 of 1000 (a judged rate at the floor)
  gives 0 (unclipped −0.001) [0, 0.2307]. `noise_floor.corrected_rate` is tested against both.

- **Rationale.**
  - **The proposal's own definition.** δ was chosen "for measurability": the judge's error against the human sample
    is the noise floor of M08, and "a budget below it cannot be certified" (`Final_Proposal.md` §9, "Target operating
    point"). Item 5.2 measured that error, so δ can now be fixed against it.
  - **The gap is the reason.** A cache with no false hits would be judged about 13.5 % wrong, and a true rate of 5 %
    would be judged about 16.5 %. Even the low end of the false-alarm interval (6.7 %) is above 5 %.
  - **Nothing is hidden.** The judged rate keeps its meaning and its counting rule (`counting-v1`). The corrected
    rate is a second number beside it, so a reader can see both.
  - **The deviation of item 5.2 barely moves the floor.** After two AI reviews the author changed 4 labels (27, 51 and
    54 to `correct`, 93 to `incorrect`). With the original labels the hits give 7/51 false alarms, 8/28 misses and
    15/79 disagreements (items 51, 54 and 93 are hits; item 27 is a MISS).
  - **Verdicts do not depend on load.** At temperature 0, item 5.1 re-judged 30 keys with 0 flips, so the memory
    pressure of 1–2 during the cost run's judging does not change these counts. They stay `citable: no`, like every
    number from item 5.2.
- **Alternatives.**
  - **(B) Raise δ above the floor**, to about 25–28 %. Then δ could be certified, but "false hits at most 25 %" is a
    weak headline. Not taken.
  - **(C) The author labels the hits at every reported operating point.** It needs many more labels from one
    labeller, who also wrote the rule. Not taken.
  - **A new judge version to lower the floor.** Possible, but it means a new prompt, a new pre-registration entry and
    new labels. It is a new item, not part of this decision.
  - **A seeded Monte Carlo interval over Beta draws.** It gives a narrower interval, but Python does not promise the
    same `betavariate` stream across versions, so a recorded interval might not regenerate (item 5.4). The box above
    is deterministic and conservative.
- **Consequences.**
  - **With this floor no point can be certified.** Even a judged rate at the floor has an upper end of 0.23. The
    thesis says "holds δ" and never "certified". Item 6.1-b chooses which of the two rules its selection objective
    uses.
  - **The 3.5 % row** (`Final_Proposal.md` §9.2) stays a second row on the same scale. A corrected 3.5 % is a judged
    15.6 %, and it is also uncertified.
  - **The correction assumes that `FA` and `MI` hold at every point, configuration and stratum.** They were measured
    only at configuration 4, τ 0.85, gate on, on validation, and mostly in bucket `1.0` (below `1.0` has one
    author-`correct` hit, so only the overall hits are used). This is an assumption, not a measurement. Only labelling
    hits from another cell would settle it.
  - **The interval is conservative.** Its joint coverage is at least 95 %; how much more is not known.
  - **More author labels would narrow the box.** The floor's `n` are 52 and 27.
  - **M20 (the miss path) is not corrected.** Its floor would rest on 21 MISS keys.
  - **New frozen values:** the correction formula, its interval method with `z` = 2.394, and the two rules. **New
    recorded value:** the noise floor (`floor.json`). Nothing else changes: `judge-v1`, its prompt, the references,
    `τ_s` and the served generator stay as they are. Pre-registration Entry 7 holds all of it before item 6.1 writes
    its first entry.
  - **Built:** `experiments/scripts/noise_floor.py` and `make ablation-floor`; `interfaces.md` §I, v0.34.
- **Invalidates:** none — no M08 rate and no frontier point has been reported against δ. The cost run
  `2026-11-01T21-17-56_cfg4_judgecost` is read and not changed.

### ADR-027 — A run's `raw/` and `judge/` are kept as one tar outside the repository, and a tracked hash list proves them unchanged
**Decided (data)** · 2026-11-12 · the author · *super-plan.md item 5.4; ADR-005's follow-on; `contracts/interfaces.md` §I (v0.35); `experiments/scripts/raw_archive.py`, `make_figures.py`; trail `docs/work/2026-11-12-figure-generators/`*

ADR-005 put `raw/` outside git and left two things to item 5.4: how the archive is kept and restored, and how a run
stays write-once when git no longer shows an edit. `judge/` holds PQA text too (ADR-022), so it is kept the same way.
This entry decides both. Each run has two files:

- **The archive:** `$RAW_ARCHIVE_DIR/<run_id>.tar`. It holds the run's `raw/` and `judge/` files and nothing else.
  `RAW_ARCHIVE_DIR` defaults to `~/thesis-raw-archive/`. It is outside the repository and is never pushed, because the
  files hold PQA text, redistribution is not granted and the remote is public.
- **The hash list:** `experiments/results/<run_id>/archive.sha256`, tracked and pushed. It has one `<sha256>  <path>`
  line per file under `raw/` and `judge/`, in the `shasum -a 256` format, and no text. So `shasum -a 256 -c
  archive.sha256` in the run folder is a second check that needs none of our code.

How it is used:

- **When.** Right after the run's last write-once step: `make raw-archive RUN_ID=<id>`, and for a judged run after
  `make judge`. It refuses to overwrite the tar or the list. A run judged after it was archived shows its new `judge/`
  files as `added`; the author then moves the old list and tar aside and archives again by hand.
- **Check.** `make raw-check` names every file that is `missing`, `changed` or `added`. `.DS_Store` is the only
  ignored name.
- **Restore.** `make raw-restore RUN_ID=<id>` on a clean checkout. It refuses if `raw/` or `judge/` exists, and refuses
  a tar member that is not a regular file under those two folders. It extracts, then checks against the list.
- **Figures.** `make figures` checks every run first and draws nothing from a run whose `raw/` is missing or changed.
  `figures/` is gitignored and emptied before each run. `make figures-clean-check` is the proof: a clean copy of the
  repository, plus the archive, draws figures with the same sha256 (the last Phase 5 exit criterion).
- **The private backup.** The author keeps a backup of `RAW_ARCHIVE_DIR` on their own storage, never on the public
  remote. The tar is the only copy of a run's text besides the run folder. The hash list proves a loss; it cannot
  repair one.

- **Rationale.**
  - **ADR-005 removed git's proof.** With `raw/` untracked, an edit to a finished run left no trace. A tracked hash
    list gives the same proof: any change shows as `changed`, `missing` or `added`.
  - **Figures must regenerate from `raw/` on a clean checkout** (`CLAUDE.md`). Now that means the checkout plus the
    archive, and `make figures-clean-check` tests exactly that.
  - **One tar per run** is one file to copy and one file to back up. It is written to a temp name, read back and
    compared with the list before the list is written, so a half-written tar cannot be blessed.
- **Alternatives.**
  - **A private second git repository, or git-lfs, for `raw/`.** Rejected: it is one more repository to keep in step
    with this one, and the tracked hash list gives the same proof that `raw/` is unchanged without it.
- **Consequences.**
  - **One limit.** The cost run `2026-11-01T21-17-56_cfg4_judgecost` was archived on 2026-11-12, eleven days after it
    ran. Its list proves `raw/` unchanged from 2026-11-12, not from 2026-11-01. What could be checked before the list
    was written was checked: the 519 answer files hash to their names, all 519 distinct `answer_sha256` of
    `requests.jsonl` have their file, and its 622 lines are the manifest's `records.count`. Every later run is
    archived right after it finishes.
  - **What the figures read.** The tracked `ablation/scores.json` and `floor.json`. They are not rebuilt on a clean
    copy, because that also needs the reference set and the trail's private sheets, which are gitignored. Both files
    record `sheet_sha256` and `labels_sha256`.
  - **One pinned dependency.** `matplotlib==3.10.8` (`experiments/requirements.txt`), because the same bytes depend
    on it. `make figures` refuses any other version before it draws. It takes about 88 MB of memory (87,752,704
    bytes, measured in step 6.4), and only while it runs, never in a measured run.
  - **Both figures stay `citable: no`**, as their source is (F10 from `scores.json`, F16 from `floor.json`).
  - **Built:** `raw_archive.py`, `make_figures.py`, `figures_clean_check.sh`; `make raw-archive`, `raw-check`,
    `raw-restore`, `figures-clean-check`; `interfaces.md` §I, v0.35.
- **Invalidates:** none — the cost run gets one new tracked file, `archive.sha256`. Its `raw/`, `judge/`,
  `ablation/` and `manifest.yaml` are read and not changed (done condition 8 of the trail compares their hashes).

### ADR-028 — The policy document of a POLICY namespace is a vote over the retrieved chunks, not the document of the rank-1 chunk
**Decided (method)** · 2026-11-13 · the author · *amends ADR-024's rank-1 rule; super-plan.md item 6.0a; `gateway/internal/reuse/lane.go` (`policyDocByVote`, `Namespace`); `contracts/interfaces.md` §D (v0.37); trail `docs/work/2026-11-13-tier2-scope-by-evidence/`*

For a POLICY request, and for the policy part of a MIXED request, the policy document is the one with the **most
retrieved chunks**. On a tie, it is the document whose first chunk ranks better. ADR-024 took the document of the
first policy chunk. The format stays as ADR-024 and ADR-016 set it: `{policy_doc}@{product_id}` and
`{product_id}|{policy_doc}`. The read path and the write path call the same function, so a request and the entry it
may reuse get the same namespace. The vote runs in both arms of the scope trial (ADR-030). **Built** in the trail
named above (`interfaces.md` v0.37).

- **Rationale.**
  - **One chunk should not decide the namespace.** With rank-1, a single stray chunk at the top sends the request to
    another policy document, although most of the retrieved policy chunks point to one document. The vote reads all of
    them. This is reasoning. The offline check below is the only measurement behind it.
  - **A wrong document costs more once entries can be shared.** A shared entry (ADR-030) lives in the policy document
    alone, so a wrong document puts its answer in front of every product of the category.
  - **It changes no stored text and no answer.** Only the key changes. With one chunk per document, the vote and
    rank-1 pick the same document, so `TestNamespaceUsesRankNotSetMembership` passes unchanged.
- **Alternatives.**
  - **Keep rank-1.** Rejected for the reasons above.
  - **Choose the lane from scores** (design B). Not part of this decision. It is outside item 6.0a.
- **Consequences.**
  - **Pinned by tests** (`reuse/vote_test.go`): a 2–1 vote against rank-1, a tie in both directions, stability, and
    MIXED's policy part. SPEC namespaces are unchanged.
  - **The check** is done condition 5 of the trail: `go run ./cmd/gateprobe -routing` on the cost run's logged
    retrievals (offline, no model) must print vote-correct at least as high as top-chunk-correct for policy-gold
    questions. The number is written in the trail's plan, step 6.5.
  - **Entries written under the rank-1 document may sit in another namespace.** Every trial run starts from
    `make cache-reset`, so none is read.
  - **Unchanged:** the lane rule and its band (ADR-016), the support gate, τ, τ_s, `top_k`, retrieval and the
    dependency map.
- **Invalidates:** no citable run. The cost run `2026-11-01T21-17-56_cfg4_judgecost` (citable: no) ran the rank-1 rule
  and is read as "before ADR-028", as it is already read as "before ADR-024".

### ADR-029 — The generator prompt is short and direct, the model writes `NO_ANSWER` when the facts do not answer, and the service replaces it with one fixed sentence that is never cached
**Decided (frozen)** · 2026-11-13 · the author · *amends ADR-023's prompt coupling; super-plan.md item 6.0a; `rag/src/rag/generate.py`, `server.py`; `contracts/rag/v1/rag.proto` (`AnswerChunk.no_answer`); `experiments/judge/reference-prompt-v1.txt`; `experiments/scripts/judge_references.py`, `judge.py`; `contracts/interfaces.md` §B and §I (v0.37); trail `docs/work/2026-11-13-tier2-scope-by-evidence/`*

Three changes, one decision.

- **The prompt has two parts.** A system text and a user template (`"Facts:\n{context}\n\nQuestion: {query}\nAnswer:"`).
  The system text is P1 of the trail's design §3.3 B, word for word in `generate._SYSTEM_PROMPT`: one or two short
  sentences, start with the answer, never mention the facts, the context, a document or the source, no greeting, do not
  repeat the product's name, use the exact numbers and terms, and reply with exactly `NO_ANSWER` when the facts do not
  answer the question. The Ollama request body gains a sixth field, `system`. The served prompt's hash is
  `generate.prompt_sha256()`, the sha256 of the system text, a `\x00` byte and the template. It is pinned by
  `rag/tests/test_generate_prompt.py` and recorded in each run's manifest.
- **The sentinel never reaches a customer.** `finalize(text)` replaces the whole text with *"Sorry, I don't have that
  detail for this product. Please check the product page or contact our support team."* and sets `no_answer` when
  `\bno[ _]?answer\b` matches, in any case. It fails closed: an answer that only mentions the words is also replaced.
- **The gateway never stores a fallback.** A flagged answer is served and written nowhere: no Tier-1 key, no Tier-2
  record, no `dep:*` or `entry:*` member, no LRU touch or trim. The return comes before the epoch check. The record says
  `no_answer: true`. It is a MISS and never a hit, and the judge judges the fallback like any answer.

**P2 is the only fallback prompt.** If the probe of the trail (done condition 4) fails with P1, P2 is P1 followed by one
more example (design §3.3 B), used once. If P2 fails too, the work stops and the author decides. No third prompt is
tried.

- **Rationale.**
  - **A policy answer that names the product cannot be shared** (ADR-030). ADR-024 rejected a prompt change, option (a),
    because the reference writer used the served prompt (ADR-023, hash `3e224f45…`). Decoupling the writer removes that
    objection.
  - **The meta-words add nothing for a shopper.** "Based on the context" and "according to the provided text" say
    nothing about the product or the policy.
  - **A fixed sentence can be recognised and never cached.** A free refusal cannot be told from an answer. And "no
    detail" cached for one question would be served to a later question that does have an answer.
  - **The probe is the gate.** Done condition 4 (`make prompt-probe`, a seeded sample of 120 validation queries, both
    prompts in one run, `citable: no`): the share of answers with a meta-phrase (`context`, `provided`, `based on`,
    `according to`) is at most half the old prompt's, and the `NO_ANSWER` share on `answerable: true` questions is at most
    the old prompt's "don't know" share plus 3 points.
- **Alternatives.**
  - **Keep ADR-023's coupling and write the references again with the new prompt.** Rejected: it redoes the references
    and puts ADR-026's judge-error figures in doubt.
  - **Keep the old prompt.** Rejected: policy answers keep the product's name, so the scope test (ADR-030) would share
    few of them. How many the new prompt makes neutral is not measured. The trial's `write_scope` counts will show it.
  - **A different served generator.** Out of scope. The model, `num_ctx` and `think: false` do not change.
- **Consequences.**
  - **The reference writer keeps the old text.** `experiments/judge/reference-prompt-v1.txt` holds the old template
    verbatim (sha256 `3e224f45…`, equal to `prompt_sha256` in `reference-writer-v1.json`). `judge_references.py` builds
    the writer's prompt from that file and refuses a file whose hash differs. The references (Entry 4) and ADR-026's
    floor stay valid.
  - **ADR-023 is amended in one place.** The writer no longer "uses the served prompt". It uses its own pinned prompt,
    which is the old served one. Its model, digest and options are unchanged.
  - **`judge.py` stops comparing the run's generator prompt with the reference set's.** It records both hashes in
    `summary.json` and still requires the writer's prompt hash to match `reference-writer-v1.json`.
  - **Three existing tests changed, with the human's approval on 2026-11-13** (design §4): `test_server_cancel.py`
    (the pin moves to `prompt_sha256()`, and the body test gains `system`), `test_judge.py` (the refusal moves to the
    writer's prompt) and `test_judge_references.py` (the writer's prompt comes from the pinned file).
  - **A new outcome.** The fallback is counted and is never a hit. `make judge-sanity` with
    `experiments/judge/sanity-fallback.jsonl` shows the judge calls it correct for an unanswerable question and incorrect
    for an answerable one (done condition 15).
  - **The miss path reads differently.** A MISS answer now comes from the new prompt, so M20 describes the new generator.
    The cost run's answers came from the old one.
  - **New frozen values:** the system text, the user template, the sentinel pattern, the fallback sentence. **Changed:**
    the served prompt (sha256 `3e224f45…`), ADR-023's coupling. **Unchanged:** the served generator, the judge and its
    prompt, the references, τ_s.
- **Invalidates:** no citable run. The cost run `2026-11-01T21-17-56_cfg4_judgecost` (citable: no) no longer describes the
  served generator, and is read as "before ADR-029". It stays the basis of item 5.2's labels.

### ADR-030 — A POLICY answer that names nothing of its product is stored once, under its policy document, and shared by the category: the scope arm
**Decided (method)** · 2026-11-13 · the author · *amends ADR-024's POLICY namespace and ADR-025's mechanism; super-plan.md item 6.0a; `gateway/internal/reuse/scope.go`, `cache/docmeta.go`, `cache/tier2.go`, `httpapi/cascade.go`, `handler.go`, `cmd/gateway/main.go`; `rag/src/rag/docmeta.py`; `experiments/scripts/replay.py`, `scope_calibrate.py`, `scope_trial.py`; `contracts/scope/cases.json`; `contracts/interfaces.md` §C, §D, §H, §I (v0.37); trail `docs/work/2026-11-13-tier2-scope-by-evidence/`*

The served rule stays `sim ≥ τ ∧ namespace`. What changes is where an answer may be served. A POLICY answer that names
nothing of its product is true for every product that routes to the same policy document, so it is stored once for all
of them. The change is an on/off arm, **`SCOPE_ARM=off|on`, default `off`**, written on every record. **Built** in the
trail named above.

- **Document metadata** (`make docmeta`, `docmeta:{doc_id}`, embedding model only). `category` for all 164 documents.
  For the 152 products also `title_vec` (the title, embedded with the `search_document:` prefix) and `bound_words`. A
  **product-bound word** is a token of the product's title and spec values that is in no policy document of its
  category and occurs in at most **10 %** of products (the cut, pinned, never swept). A token is lowercase text split on
  `[^a-z0-9]+`, length 2 or more. The tokenizer is written once in `contracts/scope/cases.json` and tested in Go and in
  Python.
- **Write, on a miss** (`reuse.DecideScope`). The entry is **shared** only when the lane is POLICY, the arm is on, the
  product has a title vector, the product and the policy document have the same non-empty category, and no token of the
  *answer* is a bound word. A shared entry has `scope: shared`, the namespace `{policy_doc}` and the key
  `normalise(v − (v·t)·t)`, where `v` is the question vector and `t` the unit title vector of the request's product.
  Every other answer is written as ADR-024 says (`scope: product`). With the arm off, every write is the ADR-024 form.
- **Read, for a POLICY request with the arm on.** It searches the product namespace with the raw vector and judges the
  candidate against τ. **The product-scope match is served first.** Only if that does not serve, and the category guard
  holds, it searches `{policy_doc}` with the projected vector and judges the candidate against **τ_P**. Each candidate
  meets its own threshold (`NamespaceDecision.Tau`). SPEC and MIXED requests, and every request with the arm off, take
  one search.
- **τ_P is set by a rule fixed before any replay, with no verdicts.** On the stored validation question vectors, take
  the policy pairs with *another question on the same policy document*. τ_P is the smallest projected cosine at which the
  share of those pairs that pass is not above the share that passes raw cosine at τ = 0.85 (equal specificity).
  `make scope-calibrate` applies it, and `gateprobe -embedcheck` first shows that a stored vector equals the gateway's own
  embedding of the same question (cosine at least 0.9999). The value and its date go in the trail's design §4 and as
  Entry 8 of `preregistration.md`, before the first replay. τ_P is **never swept**.
- **The adoption rule, fixed now, before any replay.** The arm becomes the served default only if both hold on the two
  validation replays: (1) POLICY-lane hits judged correct rise by **at least 20** (arm on minus arm off); (2) with the
  arm on, the judged-wrong share of POLICY-lane hits is **at most** the judged-wrong share of POLICY-lane misses in the
  same run **plus 5 points**. Otherwise the default stays `off` and the arm is reported as a measured result. Either way,
  the decision is an ADR (ADR-031).
- **The trial.** Two validation replays, arm off and arm on: the same seed and order, a cold cache (`make cache-reset`),
  support gate off, MIXED off, τ = 0.85, `CACHE_CAPACITY=156` as the cost run had. Each is judged by `judge-v1`. Green
  pressure is preferred, yellow is allowed and recorded, red stops the run. Both are `citable: no`.
- **ADR-025's mechanism moves.** ADR-025 planned a workload rebuild for the 16 validation queries with no `product_id`.
  A rebuild rewrites `data/workload-manifest.json` and fails `make corpus-verify`. Instead `replay.py` drops those
  queries before it orders the rest and prints `skipped_no_product_id`. Validation replays send 606 queries and report
  16 skipped. The decision (drop them) is unchanged. The frozen `v1` workload files, the manifest and
  `data/v1-freeze.json` are untouched. The test split has none.

- **Rationale.**
  - **ADR-024 gave up all cross-product reuse in the POLICY lane.** In the cost run it removed 2 correct and 4 wrong
    hits, and ADR-024 warned that with real traffic, where many products share one policy, the cost would be larger. The
    arm asks whether the right hits can come back without the wrong ones.
  - **The answer decides, not the question.** The scope test reads the words of the answer, once per miss. The
    projection uses the title vector that `product_id` names. No classifier, no learned model and nothing on the hit path
    but one dot product. So no cut scope comes back.
  - **The alternative it beat** is a hit-time word check (ADR-024 option (d)). It runs on every hit and can only block.
    The write-time test runs once per miss and widens reuse. A failing answer loses nothing: it is stored per product, as
    today.
  - **Product-first** because an entry written for this very product is the narrowest scope that fits.
- **Alternatives.**
  - **Option (d) at hit time.** Not taken, as above.
  - **The workload rebuild of ADR-025.** Rejected, as above.
  - **Adopt the arm now.** Rejected. Whether a shared answer is right for another product is known only after the trial.
- **Consequences.**
  - **Wrong hits come in groups.** One wrong shared answer is served to every product of the category. Intervals are also
    computed by cluster (a cluster is wrong when any of its hits is wrong), and hits are reported per `scope_arm` and per
    scope.
  - **Over-invalidation.** A shared entry depends on every chunk it was generated over, so an edit to the writer
    product's own chunk also purges it. Item 6.5 counts it. Invalidation stays blind.
  - **Tier 1.** Each shared hit is promoted under the requesting product's own key, and every such key is in
    `lru:t1keys:{entry_id}`, so one purge removes them all (a `make test-go` test shows it).
  - **Unknowns.** (1) Whether a shared answer is judged right for another product. (2) Whether the new prompt (ADR-029)
    makes about three quarters of policy answers neutral. (3) The electronics policies cover TVs and headphones in one
    text, so a neutral answer can still be wrong for another product type; the wrong hits per cluster will show it, and it
    is reported in RQ2a. (4) Shared entries take fewer slots at 0.25 × K, so the arm may also gain from eviction. The
    trial cannot separate the two.
  - **The records.** Seven new keys on every record, none with `omitempty`: `scope_arm`, `query_lane`, `hit_scope`,
    `write_scope`, `no_answer`, `shared_similarity`, `shared_refusal_cause`. `run_manifest.py` reads `scope_arm` from the
    records and from the gateway's start-up line and refuses a pair that disagrees (ADR-010).
  - **Memory.** Document metadata is about 0.5 MB, in Redis and in the gateway.
  - **New frozen values:** the cut 0.10, τ_P (by the rule above) and `SCOPE_ARM`. **Changed:** ADR-024's namespace gains
    a shared form; ADR-025's mechanism. **Unchanged:** τ 0.85, τ_s 0.6, `top_k` 5, chunking, the embedder, the generator
    model, `RETRIEVAL_VERSION`, ADR-016's band.
  - **The default.** `off` until ADR-031 decides. If ADR-031 says `ADOPT`, it changes the default to `on` and this entry
    is updated to say so.
- **Invalidates:** no citable run. The cost run `2026-11-01T21-17-56_cfg4_judgecost` (citable: no) ran the single POLICY
  namespace and the old generator and is read as "before ADR-030". ADR-025's "must be done before the next replay of
  validation" is closed by the exclusion at replay.

### ADR-031 — The scope arm stays `off`: the trial did not meet the adoption rule of ADR-030
**Decided (method)** · 2026-11-14 · the verdict of the rule the author fixed in ADR-030 on 2026-11-13, before any replay; drafted for the author's review · *ADR-030's adoption rule and default; super-plan.md item 6.0a; `experiments/scripts/scope_trial.py`; trail `docs/work/2026-11-13-tier2-scope-by-evidence/` (`evidence/scope-trial.txt`, `evidence/scope-trial.json`)*

`make scope-trial` printed **`verdict: KEEP OFF`** for the two validation replays. So the served default of
`SCOPE_ARM` stays **`off`**, nothing in `gateway/cmd/gateway/main.go` changes, and the arm is reported as a measured
result (ADR-030).

- **The runs.** Arm off: `2026-11-14T01-43-29_cfg4_scope-off`. Arm on: `2026-11-14T02-18-25_cfg4_scope-on`. Both:
  validation, 606 sent and 16 skipped, the same seed and order, cold cache (`make cache-reset`), support gate off, MIXED
  off, τ 0.85, `CACHE_CAPACITY=156`; the arm on has τ_P 0.8329 (Entry 8). Both pass `make run-manifest-check` with
  `admissible: true`, and both are judged by `judge-v1` (606 verdicts each, 0 UNPARSED). Both are `citable: no`.
  Pressure: arm off, 1 at all 20 samples; arm on, 2 (yellow) at the first 3 samples and 1 at the other 17; the judge
  passes read 1 throughout; never 4. The two earlier folders of 2026-11-14 are not in these numbers: `…T01-11-00…` is an
  empty start, `…T01-11-46…` was written `admissible: false` because rule 6 could not hold (design §4, found at step 6.8).
- **The table, as `scope_trial.py` printed it** (Wilson 95 %, over requests and over clusters):

  | lane | arm | requests | hits | correct | wrong | wrong / hits | Wilson (requests) | clusters | wrong clusters | Wilson (clusters) |
  | :--- | :--- | ---: | ---: | ---: | ---: | ---: | :--- | ---: | ---: | :--- |
  | POLICY | off | 170 | 8 | 1 | 7 | 0.875 | [0.529, 0.978] | 8 | 7 | [0.529, 0.978] |
  | POLICY | on | 170 | 15 | 9 | 6 | 0.400 | [0.198, 0.643] | 6 | 5 | [0.436, 0.970] |
  | SPEC | off | 436 | 172 | 108 | 64 | 0.372 | [0.303, 0.446] | 117 | 48 | [0.325, 0.501] |
  | SPEC | on | 436 | 168 | 105 | 63 | 0.375 | [0.305, 0.450] | 112 | 46 | [0.324, 0.503] |

- **The rule.**
  - Rule 1: POLICY hits judged correct, on minus off, is 9 − 1 = **8**; it needs at least 20. **FAIL.**
  - Rule 2: with the arm on, the judged-wrong share of POLICY hits is 0.400 (6 of 15); the share of POLICY misses is 0.419
    (65 of 155); 0.419 + 0.05 = 0.469. **Pass.**
  - Verdict: **`KEEP OFF`**.
- **Other counts the script printed.** POLICY hits by scope, arm on: 14 `shared`, 1 `product` (arm off: 8 `product`).
  POLICY writes, arm on: 97 `shared`, 48 `product` (arm off: 152 `product`). POLICY `no_answer` answers: 10 in each run.
  POLICY misses judged wrong: 71 of 162 (0.438) arm off, 65 of 155 (0.419) arm on.
- **What the two runs cannot show.** There is one replay per arm, so the difference of 8 has no repeat. The arm-off
  replay that was written inadmissible (`…T01-11-46…`, same seed, order and configuration, not judged) had 176 Tier-2
  hits; the arm-off rerun above has 180.
- **Alternatives.** Adopt the arm anyway: not allowed by the rule, which was fixed before any replay (ADR-030). Change the
  rule or τ_P after seeing the result: not done; a threshold is never tuned to make a headline work.
- **Consequences.**
  - `SCOPE_ARM` stays `off` by default, and the default test in `cmd/gateway` is unchanged. ADR-030's line "The default.
    `off` until ADR-031 decides" is now settled as `off`; ADR-030 itself needs no other change.
  - The arm stays in the code and on every record (`scope_arm`), so the trial can be repeated with a different seed.
  - Whether to repeat, extend or drop the arm is left to the author; this entry does not decide it.
- **Invalidates:** no citable run. Both trial runs are `citable: no` and nothing recorded changes.

### ADR-032 — The headline false-hit rate counts the error the cache adds (form a′)
**Decided (method)** · 2026-11-14 · the author, by approving the design of the trail below; written 2026-11-15 · *super-plan.md item 6.1; metrics.md M08 (`counting-v2`); ADR-026; preregistration.md Entry 9; trail `docs/work/2026-11-14-sweep-preregistration/`; the 12 Nov report `docs/learning/tier2-recommendation-for-optimization.md` §1.6*

The headline false-hit rate of Headline B counts only the wrong answers the cache adds: a hit judged `INCORRECT` whose
entry's MISS was judged `CORRECT`, whatever R7 layer the hit has. This is form a′ of the 12 Nov report. Absolute M08
(ADR-026's judged and corrected rate) is not removed: it is printed beside the headline every time. δ = 5 % and the
correction method stay.

- **Definition.** Over the judged hits of a point (`cache` `TIER1_HIT` or `TIER2_HIT`, verdict `CORRECT` or
  `INCORRECT`):
  - `n` is their count.
  - `E` is the hits whose entry's MISS was judged `CORRECT`, or `UNPARSED`. An `UNPARSED` MISS counts as right, which is
    conservative.
  - `k′` is the hits in `E` judged `INCORRECT`, whatever R7 layer they have.
  - The judged a′ is `k′ / n`.
  - The entry's MISS is found through the judge record's `entry_miss_request_id`, never through `entry_id`. So a Tier-1
    hit is charged to the entry it copies, and a hit whose `entry_id` a later MISS rewrote is charged to the entry it
    was served from.
- **Correction.** ADR-026's method applied inside `E`: `noise_floor.corrected_rate(k′, |E|, floor.hits)`, then scaled by
  `|E| / n`, and the interval scaled the same way. The result is a share of all judged hits. Two golden values:
  - `k′` 18, `|E|` 74, `n` 88 gives **0.1507** (0.1792 × 74/88). These are the 12 Nov report's counts in its "ADR-024
    view", which drops the cost run's 6 cross-product hits.
  - `k′` 22, `|E|` 80, `n` 94 gives **0.1971** (0.2316 × 80/94). This is the cost run as recorded; the report's own
    as-run count is also 22 of 94.

  Both are `citable: no`. ADR-026's two rules ("holds δ", "certified") apply to this number; item 6.1-b chooses which
  one the selection objective reads.
- **Printed beside it, every time:** absolute M08 (judged and corrected), the layer counts, `UNPARSED`, M20 and `|E|`.
- **Cross-check b.** The paired difference against configuration 1, by `qa_id`: `mean([hit wrong] − [config-1 answer
  wrong])`, with the discordant counts and Newcombe's paired interval (method 10). It needs a configuration-1 run, so
  item 6.2 prints it. Item 6.1 builds the code and its test only.
- **Not taken: c, pipeline equivalence.** Its noise floor is unknown, and it would reopen ADR-022, ADR-023, ADR-026 and
  the item 5.2 labels.
- **Rationale.** The thesis claims a reuse rule. The generator is frozen and is not the contribution (the author,
  2026-11-12). Absolute M08 mixes three errors: the generator's, the judge's and the rule's, and only the third belongs
  to the claim. The reason is stated without any arm: it does not depend on which arm wins.
- **Alternatives.**
  - **(a) The plain layer form, `reuse` ÷ judged hits.** Not taken. R7's order files some hits the cache added under
    `retrieval`, so this form leaves them out and flatters the rule. On the cost run it gives 16 of 94 where a′ gives 22
    of 94: the 6 `retrieval`-layer hits are the difference.
  - **(b) The paired form as the headline.** Not taken. It is a difference of two noisy rates, about ±10 points wide at
    these sizes (report §1.6), and it can be negative. It stays as the cross-check above.
  - **(c)** Not taken, as above.
- **Consequences.**
  - `metrics.md` moves to `counting-v2` (2026-11-15), as its own version rule asks: M08 names a′ as the headline.
    Numbers counted before stay `counting-v1` and stay readable as such.
  - A wrong entry that the judge passed (miss rate `MI`) moves an inherited error into `reuse`. This pushes a′ up, so it
    errs on the conservative side.
  - The floor (`FA` 7/52, `MI` 7/27) was measured on all hits, not on `E`. Applying it inside `E` assumes the same
    rates there. This is an assumption, as ADR-026's was.
  - **New frozen values:** the headline metric and its definition, `E` as the base of the correction, and the
    `|E| / n` scaling. **Unchanged:** δ, the correction formula and its interval method, `judge-v1`, the references,
    `τ_s`, the generator.
  - **Built:** `experiments/scripts/point_metrics.py` and its tests. Entry 9 of `preregistration.md` holds its sha256.
- **Invalidates:** ADR-026's "every wrong hit counts" as **the headline**, and the same words in `metrics.md` M08. M08
  stays, beside the headline. No M08 rate and no frontier point has been reported against δ, so nothing published
  changes. The cost run `2026-11-01T21-17-56_cfg4_judgecost` (citable: no) is read, not changed.

### ADR-033 — The support gate is an arm that validation chooses (H1)
**Decided (method)** · 2026-11-14 · the author, by approving the design of the trail below; written 2026-11-15 · *super-plan.md items 6.1, 6.2; ADR-009, ADR-010, ADR-016; preregistration.md Entries 10, 11 and 14; trail `docs/work/2026-11-14-sweep-preregistration/`; the 12 Nov report `docs/learning/tier2-recommendation-for-optimization.md`, H1*

The support gate is no longer "the served arm" (amends ADR-009). Configuration 4 keeps ADR-016's three arms and runs all
three at every τ: (gate off, MIXED off), (gate on, MIXED off), (gate on, MIXED on). Validation then chooses between
them by the written objective (Entry 11 of `preregistration.md`). `τ_s` stays 0.6 and is never swept. No code changes:
the gate and `SUPPORT_GATE` stay as ADR-010 made them.

- **H1's rule, word for word from the 12 Nov report, read on a′ and on absolute M08.** It compares (gate off, MIXED
  off) with (gate on, MIXED off) at each τ. The two metrics are read together so that gate off cannot win only because
  a′ leaves wrong entries out.
  - **Adopt gate off** if it has ≥ 1.5× the hits at every τ, and at a majority of τ values its judged rate is within 5
    points of gate on, on each of the two metrics.
  - **Keep the gate** if gate on is lower by more than 10 points on either metric at a majority of τ values.
  - **Otherwise**, or if the metrics disagree: both arms stay candidates for the objective.
  - "Within 5 points" is read as the report's claim reads it: gate off's rate is not higher than gate on's by more than
    5 points.
- **What the objective may choose, by verdict.** Adopt: (gate off, MIXED off) only. Keep: the two gate-on arms.
  Otherwise: all three.
- **Configuration 5** is configuration 4's chosen arm plus invalidation. This amends ADR-016's "Configuration 5 runs
  with the gate on and MIXED on". At `mutation: off` it has the same served path as that arm, so it is not swept
  separately: its `mutation: off` row is that point. Item 6.0's tests decide whether the two paths are truly the same.
  If they are not, configuration 5 is swept as its own cell.
- **Rationale.** The evidence for H1 is from one run and from labels, not verdicts. With product-scoped retrieval the
  new evidence and the entry's evidence were the same chunk set in 103 of 105 same-product refusals of the cost run
  (`citable: no`), so the gate reads only the stored answer's wording. It refused right and wrong reuses at the same
  rate (pass rates 45 % and 35 %; report §1.4), and gate off had about twice the hits at every τ (report §1.5). That is
  enough reason to run both arms. It is not enough to drop the gate: a refused candidate was never served or judged.
  The rule is written before any sweep point runs, so the arm is chosen by data and not tuned to the headline.
- **Alternatives.**
  - **Keep ADR-009's served gate as the only arm.** Not taken: the gate the evidence puts in doubt would never be
    measured against its absence.
  - **Serve gate off now.** Not taken: the evidence is labels. The look called 2b (item 6.1, `citable: no`) and the
    sweep itself give verdicts.
- **Consequences.**
  - Configuration 4 runs three arms at every τ, as ADR-016 already said. Entry 10 holds the run count.
  - Configuration 3 does not change.
  - The four-conjunct reuse formula in `CLAUDE.md` has been out of date since ADR-019 (θ). This entry makes it more
    so, because the gate is now an arm and not a conjunct of the served rule. It is the author's to edit and is not
    edited here.
  - **New frozen values:** H1's rule, and the arms the objective may choose by verdict. **Unchanged:** `τ_s` 0.6, the
    gate's code, ADR-016's band and its three arms.
- **Invalidates:** ADR-009's "the gate is served", and ADR-016's sentence "Configuration 5 runs with the gate on and
  MIXED on". No run: no result depended on either sentence. The cost run (gate on) and the three runs of 2026-11-14
  (gate off) are `citable: no` and are read, not changed.

### ADR-034 — Configuration 3 gets a second arm, 3′
**Decided (method)** · 2026-11-14 · the author, by approving the design of the trail below; written 2026-11-15 · *super-plan.md items 6.0, 6.1, 6.2; ADR-019, ADR-024, ADR-025, ADR-028; preregistration.md Entry 11; `Final_Proposal.md` §9.5; trail `docs/work/2026-11-14-sweep-preregistration/`*

Configuration 3 (similarity alone, ADR-019) is joined by an arm 3′: similarity within the product. There are still five
configurations. 3′ is an arm of configuration 3, as the gate and MIXED are arms of configuration 4.

- **The two arms.**
  - **3** stays as ADR-019 made it: the nearest Tier-2 entry overall, and τ.
  - **3′** is the nearest Tier-2 entry with the same `product_id`, and τ. There is no policy-document partition and no
    gate.
  - **3′ is not configuration 4's (gate off, MIXED off) arm.** That arm also splits POLICY entries by policy document
    (ADR-024, ADR-028), and 3′ does not.
- **The ladder.** 3 → 3′ → 4 (gate off, MIXED off). The first step adds product scoping, which mostly removes
  B-cross errors. The second adds the policy-document partition, which mostly acts on B-within errors. Phase 6's exit
  asks for the gain to be split this way.
- **Headline B stays against 3,** as `Final_Proposal.md` §9.5 pre-registered. 3′ is reported beside it, every time. If 4
  beats 3 and does not beat 3′, the thesis says the gain is product scoping alone.
- **4 against 3′ is read by slice** (Entry 11 of `preregistration.md`). A SPEC namespace is the product itself, as in
  3′. So the policy-document partition can only act on POLICY questions. Read on the whole workload, the 431 of 606
  validation requests that are SPEC would dilute it into a null that says nothing about the partition. The slices come
  from the workload (gold `doc_ids`, `stratum`, `probe_kind`), never from a configuration's own lane, so every
  configuration is sliced the same way.
- **Item 6.0 builds the 3′ path and its record label.** Item 6.1 builds nothing of it.
- **Rationale.** Every request carries a `product_id` (ADR-025), so "similarity within the product" is the baseline a
  reviewer will ask for. Against configuration 3 alone, a gain could come from scoping by product, which any cache can
  do, and not from the rule.
- **Alternatives.**
  - **Use 4 (gate off, MIXED off) as the second baseline.** Not taken: it differs from 3′ by the policy-document
    partition, so it cannot say what the partition adds.
  - **Compare 4 with 3′ on the whole workload.** Not taken, for the dilution above.
- **Consequences.**
  - The sweep has one more cell. Entry 10 holds the run count.
  - Headline B's wording against 3 does not change.
  - **New frozen values:** the baseline set (3 and 3′), the slices and the slice rule.
- **Invalidates:** none — no run. Nothing recorded used 3′ or sliced by workload.

### ADR-035 — `v2` is the study corpus: nine departments, 25 policy documents, 2,759 queries, frozen with three floors missed and accepted
**Decided (data)** · 2026-11-16 · the author, by approving the design of the trail below (2026-11-15) and at two points in the build (2026-11-15, 2026-11-16); written for the author's review · *amends ADR-002, ADR-011, ADR-012 and ADR-013 for `v2`; applies ADR-014 and ADR-015; super-plan.md item 6.0b; `data-card.md` (the `v2` section); `contracts/interfaces.md` §I (v0.38); `data/v2-freeze.json`; `experiments/scripts/dataset_profile.py`; trail `docs/work/2026-11-15-corpus-v2/`*

`v2` is the corpus and workload of every later run. It holds `v1`'s 152 products and 12 policy documents byte for byte,
and `v1`'s 1,274 queries with their split and fields (16 of them gain a product, R10 (v2)). It adds five departments, 13
policy documents and 1,485 queries: **9 departments, 277 products, 25 policy documents, 997 chunks and 2,759 queries**
(validation 1,385, test 1,374). `v1` and its six runs stay as they are. The embedder, chunking (256 / 40), retrieval
(FLAT, COSINE, 768, `top_k` 5), the reference writer, the judge and δ are `v1`'s.

- **The freeze record** is `data/v2-freeze.json` (frozen 2026-11-16 at commit `8cc631b`, tree clean).
  - Snapshot digest `2d4cfd604a14ab89e347b8a9510874a546bbe1dde22dfe72f13991316e6fdbf0`, over 305 files (the 302 corpus
    files and the three workload files).
  - Chunk digest `1f57f6485f79c52888d662ead94119ba5f36c307e4f1d84485be9c5a1c17b12b` (997 chunks). Stored-vector digest
    `369b7a29f60925630f7302e1ff30db12e21422b080407e5d92b2abb27f261b91`.
  - Workload manifest sha256 `247c4d033933c3c89ac2ffdf69239560d84d6e680e68d83bf199c499d8ba8b71`. Probe-flags sha256
    `f9fc195e156831c2b3878f04d7d5dc5e47d8daa592bc62ba9cdd98f58c6612f7`.
  - `K` and the capacity `round(0.25 × K)`: whole file 2,759 and 690 (a gate figure, not a run file); **validation 1,385
    and 346; test 1,374 and 344**.
- **Who decided what.** The author: nine departments (2026-11-15); the unit merge and the three accepted shortfalls
  (2026-11-16). The main session, under the author's delegation of 2026-11-15: the two changed numbers of condition 5,
  R10's pair rule, the writer check on reused references, the three drops of the read of 60 and the probe-flag tools.
  Each is in `design.md` §4 for the author's review.
- **The five new departments:** cameras (`slr_camera_lenses`, `sports_&_action_video_cameras`), mattresses (`mattresses`,
  `bed_frames`), gaming (`consoles`, `games`), tablets (`tablets`) and monitors (`monitors`, `video_projectors`).
  - The nine leaf files are pinned by size and sha256 in `build_pqa.V2_NEW_LEAVES` and listed in `data-card.md`.
  - The quota is 25 a department, ranked by `sha256("v2-item-6.0b:" + asin)`: 13 from the first leaf and 12 from the
    second, 25 from the one leaf of tablets. No new leaf was short, so no fallback was used.
  - The four `v1` departments keep their 38 products each, drawn as before (seed `v1-item-3.2:`; TVs 13 and headphones 25
    by fallback step 1). `pqa-manifest-v2.json` is `117e9045…` and `pqa-selection-v2.json` is `a83c1726…`.
- **How the five were chosen.** Nine candidates were listed in a fixed order before any probe (design §3.3). Each had to
  pass ADR-011's eligibility rule unchanged (at least 25 eligible products), and then have a primary source for both its
  return term and its warranty term.
  - `printers` failed the first test (18 eligible). `wearables`, `apparel` and `home-security` passed it and failed the
    second: their makers publish no warranty page.
  - The candidates ran out with five departments. The author accepted nine departments, not the ten planned at the
    opening (2026-11-15). Nothing was relaxed to reach ten.
- **Breadth, as it is.** Seven of the nine departments are consumer electronics (all but furniture and mattresses), and
  four of them (cameras, gaming, tablets, monitors) share one return term, 15 days (Best Buy). The author accepted this on
  2026-11-15: the policy namespace is the policy document, so a shared term makes no cross-department hit, and changing a
  retailer after the terms were seen would choose a source for its number. The `monitors` leaf mixes computer monitors and
  baby monitors (8 and 5 of the 13 drawn), and ADR-011's rule does not see the difference.
- **The policy set: 25 documents.** `v1`'s 12 byte for byte, and 13 new: 5 returns and 8 warranties, 572 to 710 words and
  4 chunks each, written by `v1`'s rules W1–W9 from a term table only (`evidence/terms-v2.md`).
  - Returns: cameras, gaming, tablets and monitors 15 days (Best Buy); mattresses 90 days (Target). Warranties: cameras
    1 year (Vivitar); tablets 1 year (Microsoft); mattresses 10 years (Zoma), gaming 12 months (Nintendo) and monitors
    1 year (Acer), each with a domestic and an international document, the second "not covered".
  - So 7 families are split in all (`v1`'s 4 and the 3 new `region` pairs), and G5 is clean on 25 of 25. No new return
    document is split: Best Buy's 15 % fee is not a `terms` form, and Target's "may be denied" is not a concrete term.
  - One source is weak and flagged, as `v1`'s HP and Sony were: Acer's agreement is a file whose name dates it to 2014,
    and it covers Acer products in general, not monitors by name.
- **R10 (v2) to R13.** `rules-v2.md` is `v1`'s `rules.md` word for word (§1–§10, with `v1`'s own R10), then four rules.
  It was committed at `79fcfe4` (2026-11-15 21:11:55 +07:00, sha256 `25856477…`), before the first sheet (21:12:59) and
  the first import (21:16:50).
  - **R10 (v2):** each of the 16 department-level laptops wordings names one laptops product, by `sha256("v2-R10:" +
    qa_id)`. The two sides of a pair hash the smaller `qa_id`, so they share a product. They are the only `v1` queries
    that change (their `question` and `product_id`).
  - **R11:** a policy cell's wording is a real PQA question when one fits, and Claude writes it only when none does.
  - **R12:** a new department's name swap goes to the same-leaf partner with the best title cosine whose record answers
    with a different value (6 partners tried, 30 pairs a leaf).
  - **R13:** three far paraphrases for each seed (`v1`: one), and two D questions for each eligible new product (`v1`: one
    for every other product).
  - The constants came from a dry count before any label: `R12_PARTNERS` 6, `R12_PAIRS_PER_LEAF` 30,
    `V2_FAR_PARAPHRASES_PER_SEED` 3, `V2_D_PER_PRODUCT` 2, `V2_D_PRODUCT_STRIDE` 1. Two numbers of condition 5 changed
    before any sheet: the total is 2,500–3,300 (nine departments, not ten), and the real-wording share is at least `v1`'s
    57 of 171 (the planned half was never measured; `v1` reached 0.333).
- **The workload.** 2,759 queries: `v1`'s 1,274 and 1,485 new, written by Claude (recorded as `claude-opus-5-5`) in the
  three rounds of ADR-013 (`label` 1,695 tasks, `write` 1,446, `check` 1,761: 4,902 new rows, and the model layer holds
  8,965 with `v1`'s 4,063).
  - Every `v1` query keeps its split, `product_id`, `doc_ids`, `cluster_id`, `stratum` and `pair_of`, and its question
    except the 16 of R10 (v2) (`evidence/v1-fields-diff.txt`). Every `v2` query has a `product_id`.
  - Strata, validation (test): A 828 (831), B-within 212 (221), C 166 (151), D 153 (142), B-cross 26 (29). The floors A
    400, B-within 150, C 100 and D 60 pass in both splits.
  - On the new departments the check round dropped 18 spec seeds (with 82 spec queries and 17 swaps), 9 lookalikes, 8
    natural pairs and 3 unanswerable seeds, and R12 dropped 106 pairs with no partner that answers differently.
- **Three floors are missed, and are accepted as measured, not tuned** (the author, 2026-11-16; `evidence/floors.txt`,
  `evidence/bcross-reach.md`).
  - **B-cross:** 26 (validation) and 29 (test) against the floor of 50. `v1` has 11 and 11.
  - **Reach:** 1 probe in each split sits at query cosine ≥ 0.85 with its partner. `floors` asks for min(20, the corpus
    maximum), and the corpus maximum by title cosine is 4. The recount of that maximum in query cosine was dropped: it
    needs an embed run and cannot add a probe.
  - **Real wording:** 87 of 336 policy A and C queries are worded from a real PQA question, 0.259 (Wilson 95 % [0.215,
    0.308]; validation 48 of 174, test 39 of 162), against `v1`'s 57 of 171, 0.333 ([0.267, 0.407]). The intervals
    overlap. R11 was followed: only 10 of the 55 new ordinary cells have a fitting real question, and 87 is the most R11
    allows.
  - **Cause** (RCA, `design.md` §4). B-cross is low not because R2 was read strictly (not answerable 0.65 a candidate,
    `v1` 0.69). More swaps give the same answer (145 same, 80 different; `v1` 10 and 13), fewer candidates are usable
    (4.3 a pair, not 6), and the candidates of one pair fail together. Reach is low because a name swap moves a short
    question's vector a lot (median cosine 0.76 in validation, 0.79 in test; `v1`'s 22 swaps reach 0).
  - No constant moved. Raising `R12_PARTNERS` or `R12_PAIRS_PER_LEAF` after labels exist is barred by `rules-v2.md` §11,
    and even every candidate (932 more labels) gives about 77 probes in all, not 100.
  - 12 of the 33 new B-cross probes are near-copies (cosine ≥ 0.85) of one of their partner's own queries.
- **The unit merge: a deviation from R12's text.** R12 puts a new probe "in the partner's unit". `v1`'s swaps stayed inside
  one unit, but R12's partners come from the whole leaf, so 25 of the 33 new probes had their seed in the other split
  (W2 stopped the build). The author chose option (e) of the RCA: for the new departments, `merge_swap_units` joins the
  unit of each new name-swap probe with the unit of its seed before the split (union-find; the smallest unit id names
  the group). 23 units took the ids of 12 groups. `v1` units never merge, so no `v1` query changes split.
  `rules-v2.md` is committed and not edited: this entry is the record of the deviation. Not taken: (a) the probe in its
  seed's unit (B-cross 22 and 33, but 9 moved probes sit at cosine ≥ 0.85 with a same-product query in the other split,
  a silent leak); (b) dropping the crossing probes (16 and 14).
- **The read of 60 and its drops.** A fresh Claude agent marked 60 rows (7 from each of the first six departments in hash
  order, 6 from the other three). 4 of 60 break their rule and 1 is not a shopper's question (`evidence/read-60.md`).
  - Three of the four are far paraphrases of new departments that keep the seed's word order. They are dropped after the
    split (`V2_READ_DROPS`), so no other query changes split. This **deviates from `rules-v2.md` §13**, which says "written
    again": the import never overwrites and a `blind` key is bound to its query id, so a rewrite is not possible without
    editing the append-only layer.
  - The fourth is a `v1` lookalike that changed more than a few words (R5). It is in `v1`'s frozen workload and is kept:
    its label is right, and it is a weaker trap, not a wrong one.
  - No count is wrong because of them: a stratum comes from the measured cosine, not from the kind `far`, so a close
    "far" paraphrase lands in A. **3 of the 12 far-kind rows in the sample break** (0.25, Wilson [0.089, 0.532]). That is
    an estimate for the far-kind rows nobody read, not a fixed rate.
- **The check round was not fully blind.** A swap line shows the first product's pass-1 seed answer (R6's design, as in
  `v1`). Where that product's own `blind` tasks came on a later sheet, the writer had already seen that answer. The
  labeller is the same model family as the writer, so it is not an independent labeller (ADR-013). The writer's judgment
  calls and the rulings on them are in `evidence/writer-calls.md`.
- **The two reads are not independent.** The policy read (done condition 4) and the read of 60 (condition 6) were each
  done by a Claude agent with no build context, but the same model family wrote the documents and the queries. The author
  read none of the 13 new documents and none of the sample (the author's decision, 2026-11-15). For `v1` the author read
  and approved all 12 policy documents (ADR-012), so the "author's read" half of G5 is a Claude read for the new ones.
  Neither read can show that Claude reads a rule wrongly in the same way each time.
  - The policy read made 22 finding lines. 3 were fixed (two in the mattresses return, one in the monitors international
    warranty). The rest were answered, because a `v1` document says the same, and changing text only to move the support
    gate's score on a pair would break W8 (`evidence/policy-read.md`).
- **G1 passes, with no allowance.** Two gate runs from fresh ingests agree on every count and digest. Only
  `stage2_seconds` differs (246.4 s and 248.7 s). Each had 113 memory readings, none off green. G2, G3, G4, G5, W and S
  pass. **G1 is 69 pairs inside a split (validation 40, test 29) against the floor of 50**, so ADR-014's allowance, which
  is pinned to `v1`'s digest, is not used and no code was written for it. 26 more pairs sit across the splits and are not
  gated. The threshold is the same 50, as ADR-015 asked, and `known_failures` in the freeze record is empty. `v1`'s G1
  failure stays `v1`'s finding in the thesis (`evidence/gate-compare.txt`).
- **The probe flags** are a recorded measurement, not a gate, but `corpus-freeze` pins their sha256, so the freeze needs
  them (design §4: step 6.5 was refused until they existed). They come from trail copies of `v1`'s two tools with
  `--dataset v1|v2` (`evidence/scripts/evidence_spans_v2.py`, `probe_checks_v2.py`); `v1`'s trail is not edited.
  - Golden: with `--dataset v1` the copies write `v1`'s spans byte for byte and a flag file whose sha256 is `0e6745e3…`,
    equal to `data/v1-freeze.json`'s.
  - For `v2`: 488 probes and 488 flags. 124 share a chunk with the partner, 132 are disjoint and 232 have no span by
    design (policy cells, as in `v1`).
- **References.** The pinned writer (`qwen3.5:4b-q4_K_M`, `reference-writer-v1.json`) is unchanged. The validation set has
  1,385 references, one for each query of the file. **606** are `v1`'s answer files copied byte for byte: the `qa_id`,
  question, `product_id` and gold documents are equal, and all 606 files are equal (`evidence/reuse.txt`). The writer
  wrote the rest. The 16 R10 rows changed their question and `product_id`, so they were written again (9 of them got
  `v1`'s text, and count as not copied). The test set has 1,374 references, all written new (`v1` has no test set).
  Both sets equal `K`, and `make judge-gold-check` passes on both. Both were written under yellow memory pressure,
  which the writer's output does not depend on (temperature 0, a fixed seed); the author kept them (trail §4).
- **The noise floor is assumed, not measured.** ADR-026's floor (false alarm 7 of 52, miss 7 of 27) was measured on `v1`
  cost-run hits (`citable: no`). Using it on `v2` assumes the judge errs at the same rates on the new departments. The
  report must say so.
- **The update set (RQ3).** Its 20 edits do not change: they sit on `v1` chunks that exist unchanged in `v2`. The retrieval
  pool is larger now, so `make update-set-probe` runs again on `v2`: every edited chunk must still be retrieved by at least
  5 clusters, or the shortfall is listed here.
  - Result (2026-11-16, on the 1,385 `v2` validation queries): all 20 edited chunks are retrieved by at least 5
    clusters; no shortfall. The margin is thinner than on `v1`: five chunks sit at exactly 5 (`v1`: three), and the
    policy chunks lose clusters to the new policy documents (for example `policy-warranty-phones-domestic#chunk-0`,
    8 → 5). The counter reproduces item 4.4's `v1` result on its own probe (20 of 20). Trail evidence
    `update-set-probe.txt`, `update-set-clusters-v1.txt`.
- **Rationale.** The supervisor asked for a longer and wider dataset (super-plan.md item 6.0b). ADR-015 left a `v2` to the
  author and the supervisor and said its ADR must give the reason, keep `v1`'s finding in the thesis and apply the same G1
  threshold of 50. This entry does the three. `v2` is built beside `v1` by the same tools, driven by one profile module
  (`--dataset v1|v2`, default `v1`), so every `v1` test still sees `v1` and `v1`'s files are unchanged (`shasum -c` against
  `evidence/v1-hashes.txt`).
- **Alternatives.**
  - **Edit `v1` in place.** Not taken: it would change six manifests' digests and the tests that pin `v1`, and leave
    nothing to compare.
  - **Stay on `v1`.** Not taken: the supervisor asked for a longer and wider dataset.
  - **Ten departments.** Not reachable: the nine candidates of the fixed order ran out, and the author accepted nine.
  - **Meet the three floors** by raising R12's constants, or by placing a probe in its seed's unit. Not taken: the first
    is barred after labels, the second leaks across the split, and a floor is not tuned to pass (the author, 2026-11-16).
  - **Have the author read the new documents and the sample.** Not done: the author's decision, 2026-11-15.
- **Consequences.**
  - **No `v2` number pools with a `v1` number.** Retrieval also changes: a `v1` query now competes with about 150 more
    products' chunks (ADR-020 and ADR-021 apply as before), so it can retrieve differently.
  - **B-cross is thin.** 26 and 29 records, and 1 a split reaches cosine 0.85 with its partner, so B-cross is labelled by
    construction, as ADR-013 said of `v1`. Intervals on it will be wide.
  - **Less real wording in policy queries than `v1`** (0.259 against 0.333). The headline by `origin` stays a
    pre-registered row (ADR-013's A3), so the effect shows.
  - **The sweep is longer.** `K` more than doubles (622 and 652 to 1,385 and 1,374), so the sweep takes more than twice as
    long (design §2 estimated 2.5 times, at about 1,500 a split).
  - **Redis holds `v2`** after the freeze. A `v1` run starts with `DATASET_VERSION=v1 make ingest` and
    `make corpus-index-check`.
  - **Binds forward,** as ADR-015 said of `v1`: after this freeze, a change to a `v2` corpus or workload file, the rules,
    the split or `K` needs a new `dataset_version` and an ADR. `make corpus-verify DATASET_VERSION=v2` checks the freeze.
  - **The pins.** `point_metrics.py` gains the two `v2` names in `SPLIT_FILES`. The counting does not change (the cost
    run still gives 22 / 80 / 94, 0.1971), but its sha256 moves, so Entry 19 of `preregistration.md` (step 9.5, written
    after this entry) records the `v2` digest, `K`, the capacity and the new hash before item 6.2's first run. The
    Makefile's default `DATASET_VERSION` moves to `v2` at step 9.4.
  - **New frozen values:** the `v2` snapshot, chunk and vector digests, the workload manifest and probe-flags hashes, `K`
    and the capacities above, the departments, the quota and its seed, the 25 policy documents, R10 (v2) to R13 with their
    constants, and the three accepted shortfalls. **Unchanged:** the models, chunking, retrieval, the reference writer and
    judge, the generator prompt, δ, `τ_s`, the correction, the τ grid and the five configurations.
- **Invalidates:** none becomes wrong, but no `v2` result may pool with or reuse a `v1` run. These six stay valid as `v1`
  evidence, identified by their snapshot digest (`a5708fef…`): `2026-11-01T21-17-56_cfg4_judgecost`,
  `2026-11-14T01-11-00_cfg4_scope-off`, `2026-11-14T01-11-46_cfg4_scope-off`, `2026-11-14T01-43-29_cfg4_scope-off`,
  `2026-11-14T02-18-25_cfg4_scope-on` and `2026-11-15T01-25-39_cfg4_gate-on-explore`. All six are `citable: no`, so no
  citable run is lost. Entries 8 and 15–17 of `preregistration.md` describe `v1`.

### ADR-036 — `CONFIG_ID` chooses the served path: six values, the arms of 1 to 3, invalidation in 5 only, two record keys, one write switch
**Decided (method)** · 2026-11-18 · the author, by approving the design of the trail below · *super-plan.md item 6.0; ADR-016, ADR-019, ADR-033, ADR-034; `contracts/interfaces.md` §D, §H, §I (v0.39); `contracts/metrics.md` M15; preregistration.md Entry 20; trail `docs/work/2026-11-17-config-selection/`*

Until this entry, `CONFIG_ID` only labelled the record: every run served configuration 4's path. From item 6.0 it chooses
the path, and the choices below are fixed. They build ADR-019, ADR-033 and ADR-034 as written and change none of them.

- **The six values.** `CONFIG_ID` is exactly `1`, `2`, `3`, `3p`, `4` or `5`. `3p` is configuration 3′: it gives
  `config_id` 3 and the product-scoped search. `0`, `6`, `3P`, `3'`, ` 3` and a set-but-empty value stop the gateway.
- **An unset `CONFIG_ID`** means 5, and only when `RUN_ID` is unset or empty, which is a functional run (`make dev`).
  With `RUN_ID` set it stops the gateway: a measured run labelled 5 whatever was meant would be a plausible wrong number.
- **The paths.**
  - **1:** no cache. No Tier-1 read, no embedding, no search, no write. Every request generates.
  - **2:** Tier 1 only. An exact lookup; a miss writes Tier 1, touches the LRU and trims to capacity, so Tier 1 is bounded
    like the other configurations. No embedding, no Tier-2 call.
  - **3:** the nearest Tier-2 entry over the whole cache, and `similarity ≥ τ`. No namespace, no gate.
  - **3′:** the nearest Tier-2 entry with the same `product_id`, and `similarity ≥ τ`. No policy-document partition, no
    gate. `t2:` records carry `product_id` and `idx:cache` indexes it as a TAG.
  - **4 and 5:** the served rule in ADR-016's three arms, unchanged. Configuration 5 is configuration 4's chosen arm
    plus invalidation (ADR-033).
- **The arms of 1 to 3.** `SUPPORT_GATE` must be unset or `off`, the MIXED band must be the closed one and `SCOPE_ARM`
  must be `off`; any other setting stops the gateway. Their records say `support_gate: "off"` and `mixed_lane: "off"`:
  the gate did not run and no composite key was used. In 4 and 5 the gate off with MIXED on (I12) stops the gateway too.
- **Invalidation is configuration 5 only.** The dependency map, the epoch guard and `/invalidate` are wired for
  configuration 5. Configurations 1 to 4 register no dependency, skip the hit-path tombstone check and the epoch guard,
  and `/invalidate` answers `503`. So `(3, on)` is not purged like `(5, on)` by accident. How `(3, on)` receives its
  edits is item 6.5's design.
- **Retrieval and coalescing run in every configuration, configuration 1 included.** A miss retrieves, then generates
  through coalescing and admission with the retrieved chunk IDs, so answers differ between configurations only by a cache
  decision. Coalescing is admission behaviour, not cache: without it the number of generations of configuration 1 would
  depend on the load generator's concurrency.
- **Two record keys, on every record, never null:** `search_scope` (`none`, `cache`, `product`, `namespace`) and
  `cache_writes` (`on`, `off`). The first tells 3 from 3′; the second is the static-cache arm's filter for M15. A log
  without them reads as `namespace` and `on`.
- **`CACHE_WRITES=on|off`**, unset meaning `on`. `off` is the static-cache arm: every exit path writes nothing (no `Put`,
  `PutTier2`, LRU touch, trim, `hit_count` bump or registration). Configuration 1 always runs with writes off, and
  `CACHE_WRITES=on` with it stops the gateway.
- **A gateway that finds `idx:cache` without the `product_id` field stops at start.** `EnsureCacheIndex` cannot add a
  field to an index that exists, and a 3′ search on such an index would return nothing with no error.
- **The contract text is brought into line.** I8 and I11 become one rule (configuration 5 takes any of ADR-016's three
  arms); I12 extends to configuration 5 and the gateway checks it at start; a new invariant, I16, holds the search scope and
  the write mode (I14 was already the scope arm).
- **`3p` is a label.** `point_metrics.py` labels a run with `config_id` 3 and `search_scope` `product` as `"3p"`, the
  label `select_point.py` reads, so 3 and 3′ are never pooled. Its sha256 changes (Entry 20 of `preregistration.md`);
  counting does not.
- **Rationale.** Configurations 1, 2, 3 and 3′ could not be measured until a label chose a path. Headline B compares 4 with
  3, and 3′ beside it (ADR-034): with a label that did nothing, "3" would have been 4 again and the gain near 0. Each
  silent failure has a refusal at start or a test: a mistyped value, an unset value in a measured run, an arm the
  configuration cannot have, an old index, a write in the static arm.
- **Alternatives.**
  - **Five handler types behind an interface.** Not taken: it copies the 400 lines of `Ask`'s exit-path logic (the deferred
    record, shedding, coalescing, abandonment) five times, and every copy can drift. One handler with a configuration field
    keeps the miss path as one piece of code.
  - **Let `CONFIG_ID` stay a label and run each baseline offline.** Not taken: the generation count, the capacity bound and
    the records of a baseline come from a served path, not from a replay of configuration 4's records.
- **Consequences.**
  - Configurations 1, 2, 3 and 3′ become measurable for the first time. M15 has a script (`provenance_join.py`) and a digest
    tool (`make cache-digest`) to show a write-disabled run changed nothing.
  - **A live `idx:cache` made before this item must be dropped once** (`redis-cli FT.DROPINDEX idx:cache`, without `DD`,
    after `make cache-reset`). The gateway tells the operator so and stops until it is.
  - **Measured by the trail's test** (`config45_test.go`): at `mutation: off`, configurations 4 and 5 give equal records in
    each of the three arms, with `request_id`, `ts`, `config_id` and the timings left out. ADR-033's open point reads yes
    for that test's requests; `design.md` §4 of the trail holds the result.
  - **New frozen values:** the six `CONFIG_ID` values and the unset rule; the arms of 1 to 3; the two record keys and their
    reading rule; `CACHE_WRITES`; the `idx:cache` schema's one TAG field (FLAT, COSINE and 768 do not change).
  - **Unchanged:** configuration 4's served rule, `τ_s`, the MIXED band, the τ grid, the scope arm (`KEEP OFF`), the gRPC
    seam and the `.proto`.
- **Invalidates:** none — no run selected a path. The seven runs in `experiments/results/` are labelled 4 and served
  configuration 4's path; they read as `search_scope: namespace` and `cache_writes: on`. Each also registered
  dependencies, which change nothing served at `mutation: off`.

### ADR-037 — The gateway embeds each question once and passes the vector to retrieval
**Decided (method)** · 2026-11-29 · the author, by approving the design of the trail docs/work/2026-11-29-embed-once/ · *super-plan.md item 7.0; ADR-003, ADR-025, ADR-036; `contracts/interfaces.md` §B, §H (v0.41)*

- **The embedding runner serves one slot** (measured 2026-10-31), as the generation runner does (ADR-003). Two embedding calls
  in parallel only wait behind each other inside Ollama, so the gateway sends less work instead of more in parallel.
- **Today a miss embeds 2 to 4 times.** Each search the RAG service runs builds a new query with no embedding, so each one embeds
  the question again. The baseline in `evidence/baseline-make-test.txt` shows 2 calls (natural search plus refill) and 3 calls
  (natural, splice and swap) in the service alone, before the gateway's own call.
- **In configurations 3, 3′, 4 and 5 the gateway embeds once**, then sends the vector to `Retrieve` and to `Answer`
  (`query_embedding`, `RetrieveRequest` field 4, `AnswerRequest` field 6). The two steps are now serial.
- **The service builds one `QueryBundle` per RPC.** It uses the vector it is given, and embeds at most once when it is given
  none. `Answer` uses the vector only for its fallback retrieval.
- **Configurations 1 and 2 keep the text path** (I16: `search_scope: none` means every `t_embed_ms` is null). Their one
  embedding is the service's.
- **A failed embedding retrieves by text.** The request is still a `MISS`, `Retrieve` carries no vector, and the record keeps
  `retrieved_chunk_ids` and `dataset_epoch_at_retrieval`.
- **A vector that is not 768 long is refused** by the service with `INVALID_ARGUMENT`; it is never searched.
- **Measured by the trail's live check** (`make seam-vector-check`): for four cases the vector path returns the same `chunk_ids`,
  `texts` and scores as the text path (largest score difference 0), and a crossed case follows the vector.
- **Invalidates:** none — no run_id. The hits, misses, causes and false hits of the seven runs in experiments/results/ stand
  (done conditions 3 and 4); their t_embed_ms, t_overlap_ms and t_total_ms do not pool with any run after this change.

### ADR-038 — The generator states each case the facts give, and a refusal is kept apart from a real answer
**Decided (method)** · 2026-11-29 · the author, in chat (a quick fix outside the task flow, at the author's request) ·
*ADR-029 (the NO_ANSWER sentinel and the fallback); `rag/src/rag/generate.py`; `contracts/interfaces.md` §B (v0.42)*

- **The problem, seen in the demo.** "What is the return window for this laptop?" retrieves both the New (30 days) and
  the Renewed (90 days) return policy. The 2B generator, which samples its words, sometimes read "two answers" as "no
  answer" and wrote NO_ANSWER, and the fail-closed check then served the fallback for a question the facts answer.
- **The prompt** (hash `7a6acf97…` → `dd51a127…`) gains one rule, "If the facts give different answers for different
  cases (for example new or renewed, opened or unopened), state each case briefly.", and one two-case example. Every
  other rule, the NO_ANSWER sentinel and the template are unchanged.
- **The check** (`finalize`) no longer throws a real answer away for a stray sentinel. It drops every clause that
  refuses, the sentinel or a refusal in the model's own words ("the facts do not mention …", "is not provided", "no
  information about …"), and serves what is left. Only when nothing real is left does it serve the fixed fallback,
  flagged `no_answer`, and the gateway caches nothing. An own-words refusal was cached before this change; it no longer is.
- **Measured before adopting it** (functional, `citable: no`, v2, green pressure, in-process calls to the served model,
  one generation each unless noted): the laptop question ×10, wrong fallback 1 → 0; 10–12 answerable policy questions,
  wrong fallback 2/12 → 2/10; 20 questions the workload marks unanswerable, correctly refused 8 → 13. A first wording,
  "NO_ANSWER only when the facts say nothing", was rejected: it fell to 3/20 refused, with own-words refusals and
  invented answers.
- **Tests:** the pinned prompt hash in `rag/tests/test_generate_prompt.py` and in `rag/tests/test_server_cancel.py`
  updated with the author's approval (2026-11-29, both files named in chat); their other assertions and
  the sentinel and ordinary-answer cases are unchanged and pass. New: `rag/tests/test_generate_refusals.py`.
- **Invalidates:** none — no run_id is a headline run (the sweep has not started). The seven exploratory runs used the
  old prompt; their generated answers do not pool with any run after this change.

### ADR-039 — The judge's floor is measured again on `v2`, and the two headline points are labelled by hand
**Decided (method)** · 2026-11-30 · the author, in chat (the sample size, no audit of 3′, the seed) · *super-plan.md item
6.2; ADR-026, ADR-032, ADR-034, ADR-038; metrics.md M08; preregistration.md Entries 5, 9, 11; trail
docs/work/2026-11-18-config-sweep/ (`design.md` §3 D3)*

- **Why.** ADR-026's floor was measured once: 79 hits of one `v1` run, the old prompt (`7a6acf97…`), configuration 4,
  τ 0.85. Item 6.2 runs on `v2` with ADR-038's prompt (`dd51a127…`), whose answers often state two cases, across five
  configurations and ten τ. That the judge's error carries over is assumed, not measured. And the judge's false alarm
  alone (13.5 %) is above δ, so no judged or corrected rate can show a point below 5 %. The four judged exploratory runs
  (`citable: no`, configuration 4, τ 0.85) give a corrected a′ of 6.0 % to 13.3 %, with intervals from 0 % to 33–52 %.
- **Unchanged:** δ 5 %, the judge `judge-v1`, the references, ADR-026's correction method, a′ (ADR-032), the τ grid,
  the cells and the objective (Entries 10 and 11).
- **Part A — a `v2` floor, for every `v2` point.**
  - *When:* after the 52 validation cells are judged, before `select-point` runs on them.
  - *Frame:* every judged hit of the 52 cells, one row per verdict key.
  - *Sample:* 150 hits, 30 from each τ-dependent family (configuration 3, 3′, and the three arms of 4), each family's 30
    drawn without replacement by `random.Random(39)` from its cells' keys sorted by verdict key. Configurations 1 and 2
    have no Tier-2 hit and are not in the frame.
  - *Labelling:* Entry 5's procedure and rubric: the blind sheet (question, product, gold evidence, answer; no reference,
    verdict, cache outcome, configuration, τ or overlap), lock, then the second sheet that checks the reference.
  - *Rule, with no condition:* the `v2` floor is the floor of the selection, the headline and every corrected `v2` rate.
    The `v1` floor is printed beside it once, with whether the `v2` rates fall inside its intervals: a check, never a
    switch. If the correction is refused at a corner, or reads `consistent: false`, the task stops for the author
    before any selection.
  - *Per family:* false alarm and miss are printed for each family. They are descriptive and decide nothing.
- **Part B — the two headline points, labelled by hand on test.**
  - *Points:* the two the headline compares, as chosen on validation: configuration 4's chosen arm (configuration 5's
    row) and configuration 3's point. 3′ is read by slice (ADR-034) and is not audited. No other point is audited, and
    none is chosen after the audit.
  - *Sample:* 300 hits a point, without replacement by `random.Random(39)` over the keys sorted by verdict key; every
    hit if a point has fewer.
  - *Two passes:* pass 1 labels each sampled hit's answer for its question; pass 2 labels, for each hit marked
    `incorrect`, its entry's MISS answer for the MISS's own question, found through `entry_miss_request_id` (ADR-032).
  - *Blind:* both points' items shuffled into one sheet by the same seed, showing what Part A's sheet shows and nothing
    that names the configuration, τ, the cache outcome or a verdict. Both passes are locked before anyone reads a judged
    or corrected rate of the two test runs.
  - *Number:* hand a′ = `k′ / n`, `k′` the hits marked `incorrect` whose entry's MISS is marked `correct`, with a Wilson
    95 % interval. A point **holds δ by hand** when hand a′ ≤ 5 %, and is **certified at δ by hand** when the upper end
    is ≤ 5 % (3 of 300 is 1.0 % [0.3, 2.9]; 12 of 300 is 4.0 % [2.3, 6.9], held, not certified).
  - *Use:* Entry 11's reading of Headline B is unchanged: `headline_b.py` reads the corrected a′, as registered. The
    hand audit is a second line beside it, the direct measurement of δ at these two points. If the two disagree on
    whether a point holds δ, both are reported, the thesis names the hand result as the more direct one, and neither
    the reading nor the selection is recomputed. If the hand audit says the chosen point fails δ, the thesis says so.
- **Cost:** no machine time beyond the judging already planned; about 2 hours of labelling for Part A and 4–5 for Part B.
- **Limits:** one labeller, the author, for both parts; Part B has no reference check; within `v2`, the floor's carry-over
  across τ is still assumed, and the per-family numbers show it only roughly.
- **Invalidates:** none — no sweep point exists. ADR-026's floor stays the floor of every `v1` run, and stays recorded.

### ADR-040 — Semantic in-flight coalescing is an arm, and four time limits join the gateway
**Decided (method)** · 2026-12-04 · the author, by approving the design of the trail docs/work/2026-12-03-semantic-coalescing/ · *super-plan.md item 7.0a; ADR-003, ADR-036; `contracts/interfaces.md` §H (v0.43)*

- **SIC is an arm, `SIC=on|off`, off by default, and only in configuration 5.** With it on, a Tier-2 miss that is similar to a
  question being generated waits for that answer, without a permit, and then runs the normal Tier-2 lookup again. "Similar"
  means the same namespace, the same epoch at retrieval and a similarity of at least the run's τ. The gateway stops at start
  unless `CONFIG_ID` is 5, cache writes are on and the scope arm is off, so a stray `SIC=on` stops a sweep cell instead of
  changing it. SIC has no threshold of its own.
- **A follower never copies an answer.** It looks in the cache again, so whether an answer may be reused is still decided by
  the Tier-2 rule in `reuse/`. It waits again only if the leader left no answer or an edit landed, and all its waits together
  last at most 20 s. A fallback answer, or a refusal by the support gate, is not waited for twice: the follower generates.
- **A queued request does not look in the cache again before it generates.** It was designed, built and then removed at the
  review (2026-12-04, the author): a simulation (not citable) showed it saved at most about 0.4 LLM runs in a burst and answered
  nobody more, and it never made an answer safer.
- **The list is left after the write-back.** A follower that wakes always finds the saved answer (checked: a search right
  after `PutTier2` found the new entry 200 times out of 200 on the throwaway Redis).
- **The same-words rule compares epochs.** A request joins a running generation only if that run's epoch is the same or newer,
  and a request with no epoch (its retrieval failed) joins only another one with none. Before this, a question asked just
  after an edit could join a run that started before it and get the old answer. This holds in every configuration.
- **A client that leaves no longer fails the others (finding F-D).** A request that shares a run, and whose own client is
  still there, calls the group again when the leader's client left. The first one leads and the others share. A shed, a
  real LLM failure and a time limit are still shared, as before.
- **Four time limits.** Embedding 5 s (was 60 s), retrieval 15 s (was none), LLM answer 30 s (was 120 s) and the SIC wait 20 s.
  The first three are on when `RUN_ID` is unset (the demo) and off in a measured run unless `TIME_LIMITS=on`: in one recorded
  run a first embedding after the models loaded took 19.9 s, and with the limit on that run would not count. A limit that
  ran out is marked in the record (`timeouts`), and a run with any such record is not admissible (run rule 13). A SIC wait
  that runs out is only marked in `sic_outcome`.
- **Records.** Every record names the arm (`sic`). A request that waited says how it ended and for how long
  (`sic_outcome`, `sic_wait_ms`), because a `TIER2_HIT` after a wait holds waiting time and must stay out of a hit-latency
  figure.
- **Amends ADR-003 for `SIC=on` only.** "Admitted latency is at most (1 + q) service times" no longer holds for a follower, which
  can wait for leaders and then again for a permit.
- **Not claimed:** any speed, shed-rate or LLM-saving number (item 7.4a measures those); how often a follower can really reuse
  the answer (the draft assumed 85 %, and the support gate may make it much lower).
- **Invalidates:** none — no sweep point exists. The seven runs in experiments/results/ stand (configuration 4, one question at
  a time, nothing coalesced, no epoch change). Two hold a call that the new limits would have cut, and stay as recorded; the
  rule covers runs made after this task.

### ADR-041 — Phases 6 and 7 run on Ollama 0.40.19
**Decided (frozen)** · 2026-12-04 · the author, in chat · *amends ADR-003 and ADR-017; super-plan.md items 6.2 and 7.0b; `Makefile`
envelope block and `ollama-env`; `contracts/interfaces.md` v0.44; trail docs/work/2026-11-18-config-sweep/ (`design.md` §3 D4)*

- **The frozen Ollama version is 0.40.19** (0.33.2 before), for every run of Phases 6 and 7. `make env-check` refuses any other.
- **Why.** Phase 7 will probably test more than one generation slot. 0.33.2 serves Qwen 3.5 at one slot whatever is requested
  (ADR-003), and 0.40.15 or later can serve more. One version for both phases means their results can be compared.
- **Why now.** No sweep cell has run. After the first cell this change would void it.
- **Unchanged:** one slot, `num_ctx` 8192, the weights blob, the prompt cache and the context checkpoints off, the embedding
  model, the judge, the references and the corpus. Phase 7's slot count is item 7.0b's decision.
- **The slot count must now be set.** Ollama obeys `OLLAMA_NUM_PARALLEL` for this model, so `make ollama-env` sets it from the
  Makefile value the gateway also reads for its permits. This is machine-wide until the next reboot, so it also holds other
  projects' models at one slot. Six server logs of earlier versions already ran at 1 with nothing set.
- **Checked** (`citable: no`; the table is in the trail, §3 D4): the 997 chunk vectors are identical byte for byte; 381 of 400
  question vectors are identical and the rest differ in the last digits; the judge gave the same verdict on 200 of 200 stored
  answers; a repeated prompt gets no free prefill; memory stays flat.
- **Not checked:** the quality of the generator's answers against 0.33.2. Every cell uses the new version.
- **Restore artefact:** `Ollama-darwin.zip` v0.40.19, 232,385,746 bytes,
  `sha256:86ece905ada3d389e182426a77ac7dc4311c654ce578810be1a7fdfa9b9a3ef0`,
  `https://github.com/ollama/ollama/releases/download/v0.40.19/Ollama-darwin.zip`. Auto-update stays off.
- **Invalidates:** none — no sweep point exists. The seven runs in experiments/results/ were made on 0.33.2 and stand as recorded;
  their latencies do not pool with any later run.
