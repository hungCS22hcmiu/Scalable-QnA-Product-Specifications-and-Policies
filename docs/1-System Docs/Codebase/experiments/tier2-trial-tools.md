# The Tier-2 trial tools — item 6.0a's calibration, probes and verdict

> **Tóm tắt (VN).** Bốn công cụ của thử nghiệm 6.0a (13–14/11): `scope_calibrate.py` tính ngưỡng τ_P cho namespace
> dùng chung, không dùng phán quyết nào của judge; `prompt_probe.py` so prompt cũ và mới trên 120 câu;
> `scope_trial.py` đọc hai lần chạy (arm tắt / bật) và in kết luận `ADOPT` hoặc `KEEP OFF` theo luật viết trước;
> `gateprobe` (Go) chạy quyết định Tier 2 của gateway ở chế độ offline. Kết luận của thử nghiệm: **KEEP OFF**
> (ADR-031). Mọi con số đều `citable: no`.

**Describes:** commit `4c1affe` (14 Nov 2026). **Files:** `experiments/scripts/scope_calibrate.py` (220 lines),
`prompt_probe.py` (225), `scope_trial.py` (294), and `gateway/cmd/gateprobe/main.go` (441). **The system view:** the
scope arm in [`Tier 2.md`](../../Tier%202.md) ("Not served: the scope arm") and the trial in
[`Tier 2 history.md`](../../Tier%202%20history.md); the decisions are ADR-028 to ADR-031 and Entry 8 of
`preregistration.md`. The trail is `docs/work/2026-11-13-tier2-scope-by-evidence/`.

## 1. Purpose

Item 6.0a tried one Tier-2 change, the scope arm, under a rule written before any run, and served two smaller changes
(the vote, the prompt). These tools fix the arm's threshold without looking at verdicts, check the new prompt, check
that offline vectors equal the gateway's, and apply the adoption rule. None of them is on the request path, and the
arm they measure stays off.

## 2. Boundaries

- Offline and read-only on Redis and on the runs (`scope_trial.py` writes only its own summary file).
- `scope_calibrate.py` and `gateprobe` use the same projection and tokenizer as the gateway, pinned by
  `contracts/scope/cases.json`.
- `prompt_probe.py` writes PQA-grounded answers only under the trail's `evidence/private/` (gitignored).

## 3. Files

### `scope_calibrate.py` — `make scope-calibrate`

Sets **τ_P**, the shared namespace's threshold, by a rule fixed before any replay and with **no judge verdict**:
take the validation policy questions whose gold evidence is one policy document; pair those on the same document; a
pair "passes raw" when its stored question vectors have cosine ≥ τ = 0.85. τ_P is the smallest **projected** cosine at
which no more pairs pass than pass raw at 0.85 (equal specificity). The projection removes each question's own
product-title direction, `v′ = normalise(v − (v·t̂) t̂)`, as `reuse.Project` does; a question without a projection never
passes. It reads `data/v1-draft/workload/vectors.json` and the `docmeta:*` hashes, loads no model, and writes a JSON
summary. The trial's value was **τ_P = 0.8329**, recorded in Entry 8 before the first replay.

### `prompt_probe.py` — `make prompt-probe`

Checks the new prompt's two promises (ADR-029) on 120 seeded validation questions with a `product_id` (100 answerable,
20 not). Each is retrieved as the service does, then answered twice by the served generator: the old prompt and the
new one (the very request body the service sends).
- **meta:** answers with `context`, `provided`, `based on` or `according to`, on the raw output. Pass when the new share
  is at most half the old. Result: 88 of 120 → 23 of 120.
- **refuse:** on the 100 answerable questions, the old prompt's "don't know" against the new `NO_ANSWER`. Pass when the
  new share is at most the old plus 3 points. Result: 10 → 6.

It loads the embedding model and the generator (check the pressure first), stops at red, and exits 1 when a condition
fails. Sampling is Ollama's default, so a re-run can differ.

### `gateway/cmd/gateprobe` — `go run ./cmd/gateprobe` (no Make target)

Runs the gateway's **own** Tier-2 code offline. Three modes:
- **pairs** (the default, written for the 31 Oct retrieval-correctness trail, `docs/work/2026-10-31-rag-correctness/`): for each pair of questions, the cause the cascade would give
  the second if the first one's entry were the only entry in the cache (`DecideLane`, `Judge` with the gate on),
  using the gateway's own embedding client for the similarity.
- **`-routing <requests.jsonl> <workload.json>`** (no model): for every logged retrieval of a question whose gold
  evidence is one policy document, the namespace's policy document by the old first-chunk rule and by the vote
  (ADR-028), each compared with the gold document. Exit 1 if the vote is right less often. On the cost run: 158
  questions, vote 143 right, first chunk 131.
- **`-embedcheck <vectors.json> <n>`** (loads the embedding model): embeds `n` stored workload questions through the
  gateway's client and compares each with the stored vector. Exit 1 under cosine 0.9999, because τ_P was calibrated on
  the stored vectors.

### `scope_trial.py` — `make scope-trial RUNS="<off> <on>"`

Reads the two trial runs (`raw/requests.jsonl`, `judge/records.jsonl`, the workload's clusters) and prints, per lane
and arm: requests, hits, judged correct and wrong, the wrong share of hits with Wilson intervals over requests and over
clusters, misses and their wrong share, the hits and writes by scope, and the `no_answer` count. A Tier-1 hit takes the
lane of the MISS that wrote its entry. Then it applies the **adoption rule** fixed before the runs:
1. correct POLICY hits, arm on minus arm off, ≥ 20;
2. with the arm on, the wrong share of POLICY hits ≤ the wrong share of POLICY misses + 5 points.

Both must hold for `ADOPT`; otherwise `KEEP OFF`. **The trial printed KEEP OFF**: rule 1 gave 9 − 1 = 8, rule 2 passed
(0.400 against 0.469). Runs: `2026-11-14T01-43-29_cfg4_scope-off` and `2026-11-14T02-18-25_cfg4_scope-on` (validation,
606 sent, gate off, MIXED off, τ 0.85, both admissible and judged, `citable: no`).

## 4. Callers and callees

- **Run by** the `make` targets above and by hand (`gateprobe`), in the trial's order: `make docmeta` →
  `gateprobe -embedcheck` → `make scope-calibrate` → `make prompt-probe` → the two replays, manifests and judge
  passes → `make scope-trial`.
- **Use** `reuse` (Go), `rag.retrieve` and `rag.generate` (Python), and `judge/records.jsonl`.

## 5. Tests that pin it

| File | Guarantees |
| :--- | :--- |
| `experiments/tests/test_scope_trial.py` | the lane rule for Tier-1 hits, the counts, the two adoption tests and the verdict on synthetic runs |
| `experiments/tests/test_scope_contract.py`, `gateway/internal/reuse/scope_contract_test.go` | the tokenizer, the scope test and the projection, the same cases in both languages |

`scope_calibrate.py`, `prompt_probe.py` and `gateprobe` have no tests of their own: they are one-time probes whose
results are recorded in the trail.

## 6. Silent failures to watch

- **Stored vectors that differ from the gateway's** would calibrate τ_P on the wrong space; `-embedcheck` guards it.
- **A tokenizer that differs between Python and Go** would make bound words invisible; the shared contract guards it.
- **Reading the trial's numbers as a result of the thesis:** they are validation, one run per arm, `citable: no`.

## 7. Commit

`4c1affe`.
