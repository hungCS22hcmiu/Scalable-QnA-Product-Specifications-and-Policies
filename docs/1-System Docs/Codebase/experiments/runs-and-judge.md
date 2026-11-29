# `experiments/scripts/` — sending a run, checking it, judging it, archiving it, drawing it

> **Tóm tắt (VN).** Các script của Phase 5 biến một lần chạy thành con số: `replay.py` gửi mỗi câu hỏi một lần;
> `run_manifest.py` ghi `manifest.yaml` và quyết định run có hợp lệ không (rule 6, 10, 12, I9); `judge.py` chấm
> từng câu trả lời bằng `judge-v1`; `label_ablation.py` và `noise_floor.py` đo lỗi của judge; `raw_archive.py`
> cất `raw/` và `judge/` ra ngoài repo kèm danh sách hash; `make_figures.py` vẽ hình từ các file đã được kiểm.

**Describes:** commit `4c1affe` (14 Nov 2026). **Files:** `replay.py` (162 lines), `run_manifest.py` (530),
`judge.py` (711), `judge_references.py` (791), `label_ablation.py` (1,361), `noise_floor.py` (291), `raw_archive.py`
(470), `make_figures.py` (460), `figures_clean_check.sh` (93), and the frozen files in `experiments/judge/`. Governing
contracts: `interfaces.md` §H and §I, `metrics.md`. **The system view** is in
[`Evaluation/Run pipeline.md`](../../Evaluation/Run%20pipeline.md) and
[`Evaluation/Judge and noise floor.md`](../../Evaluation/Judge%20and%20noise%20floor.md); this doc says what each script
does and refuses.

## 1. Purpose

They implement **C3**, the evaluation protocol: a run is sent the same way every time, checked before it is used,
judged by a frozen instrument whose error is measured, kept unchanged, and drawn only from checked files. Every
script **refuses** rather than guesses: a refusal prints `REFUSED: …` (or a list of problems) and writes nothing.

## 2. Boundaries

- They live in `experiments/`, read `raw/` and the gateway's log, and never import `gateway/`. `rag/` is imported only
  where the same function must be used (`rag.generate.prompt_sha256` for the manifest, `rag.retrieve` for the gold
  audit).
- **Write-once everywhere:** each writer refuses when its output exists, and builds into a `.partial` folder that it
  renames at the end.
- **Text stays private:** files that hold question or PQA text (`raw/`, `judge/`, the references, the ablation sheets)
  are gitignored; the tracked files hold counts and hashes only.
- Every number they print is `citable: no` unless its source says otherwise.

## 3. Files

### `replay.py` — `make replay SPLIT=validation`

Sends every question of a split file to a running gateway **once**, one at a time, in an order shuffled with a fixed
seed, so two replays of one split see the same sequence. Each request is `POST /ask {question, product_id}` with the
workload's stratum in the `X-Thesis-Stratum` header. **It skips a question with no `product_id`** before it orders the
rest (ADR-025): validation sends 606 of 622, test all 652. It prints progress and the memory pressure every 50
requests and **stops at red**. It is not a load driver: rate sweeps use k6. Exit 1 when a request fails or the replay
stops.

### `run_manifest.py` — `make run-manifest`, `make run-manifest-check`

**`make run-manifest RUN_ID=… GATEWAY_LOG=… SPLIT=…`** writes `results/{run}/manifest.yaml` once, after the gateway
has stopped. It reads the arms **from the records** (never from the environment) and checks them against the
gateway's start line; the envelope from `env_check` (every frozen value is checked first); the corpus digest; the
workload file's hash, `K` and capacity; τ and θ from the start log; the retrieval version and `retrieve.py`'s hash; the
generator's six fields, its prompt hash from `rag.generate.prompt_sha256()`; the record counts. It refuses while
`:8080` listens and when the manifest exists.

