# Deliverables — Semantic in-flight coalescing (SIC)

Closed 2026-12-04 · super-plan item 7.0a · ADR-040 · `interfaces.md` v0.43

## What shipped

- **SIC**, `SIC=on|off`, off by default and accepted only in configuration 5. A Tier-2 miss that is similar to a running question waits for
  it, without a permit or a queue place, and then does the normal Tier-2 lookup again. It never copies an answer.
- **Two bugs of same-words coalescing are fixed, in every configuration.** A question asked just after an edit no longer joins a run that
  started before it. When one client leaves, live requests with the same words no longer get a `502` or an empty `200` (finding F-D).
- **Four time limits:** embedding 5 s, retrieval 15 s, LLM answer 30 s, SIC wait 20 s in total. The first three are off in a measured run
  unless `TIME_LIMITS=on`.
- **Record keys** `sic`, `sic_outcome`, `sic_wait_ms` and `timeouts`, and run rule 13: a run in which a time limit ran out is not admissible.

Built and then removed at the review: a queued request no longer looks in the cache again before it generates (old condition 4).

## Files changed

- Gateway: `coalesce/coalesce.go`, `coalesce/similar.go` (new), `httpapi/handler.go`, `httpapi/sic.go`, `limits.go` and `tier2_serve.go` (new),
  `ragclient/answer.go`, `telemetry/evallog.go`, `cmd/gateway/main.go`.
- `experiments/scripts/run_manifest.py`: the `sic` arm. No file pinned in `preregistration.md` changed.
- New tests: five files in `httpapi/`, two in `coalesce/`, two in `cmd/gateway/`, one in `cache/`, and `test_run_manifest_sic.py`.
- Docs: `decisions.md`, `interfaces.md`, `architecture.md`, `super-plan.md`.

## How it was verified

The main session's own check, 2026-12-04, after the last code change. No model was loaded.

- `make verify` → exit 0; rag 143 passed, experiments 1,948 passed; no SKIPPED target.
- Conditions 1, 2, 5, 6a, 7, 8, 10, 11 → the Go tests named in `plan.md` phase 6 pass with `-count=1`.
- Condition 3 → `go test -race ./internal/coalesce ./internal/httpapi` passes, no race.
- Condition 4 → removed at the review (design.md, `Status` lines).
- Condition 6b → `make test-go` on the throwaway Redis: a search straight after `PutTier2` finds the entry 200 times out of 200.
- Condition 9 → `test_run_manifest_sic.py` passes (12 tests); ADR-040 and `interfaces.md` v0.43 exist.
- No test file that existed before the task changed. Both bugs have a saved failing run in `evidence/`.

One bug was found in this check and fixed: an ordinary failure was marked as a time limit (design.md §4).

## Numbers

None to cite. SIC's effect has not been measured: every SIC test uses a fake RAG service and a fake LLM. The figures in `docs/learning/sic-design.md`
and the ones behind the removed condition 4 come from a simulation over `v2` validation questions, `citable: no`.

## Deferred and follow-ups

- **Item 7.4a** measures SIC under load, and the wrong answers for questions that are similar but mean different things. No test covers that
  rate: SIC uses the Tier-2 rule, so it makes the same mistakes, possibly more often.
- **Suggested for item 7.0b, not decided:** compare the queue lengths with SIC on and off. In the simulation SIC made each queue place worth much more.
- **Known and not guarded:** if the leader's client leaves between the LLM answer and the save, its followers ask for a permit together and some can get
  a `503` (design.md, Edge cases).
- Item 6.2 resumes at plan step 3.4, which waits for the supervisor's answer. It is the active task again.
