# Plan — Rebuild the corpus and workload as v2

Design: design.md (approved 2026-11-15)

**Rules for every step.** `.claude/rules/execution.md` applies throughout.
- Never commit.
- Never edit a test that existed at `6b452ab`.
- Never FLUSHDB.
- Never put Amazon-PQA text in a tracked file. Sheets and rows stay in a scratch directory outside the repository, or
  under the gitignored `data/v2-draft/`. Logs that hold PQA text go in `E/private/` (gitignored).
- **Before any step that loads a model** (embed, ingest, gate, docmeta, seam-check, references, judge, the run), run
  `sysctl -n kern.memorystatus_vm_pressure_level`:
  - 1 proceeds;
  - 2 proceeds only on a `citable: no` step, and is written in `Result:`;
  - 4 stops.
- Every number this plan produces is `citable: no`.

**Hand-back steps (🔁).** The executor stops, reports, and waits for `SendMessage`. The main session does them:
- the terms table (3.1);
- the two separate reads (3.5, 5.11), each in a fresh agent;
- the rules commit (5.5), which the author makes or gives the main session leave to make.

**Short names.** `E` = `docs/work/2026-11-15-corpus-v2/evidence`. `DV` = the prefix `DATASET_VERSION=v2`.

## Execution batches (the author's request, 2026-11-15)

One executor does not run the whole plan. Each batch is a **new** executor that runs only its steps and stops at the
batch's end. The main session then re-checks the batch's pass lines itself, does any 🔁 step, reports a short status
to the author, and spawns the next batch's executor. A question or a denied command inside a batch is answered by
continuing that same executor with `SendMessage`.