**The admissibility block** (`admissibility(records, log)`): `rule_6` (the log has an end line, `ENDED_LINES`, and none
of the three bad lines, `BAD_LINES`); `rule_10` (no `NOT_SCORED`); `rule_12` (no Tier-2 search failure); `i9` (every
hit's entry was written in this run). `admissible` is their AND. **`admissible: false` is a valid manifest**, a fact
about the run; `make judge` refuses it.

**`make run-manifest-check RUN_ID=… [GATEWAY_LOG=…]`** fails on a missing field, a `run_id` that is not the folder's,
an envelope that does not start with `ENVELOPE `, records that disagree on an arm, a record count that is not the
file's, or (with the log) a log of another run.

### `judge_references.py` — `make judge-gold-check`, `make judge-references`

**`gold-check`** audits the workload's gold labels offline: every `doc_id` exists in `v1`, each stratum has the right
kind of document, no gold set exceeds 24,000 characters (Ollama would cut it silently). **`references`** writes one
reference per distinct `(question, product_id)`, with the **reference writer** (`reference-writer-v1.json`:
`qwen3.5:4b`, temperature 0, fixed seed, the old prompt `reference-prompt-v1.txt`), given the gold chunks as
`retrieved_chunk_ids` so no retrieval happens. It refuses unless `make corpus-index-check` passes, at red pressure,
when the gold audit fails, and on a reply whose source chunks are not exactly the IDs sent. Output:
`experiments/references/{split}/` (gitignored), whose `index.jsonl` hash goes into `preregistration.md`.

### `judge.py` — `make judge`, `make judge-sanity`

**`make judge RUN_ID=…`** gives every record of `raw/requests.jsonl` a verdict. It refuses before the first call when
the manifest is not admissible or has `mutation: on`; when the manifest and the reference set differ on the corpus,
the retrieval fields or the generator's model, digest and settings (the served prompt's hash is recorded, not
compared, ADR-029); when the reference writer or the judge (`judge-v1.json`: `gemma3:4b`, digest, prompt hash,
options) differs from its frozen file; when `preregistration.md` does not hold `judge-v1.json`'s hash; and when the
generator is loaded. It checks every answer file's hash as it reads it.
- **One verdict per key `vk1`** (question, `product_id`, answer hash), cached in `verdicts.jsonl`, so a repeated
  answer to the same question is judged once and a reused answer to a **new** question is judged again.
- **The error layer** (`metrics.md` R7) for every `INCORRECT` record, using `entry_miss_request_id` to find a hit's
  entry; `retrieval_miss` on every record with a retrieval.
- **`summary.json`**: counts, `unparsed_share`, `rates_reportable` (false above 2 % `UNPARSED`), the layers, the time
  per verdict, the pressure readings, a re-judge of 30 keys to show determinism.

**`make judge-sanity FILE=…`** judges hand-made `(qa_id, answer, expected)` rows with the same judge and references,
prints one line per row, writes nothing, and exits 1 when a verdict differs from `expected`. Item 6.1's counterfactual
pass uses it.

### `label_ablation.py` — `make ablation-draw`, `-rf-sanity`, `-sheet`, `-lock`, `-score`

Measures `judge-v1` against the author (item 5.2). **Draw** a seeded sample (every hit, 21 misses); a second draw must
print `identical`. **Sheet**: a blind sheet (question, product, gold evidence, answer; no reference, verdict or
outcome), in `evidence/private/`. **Lock** the author's labels with the sheet's hash. **Score**: agreement, κ and
rates with Wilson intervals, per stratum and overlap bucket, plus the reference check of the disagreements (layer 5).
It refuses when the sheet changed after the lock, or when Entries 5 and 6 of `preregistration.md` are not earlier than
the draw and the sheet. The reference-free judge (`judge-rf-v1`) failed its sanity check, so its `rf` command only
prints `REFUSED: retired by Entry 6`.

### `noise_floor.py` — `make ablation-floor`

Counts the judge's false alarms and misses on the hits, against the locked labels, with Wilson intervals, and writes
`ablation/floor.json` (item 5.3). **`corrected_rate(k, n, floor)`** is the Rogan–Gladen correction with its box
interval (z = 2.394), `consistent` flag and refusal rule (`metrics.md` M08, ADR-026); item 6.2's frontier imports it.
It refuses when `floor.json` exists, when a label's sheet hash differs, or when the floor is too uncertain to correct.

### `raw_archive.py` — `make raw-archive`, `make raw-check`, `make raw-restore`

**Archive** writes one uncompressed tar of `raw/` and `judge/` to `$RAW_ARCHIVE_DIR/{run}.tar` (default
`~/thesis-raw-archive/`, outside the repository, never pushed) and then `archive.sha256` in the run folder (tracked:
one `sha256  path` line per file, sorted). **Check** compares the files with that list. **Restore** puts them back
from the tar and checks again (ADR-027).

### `make_figures.py` — `make figures`; `figures_clean_check.sh` — `make figures-clean-check`

`make figures` first runs `raw_archive.check` on every run (one failure stops everything), empties each run's
`figures/`, and draws every registered figure from the run's **tracked** files only: today F10 (judge agreement by
overlap bucket, from `ablation/scores.json`) and F16 (the noise-floor correction, from `ablation/floor.json`). Each
figure is a PDF plus a JSON of the values it plots and its sources' hashes. matplotlib is pinned
(`experiments/requirements.txt`), the PDF holds no date and uses the bundled font, so the bytes repeat.
`figures_clean_check.sh` makes a clean copy of the repository, restores the archive into it, draws, and checks that
the figures are byte-identical.

### `experiments/judge/` — the frozen instruments

`judge-v1.json` and `prompt-v1.txt` (the judge, ADR-022); `reference-writer-v1.json` and `reference-prompt-v1.txt`
(the reference writer, ADR-023, and the old served prompt it keeps, ADR-029); `judge-rf-v1.json` and
`prompt-rf-v1.txt` (the retired reference-free judge, Entry 6); `sanity-fallback.jsonl` (four
sanity rows for the fallback sentence, item 6.0a: on two unanswerable questions it must be judged `CORRECT`, on two
answerable ones `INCORRECT`). A change to any of them is a new version and an ADR.

## 4. Callers and callees

- **Run by** the `make` targets above, in this order for one run: `replay` (with the gateway running) → stop the
  gateway → `run-manifest` → `run-manifest-check` → `judge` → `raw-archive` → `figures`.
- **Read by** item 6.0a's `scope_trial.py` and item 6.1's planned `point_metrics.py` and `select_point.py` (they read
  `judge/records.jsonl` and the manifest).

## 5. Tests that pin it

| File | Guarantees |
| :--- | :--- |
| `test_replay.py`, `test_replay_skip.py` | the seeded order; the 16 records with no `product_id` are skipped before ordering |
| `test_run_manifest.py`, `test_run_manifest_scope.py` | every field and refusal; the arms read from the records; `scope_arm` agrees with the start line |
| `test_run_manifest_end.py` | rule 6 admits only a clean end; each warning voids the run; `main.go` still prints every line rule 6 reads |
| `test_judge.py`, `test_judge_references.py` | the refusals, the verdict key, the layers, the parsing of replies, the gold audit |
| `test_label_ablation.py` | the draw repeats; the lock and the score refuse a changed sheet |
| `test_noise_floor.py` | the cells, the correction, the worked value 165/1000 → 0.0501, the `consistent` and refusal rules |
| `test_raw_archive.py`, `test_make_figures.py` | the hash list, check and restore; figures only after the check, the same bytes |

## 6. Silent failures to watch

- **A rule-6 line renamed in the gateway** voids every later run (it happened once: `29da622`). `test_run_manifest_end.py`
  now reads `main.go` to catch it.
- **A verdict keyed by the answer hash alone** would give a false hit the right verdict of the original question.
- **The judge's error assumed everywhere:** the floor was measured at one point (configuration 4, τ 0.85).
- **A figure drawn from `raw/` directly** could change if `raw/` changed; the scripts read only tracked files after the
  hash check.

## 7. Commit

`4c1affe`.