| Batch | Steps | Load | Main-session checkpoint before the next batch |
| :---: | :--- | :--- | :--- |
| A | 0.1–1.7 | code, no model | `make verify`; the test diff against `6b452ab`; `E/v1-hashes.txt`; 0.1971 |
| B | 2.1–2.4 | network | `E/department-probe.md`; the pins; the new tests; then 🔁 3.1 (terms) |
| B2 | 11.1–11.3 | network | the probe file; the pins; then 🔁 3.1 for the two new departments |
| C | 12.1–12.2, 3.2–3.4, 4.1–4.3 | no model | `DV make policy-check`; `E/containment.txt`; then 🔁 3.5 (the policy read) |
| D | 3.5's fixes, 5.1–5.4, 7.0 | code, no model | the new tests; `E/floors-dry.txt`; `rules-v2.md`; then 🔁 5.5 (the commit) |
| D2 | 13.1–13.4 | code, no model | `floors --dry` exits 0; the new tests; then 🔁 5.5 (the commit) |
| E1 | 5.6 | Claude writes rows | 0 open `label` tasks; every import passed |
| E2 | 5.7 | Claude writes rows (the largest) | 0 open `write` tasks |
| E3 | 5.8–5.10 | the embedder | `E/floors.txt`; `E/v1-fields-diff.txt`; then 🔁 5.11 (the read of 60) |
| E4 | 14.1–14.4 (5.10 stopped on W2) | code, no model | the new tests; `E/floors.txt`; then 🔁 5.11 |
| E5 | 15.1–15.3 (5.11's drops) | code, no model | the new tests; `E/floors.txt`; then the commit before F |
| F | 5.11's fixes, 6.1–6.6, 7.1–7.4 | models; best overnight | `E/gate-compare.txt`; `data/v2-freeze.json`; reference counts |
| F1 / F1b | 6.1–6.6; Phase 16 (6.5 refused) | models, no Qwen | `E/gate-compare.txt`; `data/v2-freeze.json`; the live checks |
| F2 | 7.1–7.4 | the reference writer; hours | reference counts against `K`; `E/reuse.txt` (one background job, the main session) |
| G1 | 9.1–9.3 (text only; 9.1's update-set line waits for 7.4) | none; runs beside F2 (split 2026-11-16, the main session) | the three docs; no file in `GIT_PATHS` touched |
| G2 | 8.1–8.4, 9.4–9.5 | models; after F2 | the run's manifest and judge; Entry 19's hashes |
| H | 10.1–10.12 | checks | then the main session re-runs every done condition itself (`execution.md`) |

**Commit before F.** The gate and the freeze need a clean tree (`corpus_gate.GIT_PATHS` covers `experiments/scripts`
and the Makefile). The author commits every script and Makefile change of batches A–E before batch F starts.

If a batch's step fails, the batch stops there. The fix follows `execution.md`: one quick fix, then `rca-analyst`, a
§4 note and a new phase at the end of this plan. The next batch starts only from a clean checkpoint.

## Phase 0 — Baselines (done condition 2's list; before any change)

- [x] 0.1 Hash `v1`.
  - Run: `{ find data/v1 data/policies-v1 -type f | sort | xargs shasum -a 256; shasum -a 256 data/workload-v1.json data/workload-v1-validation.json data/workload-v1-test.json; } > E/v1-hashes.txt`
  - Pass: 179 lines (164 + 12 + 3).
  - Result: 179 lines, all `shasum -c` OK; the command as written gave 180 because of the empty `data/v1/.gitkeep`, so the one quick fix was `! -name .gitkeep`.
- [x] 0.2 `make verify > E/verify-before.txt 2>&1; echo "exit $?" >> E/verify-before.txt`
  - Pass: the file exists. Name every FAIL and SKIPPED target in `Result:`.
  - Result: exit 0; 109 rag tests + 1485 experiments tests passed; no FAIL, no SKIPPED target.
- [x] 0.3 `make corpus-verify > E/corpus-verify-before.txt 2>&1`
  - Pass: it passes. This needs Ollama running for the model digests, but loads no model.
  - Result: exit 0; `[PASS] v1 still matches v1-freeze.json: 167 files, 539 chunks`; Ollama 0.33.2 was already running.

## Phase 1 — The profile and `--dataset` (design §3.2; no data written)

- [x] 1.1 `experiments/scripts/dataset_profile.py` (new), with `Profile` and `profile(version)` as §3.2.
  - `v1`'s fields come from the existing constants, by reference.
  - `v2`'s fields are §3.2's paths, with `V2_NEW_LEAVES` empty until 2.3.
  - Run: `make lint`
  - Pass: no finding.
  - Result: added `dataset_profile.py` (also `V2_NEW_AXES`, empty, for 3.2) and an empty `V2_NEW_LEAVES` in `build_pqa.py`; `make lint` passes.
- [x] 1.2 `experiments/tests/test_dataset_profile.py` (new).
  - Every `v1` field equals the constant it mirrors.
  - Every `v2` path field differs from `v1`'s.
  - `v2`'s leaves start with `v1`'s six, in order.
  - An unknown version raises `ValueError`.
  - Run: `pytest experiments/tests/test_dataset_profile.py -q`
  - Pass: all pass.
  - Result: added `test_dataset_profile.py`; 14 passed.
- [x] 1.3 `--dataset v1|v2`, default `v1`, in `build_pqa.py`, `select_pqa.py`, `check_policies.py` (its
  `DEPARTMENTS` from the profile), `corpus_gate.py` (policy dir, workload stem and axes from the profile),
  `freeze_corpus.py` and `build_workload.py`.
  - Each sets its defaults from the profile, and an explicit path flag still wins.
  - Run: `make test`
  - Pass: every existing test passes unchanged.
  - Result: `--dataset` added to the six scripts (profile defaults, explicit flags win); `make test` 1499 passed (1485 + 14 new), v1 CLIs unchanged, `v1-hashes.txt` still all OK; `build_workload --dataset v2` refuses all but `status` until 5.1, `corpus_gate` has no policy-dir read so only stem and axes come from the profile.
- [x] 1.4 The run-time readers.
  - `judge_references.py`: `load_split`, the freeze path and the references dir by dataset; `replay.py` reads
    through it.
  - `judge.py`: `WORKLOAD_SPLIT` matches `workload-v(1|2)-(validation|test)\.json`, and the references dir follows
    the manifest's `dataset_version`.
  - `run_manifest.py`: the freeze and workload paths come from `DATASET_VERSION`, and `check` refuses a corpus digest
    that is not that version's freeze file's.
  - Run: `make test`
  - Pass: every existing test passes unchanged.
  - Result: `judge_references`, `replay`, `judge` and `run_manifest` take the dataset (v1 default); `make test` 1499 passed; `check --repo .` passes on a real v1 run. The freeze comparison is opt-in (`--repo`, the Makefile will always pass it) because `test_the_check_command_exits_0_for_a_good_manifest_and_1_for_a_bad_one` builds against a fake repo.
- [x] 1.5 `point_metrics.py`: `SPLIT_FILES` gains `workload-v2-validation.json` → `validation` and
  `workload-v2-test.json` → `test`. Nothing else changes.
  - Run: `pytest experiments/tests/test_point_metrics.py -q`;
    `make point-metrics RUN_ID=2026-11-01T21-17-56_cfg4_judgecost > E/point-costrun.json`
  - Pass: 24 passed; a′ is 22 / 80 / 94, corrected 0.1971.
  - Result: two lines added to `SPLIT_FILES`; 24 passed; a′ 22 / 80 / 94, corrected 0.1971 (E/point-costrun.json); the file's sha256 moved from `ddc1ccca…` (Entry 9) to a new value that 9.5 re-pins.
- [x] 1.6 `experiments/tests/test_dataset_option.py` (new), one test for each of 1.3–1.4.
  - `--dataset v2` gives `v2`'s default paths.
  - The judge accepts the `v2` split names and reads `v2`'s references dir.
  - `run_manifest` reads `data/v2-freeze.json`, and refuses a mismatched digest.
  - Run: `pytest experiments/tests/test_dataset_option.py -q`
  - Pass: all pass.
  - Result: added `test_dataset_option.py` (v2 defaults, v1 unchanged, explicit flag wins, judge, run_manifest, replay, point_metrics); 45 passed, and 4 of 4 mutations of the code under test made it fail.
- [x] 1.7 Makefile and `.gitignore`.
  - `DATASET_VERSION ?= v1` (today's default). It is passed as `--dataset $(DATASET_VERSION)` to every target of the
    scripts in 1.3–1.4 and to `pqa-fetch`, and `POLICY_DIR` follows the profile.
  - `.gitignore` re-includes `data/workload-v2-manifest.json`.
  - Run: `make verify`; `git diff --stat 6b452ab -- rag/tests experiments/tests gateway`
  - Pass: no FAIL; the diff lists new files only.
  - Result: `make verify` exit 0 (109 rag + 1544 experiments passed, none skipped); the diff against `6b452ab` is empty and `git status` shows only the 2 new test files; `.gitignore` also gained `data/v2/` and `data/v2-draft/`, and the Makefile exports `DATASET_VERSION` (both beyond the step's text).

## Phase 2 — The six departments (design §3.3; network, no model)

- [x] 2.1 Take the next candidate in §3.3's order.
  - Download its leaves into `data/raw/pqa/` with the builder's fetcher (resume, byte ranges).
  - Take each file's size and sha256, and add it to `V2_NEW_LEAVES` with its department.
  - Pass: each file is downloaded in full; its size and hash are in `Result:`.
  - Result: 7 candidates (12 files) fetched by `make pqa-fetch DATASET_VERSION=v2`, size equals the listed Content-Length; bytes and sha256 (first 12 hex; full hashes in `build_pqa.V2_NEW_LEAVES`): smartwatches 336,801,174 f453035a0419 · activity_&_fitness_trackers 275,062,405 82fc000ae14d · slr_camera_lenses 88,400,141 aa1edd383c9c · sports_&_action_video_cameras 144,038,367 76450d29e057 · mattresses 152,793,447 9959b5804652 · bed_frames 77,113,272 e584dd1f564f · consoles 77,977,101 7a5e6135aadf · games 241,697,772 9e6469f3ff58 · fashion_sneakers 90,896,757 adff765892e4 · jeans 85,768,704 a16507c65b83 · tablets 367,319,312 7c4d052d12e6 · (failed, removed) inkjet_printers 134,353,943 2b1ad4fc49ce; the parse pins came from a separate counting script, since the builder needs them to pass Stop 3.
- [x] 2.2 Probe the candidate: ADR-011's eligibility rule, unchanged (`select_pqa`'s funnel), over its leaves.
  - Append its counts to `E/department-probe.md`: eligible per leaf, pass or fail, and the reason.
  - It passes at 25 or more eligible products. Repeat 2.1–2.2 in order until six pass.
  - Pass: six pass → 2.3. If the nine are used with fewer than six, 🔁 stop and report (§3.9).
  - Result: six pass in order (wearables 111+57, cameras 28+18, mattresses 18+18, gaming 40+241, apparel 18+8, tablets 60); printers failed at 18 eligible; home-security and monitors not downloaded; `E/department-probe.md` written (counts only, with the `capped`/`adr002` pool counts for 2.4).
- [x] 2.3 Pin and build.
  - `V2_NEW_LEAVES` holds exactly the passing departments' leaves.
  - The `v2` quota is 25 per new department, 13 and 12 in leaf order, with fallback step 1 for a short leaf.
  - Run: `DV make pqa-build`
  - Pass: every file passes its checks at a non-zero parse rate; `data/pqa-manifest-v2.json` is written.
  - Result: `V2_NEW_LEAVES` holds the 11 leaves of the six passing departments; `DV make pqa-build` passed Stops 0-3 on all 17 leaves, wrote `data/pqa-manifest-v2.json` (sha256 `cca98fca…`), and `DV make pqa-verify` passes; the six `v1` leaves' manifest entries equal `v1`'s byte for byte, and `v1-hashes.txt` is still all OK. The quota (13/12, fallback) is wired in 2.4.
- [x] 2.4 Wire `select_pqa --dataset v2` (design §3.3; found missing in batch A, added 2026-11-15).
  - The six `v1` leaves keep `SEED` and `QUOTA`. Each new leaf is ranked by `sha256("v2-item-6.0b:" + asin)`, with
    the quota 13 / 12 in leaf order and fallback step 1 for a short leaf.
  - The new leaves' `PROBE_PINS` entries are the counts 2.2 recorded, kept beside `v1`'s (unchanged).
  - New tests in `experiments/tests/test_select_pqa_v2.py`:
    - under `--dataset v2`, a `v1` leaf gets `v1`'s seed and quota;
    - a new leaf is ranked with the `v2` seed;
    - the quota is 13 / 12, and a short leaf is filled from the other;
    - `--dataset v1` is unchanged.
  - Run: `pytest experiments/tests/test_select_pqa_v2.py -q`; `make test`
  - Pass: all pass.
  - Result: `select_pqa` gained `V2_SEED`, `V2_PROBE_PINS` (beside the unchanged `PROBE_PINS`), `v2_quota`, `v2_seeds`, `v2_pins`, `fill_short_leaves` and a `new_leaves` argument; 24 new tests pass, 9 of 9 mutations of the new code make them fail; `make test` 109 + 1568 passed, `make lint` clean, test diff against `6b452ab` empty; `pqa-select` not run; a no-write dry run on the real `v2` interim reproduces all 17 leaves' pins, plans 302 products (`jeans` 8 short of 12, so `fashion_sneakers` takes 17) and draws `v1`'s six leaves as `v1` did; `dataset_profile` now uses `v2_quota`, and 3 tests in batch A's new `test_dataset_option.py` were updated because `V2_NEW_LEAVES` is no longer empty.

## Phase 3 — Policy documents (design §3.4)

- [x] 3.1 🔁 The terms table (main session): `E/terms-v2.md`.
  - For each new department: the return window and the warranty term, each with its source URL and fetch date, and
    any condition pair with its axis.
  - A department with no primary source for either term fails. The executor then returns to 2.1 for the next
    candidate and drops the failed one from `V2_NEW_LEAVES`.
  - Result: five departments have both terms (cameras, mattresses, gaming, tablets, monitors; 13 documents, three region pairs); wearables, apparel and home-security failed (no maker warranty); candidates used up, so 9 departments (the author, 2026-11-15; Phase 12).
- [x] 3.2 Create `data/policies-v2/` as a byte copy of `data/policies-v1/` (12 files). Declare any new condition axis
  from 3.1 in the `v2` profile before the first document is written.
  - Pass: the 12 copies equal their lines in `E/v1-hashes.txt`.
  - Result: 12 files copied with `cp -p`; all 12 sha256 equal their `data/policies-v1/` lines in `E/v1-hashes.txt`; no new axis (the new region pairs use `v1`'s `region`), `V2_NEW_AXES` stays empty.
- [x] 3.3 Write the new documents from `E/terms-v2.md` only, by W1–W9
  (`docs/work/2026-10-20-policy-documents/design.md` §4).
  - One return document and one warranty document per new department, split by a condition only where 3.1 lists
    one.
  - Run: `DV make policy-check`
  - Pass: ok; each document is 550–800 words and at least 3 chunks.
  - Result: 13 documents written from the term table only (5 return, 8 warranty; no source page opened); their `doc_id`, condition and `terms` equal the table's 13 rows; `DV make policy-check` exit 0, G5 7 families split and 25 of 25 clean, all 13 at 580–710 words and 4 chunks with the main term in chunk 0; region-pair Jaccard 0.51–0.56 (`v1`'s phones pair 0.55).
- [x] 3.4 Record the hashes: `shasum -a 256 data/policies-v2/* > E/policies-v2.sha`
  - Result: `E/policies-v2.sha` has 25 lines (12 copies + 13 new); `shasum -c` on it gives 25 of 25 OK.
- [x] 3.5 🔁 The separate read (main session, fresh agent, given W1–W9, `E/terms-v2.md` and the new documents only):
  `E/policy-read.md`.
  - The executor fixes each finding and re-runs `DV make policy-check`, or the answer is written beside it.
  - Pass: every finding is closed (done condition 4).
  - Result: three fixes made (mattresses return: the "so you have time to try a mattress at home" clause and the "roll up or compress" sentence deleted; monitors-international warranty: ", and so are faults that appear in the first days after purchase" deleted); `DV make policy-check` exit 0 (mattresses return 572 words, monitors-international 598, all 25 at 4 chunks, G5 25 of 25 clean); `data/v2/` removed and rebuilt (302 files); `E/policies-v2.sha` 25 of 25 OK; `E/containment.txt` 164 of 164 equal; `v1-hashes.txt` 179 of 179 OK.

## Phase 4 — Selection and corpus (design §3.5)

- [x] 4.1 `DV make pqa-select`
  - Pass: `data/v2-draft/products/` and `data/pqa-selection-v2.json` exist. There are 9 departments: `v1`'s four at
    38 each, the new five at 24–26 each (277 products).
  - Result: exit 0; 277 products in `data/v2-draft/products/` (phones, laptops, electronics, furniture 38 each; cameras, mattresses, gaming, tablets, monitors 25 each); `data/pqa-selection-v2.json` sha256 `a83c1726…`; no model, no Redis.
- [x] 4.2 `DV make corpus-assemble`
  - Pass: `data/v2/` holds every product and policy document.
  - Result: exit 0; `data/v2/` holds 302 files (277 products + 25 policy documents), every copy equal to its source by sha256; `data/v2/` is gitignored.
- [x] 4.3 `E/containment.txt`: each of `v1`'s 164 files has the same sha256 as its `data/v2/` copy; plus the counts
  per department and in total.
  - Pass: 164 of 164 equal (done condition 3).
  - Result: 164 of 164 equal (`data/v1/` holds 152 products + 12 policy documents; the 12 of `data/policies-v1/` equal too, and the hashes equal `E/v1-hashes.txt`'s `data/v1` lines); 9 departments, 277 products (38 x4, 25 x5), 25 policy documents; script `E/scripts/containment.py`.

## Phase 5 — The workload (design §3.6)

- [x] 5.1 Make the builder work for `v2`. The `v2` code path in `build_workload.py`:
  - `--dataset v2` reads `rules-v2.md` and the `v2` profile;
  - the `v1` split map is pinned (§3.6 "The split");
  - R10–R13 are tasks with `v2` constants;
  - a `floors` subcommand with `--dry`;
  - `author-sheet --n`.
  Tests go in a new file, `experiments/tests/test_build_workload_v2.py`:
  - `v1` units keep their split when new units join (fixture);
  - R10's target is chosen by hash;
  - R12's partner is the highest title cosine with a different answer;
  - `floors` exits 1 when a floor fails.
  - Run: `pytest experiments/tests/test_build_workload_v2.py -q`; `make test`
  - Pass: all pass.
  - Result: `build_workload.py` gained the v2 path (`V2Plan`, R10 `retarget` tasks, R11 in `cell_sources` and `check_row`, R12 `r12_*` with a token title cosine, R13 `para_kinds` and `d2_assignments`, the pinned split, `Layout`, `floors [--dry]`, `author-sheet --n`), and the Makefile passes `N=`; `test_build_workload_v2.py` has 49 tests (47 pass, 2 skip until `rules-v2.md` exists), 14 of 14 mutations of the new code make them fail, `make test` 1617 passed + 2 skipped, `make lint` clean, `test_build_workload.py` unchanged (106 pass); the end-to-end test found `author_candidates` missing `far2` (fixed); 2 tests of batch A's new `test_dataset_option.py` were rewritten because v2 commands are no longer refused.
- [x] 5.2 Copy `data/v1-draft/workload/model-layer.jsonl` to `data/v2-draft/workload/`.
  - Run: `DV make workload-status`
  - Pass: `v1`'s tasks show as done, and only new tasks are open (counts in `Result:`).
  - Result: copied by `cp -p` (sha256 `c21c7ede…` equal, 4,063 rows); `DV make workload-status` gives label 1340/2593, name 152/277, natural 232/436, policy 174/269, relabel 22/22, write not open, check blind 954/954 and swap 74/74; all 4,063 `v1` tasks are done and none is open, the 1,677 open tasks are label 1,253, natural 204, name 125 and policy 95, all on the five new departments (18 of `v1`'s 40 relabel rows are no longer targets, because the hash picks 40 of all 2,593).
- [x] 5.3 The dry count: `python3 experiments/scripts/build_workload.py floors --dataset v2 --dry > E/floors-dry.txt`.
  It projects the per-split strata from `v1`'s queries and the open tasks, under candidate R12/R13 constants, and
  projects R11's real-wording share.
  - Pass: the chosen constants clear every floor of done condition 5 by about 10 %.
  - Result: constants `V2_FAR_PARAPHRASES_PER_SEED` 3, `V2_D_PRODUCT_STRIDE` 1, `V2_D_PER_PRODUCT` 2, `R12_PARTNERS` 6, `R12_PAIRS_PER_LEAF` 30 project validation A 827, B-within 204, C 165, D 145, B-cross 62 and test A 867, B-within 227, C 148, D 150, B-cross 65 (floors plus 10 %: 440, 165, 110, 66, 55), total 2,859 (1,274 `v1` + 1,585 new; range 2,700 - 3,300; it falls under 2,700 if the new products yield 14 % fewer seeds than `v1`'s); **one projection fails and no R12/R13 constant moves it: the real-wording share of the policy A and C queries is 0.371 against 0.5** (`v1` 57 of 171, new ordinary cells at `v1`'s 0.386 fit rate), so `floors --dry` exits 1; a projection, not a measurement.
- [x] 5.4 Write `docs/work/2026-11-15-corpus-v2/rules-v2.md`: `v1`'s `rules.md` word for word, then R10–R13, the
  constants from 5.3, and the read rule (`N` = 60).
  - Result: `rules-v2.md` is 419 lines, `v1`'s 288 byte for byte (`cmp` equal) and then §11 constants and floors, §12 R10 (v2) - R13, §13 split, floors check and the read (`N` = 60, 7 from the first six departments in hash order and 6 from the other three), §14 details fixed here; v1's own R10 keeps its name and the new one is "R10 (v2)"; the file is untracked, not committed; its 2 tests (constants stated, v1 text first) now run, 51 pass.
- [x] 5.5 🔁 Commit `rules-v2.md`. The main session does it, with the author's leave of 2026-11-15: this one file, no
  push. Record the commit hash and time in `E/rules-commit.txt`.
  - Pass: no `v2` sheet exists yet.
  - Result: committed `79fcfe4` at 2026-11-15T21:11:55+07:00, this one file, no push; `E/rules-commit.txt`; no `v2` sheet existed.
- [x] 5.6 Round `label`: `DV make workload-sheets ROUND=label OUT=<scratch>`; write the rows by `rules-v2.md`;
  `DV make workload-import IN=<rows> MODEL=<the session's model id>`. Repeat until the round is empty.
  - Pass: 0 open `label` tasks, and every import passed.
  - Result: 1,695 tasks done in 19 sheets (16 + 3 for the 18 relabel tasks that opened after), 1,695 rows imported as `claude-opus-5-5` (label 1,253, name 125, natural 204, policy 95, relabel 18), 1 reject fixed (a short name with a word not in the title); `workload-status`: label 2593/2593, name 277/277, natural 436/436, policy 269/269, relabel 40/40.
- [x] 5.7 Round `write`, the same way: R3, R4, R5, R6 with R12, R7 with R11, R8 with R13, and R10.
  - Pass: 0 open `write` tasks.
  - Result: 1,446 tasks done in 22 sheets, 1,446 rows imported as `claude-opus-5-5` (seed 314, para 717, lookalike 95, d 226, cell 78, retarget 16), 0 rejects, no new task opened; `workload-status`: write cell 152/152, d 295/295, lookalike 219/219, para 1197/1197, retarget 16/16, seed 664/664; check now open (blind 954/2080, swap 74/709).
- [x] 5.8 Round `check`, the same way: the blind relabel, where a disagreement drops the query.
  - Pass: 0 open; the dropped count is in `Result:`.
  - Result: 1,761 tasks in 16 sheets imported as `claude-opus-5-5` (blind 1,126: 960 answerable; swap 635: 80 different, 145 same, 410 not answerable), 0 rejects, no task opened, `workload-status` check blind 2080/2080, swap 709/709; dropped on the new departments (the build's `construct` count, minus `v1`'s `build.md`): 18 spec seeds (82 spec queries and 17 swaps with them), 9 lookalikes, 8 natural pairs, 3 unanswerable seeds (3 paraphrases with them), 0 paraphrases, and R12 dropped 106 pairs with no partner answering differently; helpers in `E/scripts/` (`sheet.py`, `cview.py`, `mkcheck.py`, `run_check.sh`).
- [x] 5.9 The embedding (`nomic-embed-text` only; pressure check first; `citable: no`).
  - Run: `DV make workload-embed`
  - Pass: every query has a vector.
  - Result: pressure 1 (green) before and after; 2,762 vectors (one per built query) in `data/v2-draft/workload/vectors.json` (sha256 `e4c321ed…`), 52 s, only `nomic-embed-text` loaded (Ollama 0.33.2, native).
- [x] 5.10 Build and check.
  - Run: `DV make workload-build && DV make workload-verify`;
    `python3 experiments/scripts/build_workload.py floors --dataset v2 > E/floors.txt`
  - Write `E/v1-fields-diff.txt`: for each `v1` `qa_id`, its split, question, `product_id`, `doc_ids`,
    `cluster_id`, `stratum` and `pair_of`, against `data/workload-v1.json`. Write `E/bcross-reach.md`.
  - Pass:
    - `floors` exits 0;
    - 2,500–3,300 queries, every one with a `product_id`;
    - the diff shows only the 16 R10 queries;
    - the first sheet's time is later than `E/rules-commit.txt`'s.
  - If a floor fails, 🔁 stop and report. A constant changed after sheets were read is a deviation for the author.
  - Result: built through Phase 14 (the R12 unit merge, design §4): `workload-build` and `workload-verify` pass, 2,762 queries (validation 1,387, test 1,375), each with a `product_id`, the `v1` diff shows only the 16 R10 queries, the rules commit precedes the first sheet and import; `floors` exits 1 on three shortfalls **accepted by the author (design §4, 2026-11-16) as measured, not tuned**: B-cross 26 / 29 against 50, reach 1 / 1 against min(20, corpus max 4), real-wording 87 / 336 = 0.259 against `v1`'s 57 / 171; every other floor passes (`E/floors.txt`, `E/v1-fields-diff.txt`, `E/bcross-reach.md`).
- [x] 5.11 🔁 The read of 60 queries.
  - `DV make workload-author-sheet N=60`.
  - The main session's fresh agent marks the sheet against `rules-v2.md`.
  - `DV make workload-author-score` writes `E/read-60.md`.
  - A row that breaks a rule is re-done through import (never repaired), and 5.10 runs again.
  - Pass: every break is fixed or dropped (done condition 6).
  - Result: a fresh agent marked the 60 rows (para 31, seed 9, lookalike 9, d 5, cell 4, swap 2); `E/read-60.md`: 4 break their rule (3 far paraphrases of new departments that keep the seed's order, 1 lookalike that changed more than a few words) and 1 is not a shopper's question; the three paraphrases are dropped after the split (`V2_READ_DROPS`, Phase 15), the lookalike is a `v1` row, kept and answered (design §4); the workload is 2,759 queries.

## Phase 6 — Index, gate, freeze (design §3.7)

- [x] 6.1 Ingest (pressure check first; `citable: no`).
  - Run: `DV make ingest && DV make docmeta`
  - Pass: the chunk count is in `Result:`, about 1,100.
  - Result: pressure 1 (green) before and after both; `DATASET_VERSION=v2 make ingest` exit 0: 302 docs, **997 chunks** in `idx:corpus` (about 1,100 was the plan's guess; `v1`'s 539 chunks for 164 files scales to 993), epoch advanced to 3; `make docmeta` exit 0: 302 categories, 277 title vectors, 0 stale keys; only `nomic-embed-text` loaded.
- [x] 6.2 Gate run 1: `DV make gate-corpus WORKLOAD=data/workload-v2.json REPORT=data/v2-draft/gate/run1/report.json RETRIEVAL_OUT=data/v2-draft/gate/run1 VECTORS=data/v2-draft/workload/vectors.json`
  (pressure check first).
  - Result: pressure 1 (green) before and after, 113 readings in the gate, 0 not green; exit 0, `passed` true, all five criteria pass (G1 69 pairs against 50, scoped validation 40 and test 29), snapshot digest `2d4cfd60…`, tree clean at `8cc631b`, query vectors 0 of 2759 differ from the file, stage 2 took 246 s; the Makefile's variables took `DATASET_VERSION=v2` as the plan assumed (`VERSION` follows it); report and two retrieval files in `data/v2-draft/gate/run1/`.
- [x] 6.3 A fresh ingest (`DV make ingest`), then gate run 2 with the `run2` paths, as `v1`'s freeze did.
  - Result: pressure 1 (green) before and after both; `DATASET_VERSION=v2 make ingest` exit 0 (302 docs, 997 chunks, epoch 4); gate run 2 exit 0, `passed` true, 113 readings, 0 not green, stage 2 took 249 s, snapshot digest `2d4cfd60…` again, tree clean; report and two retrieval files in `data/v2-draft/gate/run2/`.
- [x] 6.4 `E/gate-compare.txt`: every count and digest of the two reports.
  - Pass: they are equal; G2–G5, W and S pass; G1's result is in `Result:`.
  - If G1 fails, add a `v2` allowance beside `v1`'s `ACCEPTABLE_VERSION`, in new code with a new test (the `v1`
    constant is unchanged), named by ADR-035 (9.1).
  - Result: `E/gate-compare.txt` (script `E/scripts/gate_compare.py`): of all fields in the two reports only `stage2_seconds` differs (246.4 against 249 s, a timing, not a count); snapshot digest, chunk digest `1f57f648…`, stored-vector digest `369b7a29…`, model digest, 305 file hashes, 997 chunks, both retrieval exports (validation `97e8aa5e…`, test `80ad2550…`), K and capacity are all equal; G1 **passes** (69 pairs against 50, so no `v2` allowance is needed and no code was written), G2 to G5, W and S pass in both runs.
- [x] 6.5 `DV make corpus-freeze RUN1=data/v2-draft/gate/run1/report.json RUN2=data/v2-draft/gate/run2/report.json`
  - Pass: `data/v2-freeze.json` holds the digests and, for each split file, `K` and `round(0.25 × K)`.
  - Result: `data/v2-freeze.json` written after 16.1-16.2 (sha256 `721d1c49…`); snapshot digest `2d4cfd60…` (305 files), chunk digest `1f57f648…` (997 chunks), probe flags `f9fc195e…`, workload manifest `247c4d03…`; K / capacity whole 2,759 / 690, validation 1,385 / 346, test 1,374 / 344; no known failure, all criteria pass; the file is untracked, not committed.
- [x] 6.6 The live checks (pressure check first).
  - Run: `DV make corpus-index-check`, `DV make corpus-verify`, `DV make seam-check`
  - Pass: all three pass (done condition 8).
  - Result: pressure 1 (green) before each of the three and after `seam-check`; `DV make corpus-index-check` PASS (997 chunks, ids, texts, vectors and model digest equal the record); `DV make corpus-verify` PASS (305 files, 997 chunks, embedding model and retrieval config); `DV make seam-check` PASS (texts aligned with chunk_ids on L1-L3, splice fired, shift rejected; epoch 4; the server stopped, nothing on :50052); only `nomic-embed-text` loaded.

## Phase 7 — References and the update set (design §3.7)

- [x] 7.0 Make `judge_references` build `v2`'s two sets (design §3.7; found missing in batch A, added 2026-11-15).
  Runs in batch D: code, no model.
  - `build` accepts `--split test` under `--dataset v2` only; `v1` stays validation-only.
  - `build` gains `reuse_from` (Makefile `REUSE_FROM=`). For a pair whose `v1` row has the same `qa_id`, question,
    `product_id` and `gold_doc_ids`, the `v1` row and its answer file are copied byte for byte and the writer is not
    called. Every other pair is written as now. The set is still written whole, through `.partial`.
  - `version.json` records the reused count and the `v1` set's `index.jsonl` sha256.
  - New tests in `experiments/tests/test_judge_references_v2.py`:
    - a matching pair is copied byte for byte, and the writer is not called for it;
    - a pair whose question or gold changed is written new;
    - `--split test` is refused for `v1` and accepted for `v2`.
  - Run: `pytest experiments/tests/test_judge_references_v2.py -q`; `make test`
  - Pass: all pass.
  - Result: `judge_references.py` gained `load_reuse_set`, `reusable` and `build(..., reuse_from=)` (a matching row and its answer file copied byte for byte, the writer not called, the set read before anything is written, `version.json` gets `reused` and `reuse_from_index_sha256` only when `reuse_from` is given), `--reuse-from`, and `--split test` for `v2` only (`v1` exits 2 as before); the Makefile passes `REUSE_FROM=`; `test_judge_references_v2.py` has 15 tests, 10 of 11 mutations make them fail (the survivor is the qa_id compare in `reusable`, redundant because the row is found by qa_id), `make test` 1634 passed, `make lint` clean; `judge-references` was not run (it loads a model); v1's set `version.json` writer block equals `reference-writer-v1.json` today.
- [x] 7.1 The validation set, with reuse (the writer loads; the generator is unloaded; pressure check first;
  `citable: no`).
  - Run: `DV make judge-references SPLIT=validation REUSE_FROM=experiments/references/validation`
  - `E/reuse.txt` lists every reused `qa_id`, with the sha256 of its `v1` and `v2` answer files (equal).
  - Result: 16:12–17:41, exit 0, pressure 1 at start and **2 (yellow) from 16:13** (allowed, `citable: no`);
    1,385 references, `index.jsonl` sha256 `7f2403b1…`; 606 reused, all 606 answer files equal (`E/reuse.txt`,
    `E/scripts/reuse_list.py`, exit 0), and the rule count equals `version.json`'s `reused`; 150 of 1,297
    answerable references decline. 9 changed policy rows (question and product_id changed by R10, same policy
    evidence) were written again and got v1's text, so v1's content hash: not copied, listed in `E/reuse.txt`.
- [x] 7.2 The test set, all new (pressure check first; `citable: no`).
  - Run: `DV make judge-references SPLIT=test`
  - Result: 17:41–20:11, exit 0, pressure **2 (yellow)** at start and through (allowed, `citable: no`; kept by the
    author, design §4); 1,374 references, `index.jsonl` sha256 `506d96ff…`; 114 of 1,244 answerable references
    decline. Pressure over 7.1–7.2: 62 readings at 1, 177 at 2, none at 4 (`E/pressure-refs.log`).
- [x] 7.3 `DV make judge-gold-check SPLIT=validation` and `SPLIT=test`.
  - Pass:
    - the reference count equals `K` per split;
    - no query whose question or gold changed carries a `v1` reference (checked against `E/reuse.txt`).
  - Result: both exit 0, `judge-gold-check: ok` (`E/gold-check-{validation,test}.txt`); `index.jsonl` rows and
    `version.json` `references` are 1,385 and 1,374, equal to `K`; the test set reuses nothing (`v1` has no test
    references); validation's 606 copies are exactly the rule's rows, and the 9 equal hashes are re-writes (`E/reuse.txt`).
- [x] 7.4 `DV make update-set-probe > E/update-set-probe.txt`
  - Pass: every edited chunk is retrieved by at least 5 clusters, or the shortfall is listed for ADR-035.
  - Command as run (main session, 2026-11-16): the target needs `OUT=` and has no workload pass-through (it probes
    `v1`'s validation file), so the script is called with its own flag, after F2 (embedding model only; pressure first):
    `DATASET_VERSION=v2 python3 experiments/scripts/update_set.py probe --out E/private/probe-v2.json --workload data/workload-v2-validation.json`,
    then `python3 E/scripts/update_set_clusters.py --probe E/private/probe-v2.json --workload data/workload-v2-validation.json --set data/update-set-v1.json > E/update-set-probe.txt`.
    Golden: the counter on item 4.4's `v1` probe gives 20 of 20 at ≥ 5 clusters, as that trail said (`E/update-set-clusters-v1.txt`).
  - Result: 20:13, pressure 2 before and after (`citable: no`), only the writer and `nomic-embed-text` loaded; 1,385
    queries probed; counter exit 0: **20 of 20 edited chunks at ≥ 5 clusters**, minimum 5 (five chunks at 5, `v1` three);
    policy chunks lose clusters to the new policy documents. No shortfall; written into ADR-035.

## Phase 8 — The end-to-end run (`citable: no`)

- [x] 8.1 The replay.
  - `make cache-reset`, then a pressure check.
  - In one shell: `RUN_ID=$(date +%Y-%m-%dT%H-%M-%S)_cfg4_v2-smoke-explore CONFIG_ID=4 MUTATION=off SUPPORT_GATE=off LANE_SIGMA_HI=0.20 REUSE_TAU=0.85 CACHE_CAPACITY=<the v2 validation capacity> SCOPE_ARM=off DATASET_VERSION=v2 make dev 2>&1 | tee E/private/gateway-v2.log`
  - In another: `DV make replay SPLIT=validation 2>&1 | tee E/private/replay-v2.log`.
  - Sample pressure each minute to `E/pressure-v2.log`, and stop the gateway with `kill -INT` on its binary.
  - Pass: every query is sent; 0 shed; no `THIS RUN IS INCOMPLETE`; the last `gateway:` line is
    `gateway: run ended cleanly`; pressure is never 4.
  - Result: RUN_ID `2026-11-16T20-16-46_cfg4_v2-smoke-explore`, 20:16:52-20:54:06; `cache-reset` first (corpus 997 keys intact), pressure 1 at start, 37 one-minute samples at 1, one at 2 (20:48), none at 4 (`E/pressure-v2.log`, `citable: no`); 1,385 of 1,385 sent (0 skipped), 860 MISS, 525 TIER2_HIT, 0 TIER1_HIT, 0 shed, 0 write-backs discarded; no `THIS RUN IS INCOMPLETE`; SIGINT on the gateway binary, last `gateway:` line is `run ended cleanly`; the rag.server and `make dev` ended with it, nothing left on :8080 or :50051; `gateway/` and `rag/src` clean; logs in `E/private/`.
- [x] 8.2 The manifest.
  - Run: `DV make run-manifest RUN_ID=<run> GATEWAY_LOG=E/private/gateway-v2.log SPLIT=validation && DV make run-manifest-check RUN_ID=<run> GATEWAY_LOG=E/private/gateway-v2.log`
  - Pass: `admissible: true`, and the manifest's corpus is `v2` with `data/v2-freeze.json`'s digest.
  - Result: pressure 1 before `run-manifest` (both models loaded, `citable: no`); `run-manifest-check: ok` (exit 0, with the gateway log); `admissible: true` (rule_6, rule_10, rule_12, i9 all true), arms config 4 / mutation off / support_gate off / mixed_lane off / scope_arm off, `corpus.dataset_version` v2 and `snapshot_digest` `2d4cfd60…` equal to `data/v2-freeze.json`'s, workload `data/workload-v2-validation.json` K 1,385 and capacity 346, records 1,385 (860 MISS, 525 TIER2_HIT), `gateway.dirty` false at `6a9dee4`, manifest sha256 `67f96612…`.
- [x] 8.3 The judge (generator unloaded; pressure check first).
  - Run: `DV make judge RUN_ID=<run>`
  - Pass: `judge/` is written, and its `reference_set_sha256` is the `v2` validation set's.
  - Result: the generator was unloaded first (`ollama stop qwen3.5:2b-q4_K_M`, Ollama left running); pressure 1 at the start and 1 or 2 in all 28 readings, never 4 (`citable: no`); `judge-v1` exit 0, 20:55-21:28 (2,004 s wall), `judge/` written: 1,385 records and verdict keys, CORRECT 801, INCORRECT 584, UNPARSED 0, `rates_reportable` true; by cache MISS 860 and TIER2_HIT 525 all judged; layers retrieval 41, generation 311, inherited 146, reuse 86, undecided 0; re-judge of 30 keys, 0 flips; `reference_set_sha256` `7f2403b1…` equals `shasum -a 256 experiments/references/v2/validation/index.jsonl`; the judge log is in `E/private/judge-v2.log`.
- [x] 8.4 The readers.
  - Run: `make point-metrics RUN_ID=<run> WORKLOAD=data/workload-v2-validation.json > E/point-v2.json`;
    `make reuse-oracle RUN_ID=<run> WORKLOAD=data/workload-v2-validation.json > E/oracle-v2.json`
  - Pass: `point_metrics` names the split `validation`; both joins are complete.
  - Result: both exit 0 (no model; `citable: no`); `E/point-v2.json` names `workload.split` `validation` (`data/workload-v2-validation.json`), `join` 1,385 of 1,385, `admissible` true; hits 525 of 1,385 (0.3791), a′ judged 90 / 525 = 0.1714 (E 354, corrected 0.1331), M08 judged 241 / 525 = 0.4590, M20 343 / 860 = 0.3988; `E/oracle-v2.json` join 1,385 of 1,385, 0 not served, S 578, H 525, TP 452 (recall 0.782, precision 0.861), 126 false misses, 73 label false hits; both files hold counts only.

## Phase 9 — Records (design §3.7)

- [x] 9.1 ADR-035 in `docs/decisions.md`, with its index row and amendment notes on the rows of ADR-002, ADR-011,
  ADR-012, ADR-013 and ADR-014/015. It covers:
  - `v2`, its departments, the quota, the policy set and R10–R13;
  - the noise-floor assumption;
  - the two reads not being independent;
  - the update-set probe;
  - G1's result (and the allowance, if 6.4 needed it);
  - its `Invalidates:` line, as in §2.
  - Result (not ticked): ADR-035 is written (`docs/decisions.md` line 2645 to the end, with its index row and amendment notes on the rows of ADR-002, ADR-011, ADR-012, ADR-013, ADR-014 and ADR-015); every part above is complete except the update-set probe, which is the one line `TODO(7.4): update-set probe result`, to be filled when step 7.4 runs; the test-set reference count is not stated.
  - Result (main session, 2026-11-16, after 7.4): the update-set line is filled (20 of 20 at ≥ 5 clusters), the test-set count and both gold checks added to the references bullet, and the index row's "waits for 7.4" clause removed; no `TODO(7.4)` left.
- [x] 9.2 `docs/data-card.md`: a `v2` section with its own source table; the `v1` table is unchanged. Update the
  status line.
  - Result: status line v0.9, a pointer under the two-corpora box, §7's "Applies to `v1` only" now "`v1` and `v2`" (G1-G5 wording matches `E/gate-compare.txt`), and a new §8 (sizes, nine-leaf source table, selection, 13 policy documents, workload, gate and freeze, limitations); the six-row `v1` table is untouched and `pytest experiments/tests/test_build_pqa.py -q -k data_card` passes (2 passed).
- [x] 9.3 `docs/contracts/interfaces.md`: v0.38, the §I `corpus` path (`data/{dataset_version}-freeze.json`).
  - Result: header and "Current version" now v0.38 (2026-11-16), the §I `corpus` row and the `workload` row (same freeze file) read `data/{dataset_version}-freeze.json`, and a v0.38 changelog row after v0.37; nothing else changed.
- [x] 9.4 Makefile: `DATASET_VERSION ?= v2`, plus any help line that names the default.
  - Run: `make verify`
  - Pass: no FAIL.
  - Result (not ticked, stopped 2026-11-16 21:31): the Makefile edit is in place (`DATASET_VERSION ?= v2`, the `ingest` help line, and two comments); `make verify` exit 2 (`E/verify-g2.txt`): lint, go and 109 rag tests pass, experiments 1,665 passed and **1 failed**, `test_scope_contract.py::test_build_on_the_real_corpus_gives_every_document_a_category` (it asserts `v1`'s 164 documents, `docmeta.build()` reads `DATASET_VERSION` from the environment, which the Makefile exports, so it now sees `v2`'s 302); the same file passes 34 of 34 with `DATASET_VERSION=v1`; the test existed at `6b452ab` and is unedited; waiting for the main session.
  - Result (main session, after Phase 17): ticked; `make verify` exit 0 with the `v2` default (`E/verify-p17.txt`).
- [x] 9.5 Entry 19 in `docs/preregistration.md` (append-only, its heading time from `date "+%Y-%m-%d %H:%M %z"`):
  - the `v2` digest, `K` and capacity;
  - the sha256 of `point_metrics.py` and of any other entry-pinned file that changed;
  - the reason: "the split names of `v2`; counting unchanged".
  - Pass: every sha256 in it equals its file's current hash.
  - Result (main session, 21:45 +0700): Entry 19 appended; its 4 file hashes (`v2-freeze.json` `721d1c49…`, `point_metrics.py` `16830081…`, both `v2` reference `index.jsonl`) equal the files, and the snapshot digest equals the freeze's; the only pinned file that changed since its entry is `point_metrics.py` (2 lines in `SPLIT_FILES`, Entry 9 pinned `ddc1ccca…`, equal to `6b452ab`'s); Entries 9–14 still hash to `entries-9-14.sha` (`5e6dc968…`).

## Phase 10 — Run every done condition (design §1, numbered the same)

- [x] 10.1 Done condition 1: `make verify`; `git diff --stat 6b452ab -- rag/tests experiments/tests gateway`
  - Result: `make verify` exit 0, 109 rag + 1,667 experiments passed, 0 FAIL, 0 SKIPPED (`E/h/10.1-verify.txt`); against `6b452ab` the tests show 5 `A` and 1 new untracked file (`test_docmeta_v2.py`), no `M` (`E/h/10.1-testdiff.txt`).
- [x] 10.2 Done condition 2: `make corpus-verify DATASET_VERSION=v1`; `shasum -a 256 -c E/v1-hashes.txt`
  - Result: `corpus-verify` v1 PASS (167 files, 539 chunks); `v1-hashes.txt` 179 of 179 OK.
- [x] 10.3 Done condition 3: `E/containment.txt`; `data/pqa-manifest-v2.json` pins and parse rates.
  - Result: `E/containment.txt` 164 of 164 `v1` files equal in `data/v2`; 9 departments, 38 × 4 and 25 × 5 products; `DV make pqa-verify` exit 0, 15 sources and 15 interim files match `pqa-manifest-v2.json`; every leaf parses (lowest rate 0.99999).
- [x] 10.4 Done condition 4: `DV make policy-check`; `E/policy-read.md`, every finding closed.
  - Result: `DV make policy-check` exit 0, G5 PASS (7 families, 25 of 25 clean); `E/policy-read.md` findings closed in batch B.
- [x] 10.5 Done condition 5: `build_workload.py floors --dataset v2` exits 0; `DV make workload-verify`;
  `data/workload-v2.json` holds 2,500–3,300 queries, each with a `product_id`; `E/v1-fields-diff.txt`;
  `E/bcross-reach.md`; `E/rules-commit.txt` against the first sheet's time.
  - Result: `floors` exits 1 on exactly the three accepted lines (B-cross 26 / 29 < 50, reach 1 < 4, real wording 0.259 < 0.333; design Status line and §4) and on nothing else; `workload-verify` PASS; 2,759 queries, 0 without `product_id`; the evidence files as ticked in Phase 5.
- [x] 10.6 Done condition 6: `E/read-60.md`.
  - Result: `E/read-60.md`: 4 of 60 break; 3 dropped (`V2_READ_DROPS`), the `v1` lookalike kept and answered (§4).
- [x] 10.7 Done condition 7: `E/gate-compare.txt`; `data/v2-freeze.json`.
  - Result: `E/gate-compare.txt`: only `stage2_seconds` differs (246.4 / 248.7); `data/v2-freeze.json` holds the digests and K / capacity 2,759 / 690, 1,385 / 346, 1,374 / 344.
- [x] 10.8 Done condition 8, in green only (pressure check first): `DV make ingest`; `DV make docmeta`;
  `DV make corpus-index-check`; `DV make seam-check`.
  - Result: 21:45–21:47, pressure 1 (green) before and after each; ingest 302 docs, 997 chunks, epoch 5; docmeta 302 categories, 277 title vectors; `corpus-index-check` PASS; `seam-check` PASS (`E/dc8.txt`).
- [x] 10.9 Done condition 9: reference counts against `K`; `E/reuse.txt`; `DV make judge-gold-check`.
  - Result: 1,385 and 1,374 references, equal to K; `E/reuse.txt` exit 0; `judge-gold-check` ok on both splits (`E/h/10.9-*`).
- [x] 10.10 Done condition 10: `DV make run-manifest-check RUN_ID=<run> GATEWAY_LOG=E/private/gateway-v2.log`;
  `judge/summary.json`; `E/point-v2.json`; `E/oracle-v2.json`.
  - Result: `run-manifest-check: ok` for `2026-11-16T20-16-46_cfg4_v2-smoke-explore`; `judge/summary.json` 1,385 verdicts, 0 unparsed, the `v2` set's hash; `E/point-v2.json` and `E/oracle-v2.json` joins 1,385 / 1,385.
- [x] 10.11 Done condition 11: `make point-metrics RUN_ID=2026-11-01T21-17-56_cfg4_judgecost` → 0.1971;
  `awk '/^## Entry 15/{exit} /^## Entry 9 /{p=1} p' docs/preregistration.md | shasum -a 256` equals
  `docs/work/2026-11-14-sweep-preregistration/evidence/entries-9-14.sha`; Entry 19 is present.
  - Result: the bare command stops (the `v2` default reaches `WORKLOAD`; §4); `DATASET_VERSION=v1 make point-metrics RUN_ID=2026-11-01T21-17-56_cfg4_judgecost` gives 22 / 80 / 94 → 0.1971 (`E/h/10.11-point-golden-v1.txt`); Entries 9–14 hash equal; Entry 19 present.
- [x] 10.12 Done condition 12: read ADR-035, the `v2` section of `data-card.md` and `interfaces.md` v0.38;
  `pytest experiments/tests/test_build_pqa.py -q -k data_card` passes.
  - Result: the main session's targeted read: the counts, digests and floors in ADR-035 and `data-card.md` §8 match the evidence, no machine name, `interfaces.md` v0.38 §I reads `data/{dataset_version}-freeze.json`; data-card tests 2 passed. The author's own read of ADR-035 is still due before `/done`.

## Phase 11 — Replace the two departments that failed the terms step (3.1; the author, 2026-11-15)

`wearables` and `apparel` have no primary warranty source by `v1`'s maker rule (`E/terms-v2.md`). By 3.1 and design
§3.3 they are dropped and the next candidates are tried. Batch B2; network, no model.

- [x] 11.1 Drop `wearables` and `apparel`: their leaves leave `V2_NEW_LEAVES` and `V2_PROBE_PINS`. Their raw files
  stay on disk, unpinned. Record the drop and its reason in `E/department-probe.md`.
  - Result: 4 leaves (`smartwatches`, `activity_&_fitness_trackers`, `fashion_sneakers`, `jeans`) removed from `V2_NEW_LEAVES` and from both `V2_PROBE_PINS` tables by exact-match edit (7 leaves left, 7 + 7 pins); raw files untouched; the drop and reason are in `E/department-probe.md`.
- [x] 11.2 2.1–2.2 for `home-security`, then `monitors`, in that order, by the same rule.
  - Pass: both pass → 11.3. If either fails, 🔁 stop and report: the candidates are used with fewer than six (§3.9).
  - Result: both pass: `home-security` 91 eligible (`home_security_systems` 40, `dome_cameras` 51), `monitors` 106 (`monitors` 77, `video_projectors` 29); 4 files fetched, size equals Content-Length (203,914,292 · 319,608,519 · 281,321,641 · 243,675,719), pins by `count_pins.py`, builder Stops 0-3 passed; counts in `E/department-probe.md`.
- [x] 11.3 2.3–2.4 again for the six departments: pins, `DV make pqa-build`, the new leaves' `V2_PROBE_PINS`, and
  `test_select_pqa_v2.py` and `test_dataset_option.py` (both new in this task) updated to the six.
  - Run: `DV make pqa-build`; `DV make pqa-verify`; `make verify`; `git diff --stat 6b452ab -- rag/tests experiments/tests gateway`
  - Pass: every file passes its checks; no FAIL; the diff lists new files only; the dry draw gives 302 products, and
    `v1`'s six leaves draw as `v1`.
  - Result: `V2_NEW_LEAVES` and `V2_PROBE_PINS` hold the final 11 leaves of the six departments (cameras, mattresses, gaming, tablets, home-security, monitors); `pqa-build` passed Stops 0-3 on 17 leaves (manifest sha256 `e53164d8…`), `pqa-verify` passes, the six `v1` entries equal `v1`'s, `v1-hashes.txt` 179 of 179 OK; `make verify` exit 0 (109 + 1569 passed, no FAIL or SKIPPED; 3 tests changed or added, all in the new test files), test diff against `6b452ab` empty (3 new files only); dry draw: 302 products, no fallback, 0 duplicates, `v1`'s six leaves draw as `v1` (phones 38, laptops 38, electronics 38, furniture 38) and each new department 25 (cameras 13+12, mattresses 13+12, gaming 13+12, tablets 25, home-security 13+12, monitors 13+12); `pqa-select` not run.

## Phase 12 — Drop `home-security` (3.1; the author, 2026-11-15)

`home-security`'s maker, HDView, has no primary warranty source (`E/terms-v2.md`). The nine candidates are used up,
and the author accepted 9 departments. Runs first in batch C; no network, no model.

- [x] 12.1 Drop `home-security`: its leaves leave `V2_NEW_LEAVES` and `V2_PROBE_PINS`; raw files stay on disk,
  unpinned. Record the drop and its reason in `E/department-probe.md`.
  - Result: `home_security_systems` and `dome_cameras` removed from `V2_NEW_LEAVES` and both `V2_PROBE_PINS` tables by exact-match edit (9 leaves of 5 departments left); raw files untouched; the drop and reason are appended to `E/department-probe.md`.
- [x] 12.2 Rebuild for the five departments: `DV make pqa-build`, and `test_select_pqa_v2.py` and
  `test_dataset_option.py` (new in this task) updated to five; the freeze's policy minimum becomes 12 + 2 × 5 = 22.
  - Run: `DV make pqa-verify`; `make verify`; `git diff --stat 6b452ab -- rag/tests experiments/tests gateway`;
    `python3 -I E/scripts/dry_select.py`; `python3 -I E/scripts/dup_check.py`
  - Pass: no FAIL; the diff lists new files only; the dry draw gives 277 products, 0 drawn twice, and `v1`'s six
    leaves draw as `v1`.
  - Result: `pqa-build` passed Stops 0-3 on 15 leaves (manifest sha256 `117e9045…`), `pqa-verify` passes, the six `v1` entries equal `v1`'s, `v1-hashes.txt` 179 of 179 OK; two test files updated to five (277, policy minimum 22; the pins test names the two dropped leaves, 9 pins); `make verify` exit 0 (109 + 1569 passed, no FAIL or SKIPPED, `E/verify-batch-c-12.txt`); test diff against `6b452ab` empty (3 new files only); dry draw 277 products (38 x4, 25 x5), 0 drawn twice, `v1`'s six leaves draw as `v1`.

## Phase 13 — Batch D's decisions (design §4; the main session, delegated, 2026-11-15)

Batch D2; code, no model. Runs before 5.5 commits `rules-v2.md`.

- [x] 13.1 The real-wording floor: `floors` checks the policy A and C share against `v1`'s 57 / 171 over the whole
  workload (a named constant), and prints it per split. `E/floors-dry.txt` is written again.
  - Run: `python3 experiments/scripts/build_workload.py floors --dataset v2 --dry > E/floors-dry.txt`
  - Pass: exit 0; the total is inside 2,500–3,300.
  - Result: `REAL_WORDING_V1 = (57, 171)` replaces `REAL_WORDING_MIN` and is compared exactly (`real_share_holds`), `TOTAL_RANGE` is (2500, 3300), the share is printed per split in `floors` and in the dry count (the whole gates, the splits do not); `floors --dry` exits 0 with the total 2,859 and a projected share of 125 of 336 = 0.371 against 0.333 (validation 0.360, test 0.383); R13's constants are as before; no old range or 0.5 is left in `build_workload.py`; the floor tests of `test_build_workload_v2.py` were updated and 2 added, 5 of 5 mutations (the 57 / 171 constant, the exact compare, the gate, both ends of the range) are caught.
- [x] 13.2 R10's pairs share one product: the two sides of a pair hash the pair's smaller `qa_id`. A test in
  `test_build_workload_v2.py` shows both sides of a pair get one product, and an unpaired query keeps its own hash.
  - Result: `retarget_pick_id` gives the smaller `qa_id` of a pair (a `pick` field in the task context) and `retarget_tasks` hashes it; 3 new tests show the 8 pairs of the fixture take one product each (both laptops are used across pairs), an unpaired `Cell` keeps its own id, and the built pairs name one `product_id`; the 3 mutations of the rule (own id, larger id, unpaired constant) are caught.
- [x] 13.3 `judge_references` refuses a reuse set whose `version.json` `reference_writer` block differs from
  `experiments/judge/reference-writer-v1.json`. A test in `test_judge_references_v2.py` shows the refusal.
  - Result: `pinned_writer_block` and a writer check in `load_reuse_set` (a differing, missing or absent `reference_writer` block, or a missing `version.json`, refuses before anything is written); 8 new tests (4 changed fields, a missing block, a missing file, the pinned block, and v1's real set, which passes), the 3 mutations are caught; v1's own set is made by the pinned writer.
- [x] 13.4 `rules-v2.md` states 13.1's floor, 13.2's pair rule and the total range 2,500–3,300; `v1`'s part stays
  byte-equal to `v1`'s `rules.md`.
  - Run: `make verify`; `git diff --stat 6b452ab -- rag/tests experiments/tests gateway`; the `cmp` of `v1`'s part
  - Pass: no FAIL; the diff lists new files only; `cmp` equal; no `v2` sheet exists.
  - Result: `rules-v2.md` states `REAL_WORDING_V1` 57 - 171 and the two changed numbers of condition 5, the pair rule of R10 (v2) and the range 2,500 - 3,300, and v1's 288 lines are `cmp` equal; `make verify` exit 0 (109 + 1645 passed, none skipped or failed, `E/verify-batch-d2.txt`); the test diff against `6b452ab` is empty (5 new test files); `rules-v2.md` is not committed and no `v2` sheet exists.

## Phase 14 — Keep each name swap in its seed's split (design §4, RCA and the author's decision of 2026-11-16)

Batch E4; code, no model. 5.10 stopped on W2 (25 R12 probes cross the splits). The fix is option (e) of design §4.
ADR-035 (9.1) also records: this unit merge as a deviation from R12's text, the three accepted shortfalls with their
values, and that the `check` round was not fully blind (`E/writer-calls.md`).

- [x] 14.1 The unit merge, in `build_workload.py`'s `v2` path, after the records are constructed and before the split
  is assigned.
  - For each `name-swap` probe of a new department (`v2_new`), join the probe's `split_unit` and its `pair_of`
    seed's `split_unit` (union-find; the lexicographically smallest unit id names the group). Every record in a
    joined unit takes the group's id. `v1` units and the `v1` path are unchanged.
  - New tests in `experiments/tests/test_build_workload_v2.py`:
    - a fixture leaf of 4 or more products whose R12 partner is in another unit: both units become one, and the
      probe and its seed land in one split;
    - a chain (a–b and b–c) gives one group named by the smallest id;
    - a `v1` unit never joins; a unit with no new probe keeps its id.
  - Run: `pytest experiments/tests/test_build_workload_v2.py -q`; `make test`; `make lint`
  - Pass: all pass; each mutation of the merge (no merge, the larger id, merging `v1` units) makes a new test fail.
  - Result: `merge_swap_units` (union-find, smallest id names the group, pinned `v1` units and non-new probes skipped) in `build_workload.py`, called in `build()` between `construct` and `assign_split`, with `Workload.merged` and a build-report line only when it merged; 13 new tests (a 4-lens fixture crosses the units, W2 stops without the merge), 68 pass in the file, `make test` 1658 passed, `make lint` clean; 8 of 8 mutations caught (no merge, larger id, `v1` units join, `v1` department, name-swap-same, seed unit not renamed, no call in `build`, merge after the split).
- [x] 14.2 Rebuild: `DV make workload-build && DV make workload-verify`;
  `python3 experiments/scripts/build_workload.py floors --dataset v2 > E/floors.txt; echo "exit $?" >> E/floors.txt`
  - Pass: the build passes W2 and every check; `workload-verify` passes; in `E/floors.txt` the only failing lines are
    B-cross per split, reach, and the real-wording share. Their values are in `Result:`. If they differ from design
    §4's (26 / 29, 1 / 1, 87 / 336) or another line fails, stop and report.
  - Result: `workload-build` passed W2 and every check (2,762 queries: validation 1,387, test 1,375; 23 units took the id of 12 groups; manifest sha256 `447d26cc…`), `workload-verify` PASS; `E/floors.txt` exit 1 with only B-cross 26 / 29 (floor 50), reach 1 / 1 (`floors` needs min(20, corpus max 4) = 4) and real-wording 87 / 336 = 0.259 failing, equal to design §4's; A 830 / 833, B-within 212 / 221, C 166 / 150, D 153 / 142 and 0 queries without a product_id all pass.
- [x] 14.3 5.10's files, counts and ids only (no PQA text):
  - `E/v1-fields-diff.txt`: per field, the `v1` queries equal; the `qa_id`s that differ and in which fields.
  - `E/bcross-reach.md`: per split, B-cross probes (`v1` and new), the probes at query cosine ≥ 0.85 with their
    `pair_of`, and the corpus maximum as R12's *Reach* defines it (title cosine); a line saying the query-cosine
    recount was dropped (design §4).
  - Pass: 2,500–3,300 queries, each with a `product_id`; the diff shows only the 16 R10 queries; the rules commit
    (`E/rules-commit.txt`) is earlier than the first sheet (`label-01.md`'s mtime, by `stat`) and the first import.
  - Result: `E/v1-fields-diff.txt`: all 1,274 `v1` queries found, every field equal except `question` and `product_id` on 16 (the R10 laptops wordings, each gaining a product), split and `split_unit` differ 0; `E/bcross-reach.md`: B-cross 26 (11 `v1` + 15 new) and 29 (11 + 18), reach 1 and 1 (`v1` 0), corpus maximum 4 per split by title cosine, the dropped recount stated; 2,762 queries, 0 without a `product_id`; commit 21:11:55 < first sheet 21:12:59 < first import 21:16:50 (`E/sheet-after-rules.txt`); script `E/scripts/e4_files.py`, counts and R10 cell ids only.
- [x] 14.4 `make verify > E/verify-e4.txt 2>&1; echo "exit $?" >> E/verify-e4.txt`;
  `git diff --stat 6b452ab -- rag/tests experiments/tests gateway`
  - Pass: no FAIL or SKIPPED; the diff lists new files only. Then tick 5.10 with its `Result:`, naming the three
    shortfalls as accepted by the author (design §4).
  - Result: `make verify` exit 0 (109 + 1,658 passed, no FAIL, none SKIPPED, `E/verify-e4.txt`); `git diff --stat 6b452ab -- rag/tests experiments/tests gateway` is empty and `git status` shows the 5 new test files only; 5.10 ticked below.

## Phase 15 — Drop the three paraphrases the read found (design §4, the read of 60; 2026-11-16)

Batch E5; code, no model. The keys are in the marked sheet `data/v2-draft/workload/author-read.csv` (items 3, 4, 60;
`rule_ok` no, type `para`). Item 10 (a `v1` lookalike) is kept and answered (design §4); it is not dropped.

- [x] 15.1 `V2_READ_DROPS` in `build_workload.py`: a frozenset of the three layer keys. The `v2` build drops each
  one's query after the split is assigned and before the strata are computed, and counts it in `build.md` as
  "paraphrase: dropped by the read of 60 (5.11)". A key in the set that matches no kept query stops the build (a
  typo must not drop nothing in silence). The `v1` path ignores the set.
  - New tests in `experiments/tests/test_build_workload_v2.py`: a fixture key is dropped and counted; an unknown key
    stops the build; no other query changes split; the `v1` path is unchanged.
  - Run: `pytest experiments/tests/test_build_workload_v2.py -q`; `make test`; `make lint`
  - Pass: all pass; each mutation (no drop, drop before the split, no stop on an unknown key) makes a new test fail.
  - Result: `V2_READ_DROPS` (3 keys), `READ_DROP_LABEL`, `read_drop_qa_id` and `drop_read_queries` added, called in `build()` between `assign_split` and the strata; 8 new tests (76 in the file pass), `make test` 1666 passed, `make lint` clean; 6 of 6 mutations caught (no drop, before the split, after the strata, no stop on an unknown key, `v1` path drops too, not counted); the file gained an autouse fixture that empties the set for the synthetic fixtures.
- [x] 15.2 Rebuild: `DV make workload-build && DV make workload-verify`;
  `python3 experiments/scripts/build_workload.py floors --dataset v2 > E/floors.txt; echo "exit $?" >> E/floors.txt`;
  then `python3 -I E/scripts/e4_files.py` (or the same counts) to rewrite `E/v1-fields-diff.txt` and `E/bcross-reach.md`.
  - Pass: 2,759 queries; against the build of 14.2, exactly the three queries are gone and no other query changes
    split (strata changes, if any, listed in `Result:`); `workload-verify` passes; in `E/floors.txt` the only failing
    lines are the three accepted ones (B-cross, reach, real wording) at design §4's values; the `v1` diff still shows
    only the 16 R10 queries.
  - Result: `workload-build` and `workload-verify` pass, 2,759 queries (validation 1,385, test 1,374; K and capacity 1,385 / 346 and 1,374 / 344, whole 2,759 / 690; manifest sha256 `247c4d03…`); against 14.2's build exactly the three queries are gone (2 validation, 1 test, all stratum A) and 0 change split or `split_unit`; 1 changes stratum (the test `far` sibling of the dropped tablets `far2`, A to C), 2 change `nearest_foreign_cos`, 1,989 change `popularity_rank` (the rank is recomputed per split); `E/floors.txt` exit 1 on only B-cross 26 / 29, reach 1 / 1 and real wording 87 / 336 = 0.259, equal to design §4's; A 828 / 831, B-within 212 / 221, C 166 / 151, D 153 / 142 pass; the `v1` diff is the 16 R10 queries only; `build.md` counts "paraphrase: dropped by the read of 60 (5.11): 3"; `E/v1-fields-diff.txt` and `E/bcross-reach.md` rewritten by `e4_files.py`.
- [x] 15.3 `make verify > E/verify-e5.txt 2>&1; echo "exit $?" >> E/verify-e5.txt`;
  `git diff --stat 6b452ab -- rag/tests experiments/tests gateway`
  - Pass: no FAIL or SKIPPED; the diff lists new files only. Then tick 5.11 with its `Result:`: 4 breaks of 60 and 1
    not a shopper's question; three dropped, the `v1` lookalike kept and answered (design §4).
  - Result: run by the main session after the executor stopped on a usage limit; `make verify` exit 0 (109 rag + 1,666 experiments passed, no FAIL or SKIPPED, `E/verify-e5.txt`); the test diff against `6b452ab` is empty (5 new test files only); `workload-verify` PASS; `floors` fails only the three accepted lines; `v1-hashes.txt` 179 of 179 OK.

## Phase 16 — The probe flags for `v2` (design §4, step 6.5 refused; 2026-11-16)

Batch F1b; code in the trail only, then the freeze. The tree must stay clean at `8cc631b` for `experiments/scripts`
and the Makefile (`corpus_gate.GIT_PATHS`): write no file there. `v1`'s trail tools are not edited.

- [x] 16.1 Copy `docs/work/2026-10-22-corpus-freeze/tools/evidence_spans.py` and `probe_checks.py` to
  `E/scripts/evidence_spans_v2.py` and `E/scripts/probe_checks_v2.py`. Give each `--dataset v1|v2` (default `v1`): the
  workload, corpus, policy, evidence-spans and flags paths come from `dataset_profile.profile(version)` or follow
  `data/<version>-draft/gate/`, and `records_to_nodes` gets the version. `evidence_spans_v2.py` maps `v2`'s qa_id
  stems too (R13 far paraphrases `far2` / `far3`, R13's `d2`, R12's swaps, R10's re-targeted cells), each to the row
  whose evidence it carries; a stem it cannot map is counted and printed, never guessed. The md output goes to
  `E/probe-checks-<version>.md` (counts only; for `v1`, to the scratch folder, so `v1`'s trail is not written).
  - Run (golden): `python3 E/scripts/evidence_spans_v2.py --dataset v1 --out <scratch>/v1-spans.json` and
    `python3 E/scripts/probe_checks_v2.py --dataset v1 --export-dir data/v1-draft/gate/run1 --evidence <scratch>/v1-spans.json --flags-out <scratch>/v1-flags.json --out <scratch>/v1-checks.md`
  - Pass: `<scratch>/v1-spans.json` equals `data/v1-draft/gate/evidence-spans.json` byte for byte, and the flag file's
    sha256 equals `data/v1-freeze.json`'s `probe_flags_sha256` (`0e6745e3…`). If not, stop and report.
  - Result: `E/scripts/evidence_spans_v2.py` and `probe_checks_v2.py` added (`--dataset v1|v2`; every stem class counted, unmapped printed); golden passes: spans `cmp` byte-equal to `data/v1-draft/gate/evidence-spans.json` (sha256 `34fcc08c…`), flags sha256 `0e6745e3…` equals `v1-freeze.json`'s and `cmp`-equal to v1's file; v1 unmapped 0; v1's other tables equal v1's recorded md.
- [x] 16.2 Run for `v2`: `evidence_spans_v2.py --dataset v2` (writes `data/v2-draft/gate/evidence-spans.json`), then
  `probe_checks_v2.py --dataset v2 --export-dir data/v2-draft/gate/run1` (writes `data/v2-draft/gate/probe-flags.json`
  and `E/probe-checks-v2.md`). No model loads (the export holds the retrieval); if one would, check pressure first.
  - Pass: every probe of the workload has a flag, or the unflagged ones are counted with their reason in `Result:`;
    `E/probe-checks-v2.md` holds counts only.
  - Result: pressure 1, no model loaded; 0 of 2,759 qa_ids unmapped, 1,678 spans, all located (sha256 `51c9e073…`); 488 probes, 488 flags (sha256 `f9fc195e…`): 124 share a chunk, 132 disjoint, 232 `null` and all 232 are policy-cell probes (policy-condition 120, policy-region 72, policy-kind 24, condition-department 16: no span by design, as in `v1`); `E/probe-checks-v2.md` is counts only.
- [x] 16.3 Then 6.5 and 6.6 as written (pressure check before 6.6), and tick them.
  - Result: 6.5 and 6.6 ticked above; the tree stayed clean for `rag/src`, `experiments/scripts` and the Makefile at `8cc631b`; all new code is under `E/scripts/`; `data/v2-freeze.json` is untracked, for the author to commit.

## Phase 17 — The test recipes stay on `v1` (design §4, step 9.4 failed; 2026-11-16)

The main session; no model.

- [x] 17.1 Makefile `test`: `DATASET_VERSION=v1` as a prefix on the rag and the experiments pytest lines, with a one-line
  comment (the suites are `v1`'s, ADR-035; a `v2` test names its path). The default and the export stay as 9.4 left them.
  - Result: both pytest lines prefixed `DATASET_VERSION=v1`, with the comment; `DATASET_VERSION ?= v2` and the export unchanged.
- [x] 17.2 New test `experiments/tests/test_docmeta_v2.py`: `docmeta.build(corpus_dir=data/v2)` gives 302 rows, 277
  products, every category set (the `v2` twin of the `v1` test, with its path given).
  - Result: `test_docmeta_v2.py` added (1 test); passes under `DATASET_VERSION=v1` and `v2`.
- [x] 17.3 The checks.
  - Run: `make verify`; `make verify DATASET_VERSION=v2`; `make -n test | grep pytest`;
    `make -p -n help | grep '^DATASET_VERSION'`; `DATASET_VERSION=v2 pytest experiments/tests/test_scope_contract.py -q`;
    `git diff --name-status 6b452ab -- experiments/tests rag/tests`
  - Pass: both `verify` runs exit 0 with no FAIL or SKIPPED; both pytest lines show `DATASET_VERSION=v1`; the default
    is `v2`; the `v1` test still fails under a `v2` environment (it still guards `v1`); the diff lists `A` lines only.
    Then tick 9.4.
  - Result: `make verify` exit 0 and `make verify DATASET_VERSION=v2` exit 0, each 109 rag + 1,667 experiments passed, 0 FAIL, 0 SKIPPED (`E/verify-p17.txt`, `E/verify-p17-v2.txt`); `make -n test` shows `DATASET_VERSION=v1` on both pytest lines; the default reads `DATASET_VERSION = v2`; under `DATASET_VERSION=v2` the `v1` test still fails (1 failed, 33 passed), so it still guards `v1`; the diff against `6b452ab` lists 5 `A` lines, and the new test is untracked until the commit.
