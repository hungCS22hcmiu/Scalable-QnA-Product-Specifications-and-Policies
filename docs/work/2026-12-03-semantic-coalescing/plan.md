# Plan — Semantic in-flight coalescing (SIC)

Design: design.md (approved 2026-12-04)

Rules for every step: `.claude/rules/execution.md`. **No test file that existed before this task is edited**, `harness_test.go`
included: the new tests bring their own helpers (step 1.1). On a failed check: one quick fix, then stop and report. Never commit.

No step loads a model, and no step makes a citable number. `TRAIL` below is `docs/work/2026-12-03-semantic-coalescing`.

## Phase 1 — Two failing tests first, on today's code

- [x] 1.1 Test helpers that compile on today's code. Use only names that exist now (no `SIC`, `Similar`, `Limits` or `DoAt`).
  - `sicRAG`: wraps `*fakeRAG` (so `answerCalls`, `holdAnswers`, `onAnswer` and `answerAtEpoch` still work) and overrides two
    methods. `Retrieve` first runs an optional hook `func(ctx) error` (a test can make it hang), then calls the wrapped one, then lets
    the test edit the response (epoch, chunk IDs, texts). `Answer` reads the wanted text and `NoAnswer` **when it starts**, and puts
    them on the chunk it sends by wrapping the stream's `Send`. Setters take a lock.
  - `(hs *harness) useSICRAG(t) *sicRAG`: builds it around `hs.rag` and installs it with the existing `hs.useRAG`.
  - `setEpoch(src *fakeEpoch, v uint64)`: sets `src.v` under its lock.
  - `(hs *harness) embedNear(dir int, questions ...string)`: each question gets `toward(dir, <its own other direction>, 0.97)`, so any
    two of them have a cosine of about 0.94, above τ.
  - `hangingEmbedder(t, hs)`: an `httptest` server that answers only when its request's context ends or the test ends; it replaces
    `hs.h.Embed`.
  - `slowStore` and `panicStore`: wrap `*fakeStore`. The first holds `PutTier2` until a channel closes; the second panics in its first
    `PutTier2`.
  - Files: `gateway/internal/httpapi/sic_seams_test.go` (new)
  - Run: `cd gateway && go vet ./internal/httpapi`
  - Pass: vet clean
  - Result: added `sic_seams_test.go` with sicRAG, useSICRAG, setEpoch, embedNear, hangingEmbedder, slowStore, panicStore; vet exit 0

- [x] 1.2 The old answer after an edit (condition 5). `TestSameWordsAfterAnEditGetTheNewText`: 2 permits. Request 1 retrieves at epoch
  7 and its `Answer` is held. Then the retrieval epoch, the `Answer` epoch and the answer text change (8, `kettle.otherAnswer`). Request
  2 has the same words in another raw text (check that `cache.Key` is equal). Expect 2 `Answer` calls, and request 2 gets the new text.
  Second test, `TestSameWordsAtOneEpochShareOneRun`: equal epochs, 1 `Answer` call.
  - Files: `gateway/internal/httpapi/coalesce_epoch_test.go` (new)
  - Run: `cd gateway && go test -count=1 -run 'TestSameWords' ./internal/httpapi 2>&1 | tee ../$TRAIL/evidence/fail-first-epoch.txt`
    (write the path of `TRAIL` out)
  - Pass: `TestSameWordsAfterAnEditGetTheNewText` **FAILS** because `Answer` was called once; the other test passes
  - Result: added `coalesce_epoch_test.go`; the edit test FAILS (Answer called 1 time, want 2; old text served), the equal-epoch test passes; output in `evidence/fail-first-epoch.txt`

- [x] 1.3 The client that leaves (condition 11, F-D). Three requests with the same words in three raw texts; the first one's context is
  cancelled. Expect: the two others get `200` with the answer, their records say `MISS`, and exactly one new `Answer` call is made.
  - `TestALeaderThatLeavesDuringItsAnswerFailsNobody`: 1 permit, queue 4, `Answer` held; wait until `Generations.Waiters(key) == 2`.
  - `TestALeaderThatLeavesInTheQueueFailsNobody`: 1 permit, queue 4; a request for `headphones` holds the permit; the leader is
    queued (`Admission.Queued() == 1`) when it leaves; then the gate opens.
  - Files: `gateway/internal/httpapi/leader_left_test.go` (new)
  - Run: `cd gateway && go test -count=1 -run 'TestALeaderThatLeaves' ./internal/httpapi 2>&1 | tee ../$TRAIL/evidence/fail-first-leader-left.txt`
  - Pass: both **FAIL** because a live request got a `502` or an empty `200`
  - Result: added `leader_left_test.go`; both FAIL on today's code (live followers got a 502 / an empty 200); output in `evidence/fail-first-leader-left.txt`

## Phase 2 — Fix the two bugs (no switch, every configuration)

- [x] 2.1 `Group.DoAt(key, epoch, fn)` with the rule of design D5 ("`DoAt`"); `Do` becomes `DoAt(key, 0, fn)`. `call` gains its epoch.
  `release` deletes the key only if it still points to its own call. A caller that runs alone without the key keeps the panic behaviour of
  today. Update the comment "Followers do not re-elect a new leader": the handler does it (F-D).
  - Files: `gateway/internal/coalesce/coalesce.go`
  - Run: `cd gateway && go test -race ./internal/coalesce`
  - Pass: every existing test passes
  - Result: `coalesce.go` gains `DoAt`, `joins`; `Do` = `DoAt(key,0,fn)`; `release` deletes only its own key; `go test -race ./internal/coalesce` passes (existing tests)

- [x] 2.2 Unit tests of `DoAt`: same epoch shares; an older caller joins a newer run; a newer caller takes the key and runs; 0 joins only 0;
  a caller with 0 that meets a known epoch runs alone and leaves the key; the old call's end does not delete the new call's key.
  - Files: `gateway/internal/coalesce/epoch_test.go` (new)
  - Run: `cd gateway && go test -race ./internal/coalesce`
  - Pass: PASS
  - Result: added `coalesce/epoch_test.go` (7 DoAt tests); `go test -race -count=10 ./internal/coalesce` PASS

- [x] 2.3 In `Ask`: the closure becomes `generate`, called through the loop of design D5 ("The generation, in code"), without the
  `h.Similar.End` line. Add `errLeaderLeft`, `markLeft(ctx, err)` (wraps unless `ctx` is alive or the error is `ErrShed`) and
  `epochOf(retrieved)` (0 for nil). `markLeft` wraps the errors of `Acquire` and of `AnswerWithVector`. Nothing else changes in `Ask`.
  - Files: `gateway/internal/httpapi/handler.go`
  - Run: `cd gateway && go test -count=1 ./internal/httpapi ./internal/coalesce`
  - Pass: every test passes, the four of phase 1 included, and no existing test file changed
  - Result: `handler.go` gains `generate`, the `DoAt` loop, `errLeaderLeft`, `markLeft`, `epochOf`; httpapi and coalesce pass, the 4 phase-1 tests included; no existing test file changed

## Phase 3 — Implement

- [x] 3.1 Move three parts of `Ask` to a new file, with **no change in behaviour**: `lookupTier2` (the `switch h.searchScope()`),
  `describeTier2` (from the first `InvalidatedEntryID` assignment to the retrieval fields) returning a `tier2View{Similarity,
  SourceOverlap, OverlapDecision}`, and `serveTier2Hit` (the whole `if t2.Served` block). `describeTier2` clears the record's Tier-2
  fields first, with the two exceptions of design D5.
  - Files: `gateway/internal/httpapi/tier2_serve.go` (new), `gateway/internal/httpapi/handler.go`
  - Run: `cd gateway && go test -count=1 ./internal/httpapi`
  - Pass: PASS, no test file changed
  - Result: added `tier2_serve.go` (`lookupTier2`, `describeTier2` + `tier2View`, `serveTier2Hit`); `Ask` calls them; httpapi tests pass, no test file changed

- [x] 3.2 Record keys of design D3: `SIC` (`sic`, no `omitempty`), `SICOutcome` (`sic_outcome,omitempty`), `SICWaitMS *float64`
  (`sic_wait_ms,omitempty`), `Timeouts []string` (`timeouts,omitempty`). Methods `AddSICWait(outcome, waited)` (sets the outcome, adds the
  time) and `AddTimeout(name)`. The `Logger` counts records with a timeout before the enqueue, as it does for `Tier2SearchFailed`, and
  reports them with `TimeLimitRecords()` (nil-safe).
  - Files: `gateway/internal/telemetry/evallog.go`
  - Run: `cd gateway && go test ./internal/telemetry`
  - Pass: PASS
  - Result: `evallog.go` gains `SIC`, `SICOutcome`, `SICWaitMS`, `Timeouts`, `AddSICWait`, `AddTimeout`, `TimeLimitRecords()`; `go test ./internal/telemetry` PASS

- [x] 3.3 Time limits. `limits.go`: `Limits`, `DefaultLimits` (5 s, 15 s, 30 s, 20 s), `withLimit`, `limitRanOut(parent, limited, d, err)`
  and `errAnswerLimit` (design D5). `ragclient.IsDeadline(err)`. `Handler` gains `Limits Limits`, whose zero value is today's path. Two
  helpers, `embedQuestion` and `retrieve`, hold the two calls of `Ask` with their limit, timing (`+=`), log line and `AddTimeout`. The
  limit of `Answer` goes around `AnswerWithVector` only. After the loop, `errors.Is(err, errAnswerLimit)` adds `answer` to the record.
  - Files: `gateway/internal/httpapi/limits.go` (new), `gateway/internal/httpapi/handler.go`, `gateway/internal/ragclient/answer.go`
  - Run: `cd gateway && go test -count=1 ./internal/httpapi ./internal/ragclient`
  - Pass: PASS, no test file changed
  - Result: added `limits.go`, `ragclient.IsDeadline`, `Handler.Limits`, `embedQuestion`/`retrieve` helpers, the answer limit in `generate` and the `answer` mark after the loop; httpapi and ragclient tests pass, no test file changed

- [x] 3.4 The list of running questions: the types and functions of design D2, under one mutex. `JoinOrLead` looks only at entries with the
  same partition and epoch. An entry with the same `Key` means "lead" (same words go first). Otherwise it returns the most similar entry with
  `cosine >= tau` (positive form, so NaN does not join), or joins the list. `Waiters()` counts callers that joined an entry still in
  the list. `Answered` is set before `Done` closes.
  - Files: `gateway/internal/coalesce/similar.go` (new)
  - Run: `cd gateway && go vet ./internal/coalesce`
  - Pass: vet clean; the file imports no package of this repository
  - Result: added `coalesce/similar.go` (`Question`, `Running`, `Similar`: `JoinOrLead`, `Lead`, `End`, `Len`, `Waiters`); vet clean, imports only math/sync/sync/atomic

- [x] 3.5 The wait: `sic.go` with the outcome constants, `missState`, `followEnd`, `sicArm`, `sicApplies`, `question` (partition = lane,
  `|`, namespace), `waitForSimilar`, `epochUnchanged` (false with no source or a failed read), `retrieveAgain` and `followSimilar`, as
  written in design D5. `Handler` gains `SIC bool` and `Similar coalesce.Similar`, and `generation` gains `Hit *tier2Outcome`.
  - Files: `gateway/internal/httpapi/sic.go` (new), `gateway/internal/httpapi/handler.go` (fields only)
  - Run: `cd gateway && go build ./...`
  - Pass: builds
  - Result: added `httpapi/sic.go` (outcomes, `missState`, `followEnd`, `sicArm`, `sicApplies`, `waitForSimilar`, `epochUnchanged`, `retrieveAgain`, `followSimilar`); `Handler` gains `SIC`, `Similar`, `generation.Hit`; `go build ./...` ok

- [x] 3.6 Connect it in `Ask`, after the first Tier-2 miss and before the generation. The record literal sets `SIC: h.sicArm()`. With SIC on,
  call `followSimilar`: `followLeft` records `ABANDONED` and writes nothing; `followHit` serves the hit; otherwise go on, with a `defer`
  that ends `mine` as not answered and the `End` of design D5 after the loop. Chunk IDs and epoch are read from `m` **after** the wait. Then
  the look after the queue, inside `generate`, and the `gen.Hit` case after the error switch (design D5).
  - Files: `gateway/internal/httpapi/handler.go`
  - Run: `cd gateway && go test -count=1 ./internal/httpapi`
  - Pass: PASS, no test file changed
  - Result: `Ask` now calls `followSimilar`, looks again after the queue inside `generate`, ends the list entry after the loop, serves `gen.Hit`; `SIC: h.sicArm()` in the record; httpapi tests pass, no test file changed

- [x] 3.7 The switches. `sicFromEnv(lookup, configID, writesOff, scopeOn)`: unset means off; only `on` and `off` are accepted, so an empty
  value is an error; `on` needs configuration 5, cache writes on and the scope arm off. `limitsFromEnv(lookup)`: `TIME_LIMITS` is `on`, `off`
  or unset; unset means on when `RUN_ID` is unset or empty, and off otherwise; off sets `Embed`, `Retrieve` and `Answer` to zero and keeps
  `SICWait`. Both run right after `writesFromEnv`. Set `handler.SIC` and `handler.Limits` beside the other fields, **not** inside `if configID
  == 5`. After the `config_id=` start line print `gateway: sic=%s time_limits=%s`, read back from the handler (`SICName()`,
  `TimeLimitsName()`). `runCounts` gains `TimeLimits`, filled in `finishRun`; `incomplete` says `%d request(s) ran into a time limit
  (interfaces.md §H rule 13)`.
  - Files: `gateway/cmd/gateway/main.go`, `gateway/internal/httpapi/sic.go`, `gateway/internal/httpapi/limits.go`
  - Run: `cd gateway && go test -count=1 ./cmd/gateway`
  - Pass: PASS, no test file changed
  - Result: `main.go` gains `sicFromEnv`, `limitsFromEnv`, the handler fields, the `sic=... time_limits=...` start line and `runCounts.TimeLimits`; `SICName()`/`TimeLimitsName()` added; cmd/gateway tests pass, no test file changed

- [x] 3.8 The manifest: `sic` joins `ARM_KEYS`, `OPTIONAL_ARM_KEYS` and `LOG_ARM_KEYS`, and `parse_gateway_log` reads it from
  `gateway: sic=(on|off) time_limits=(?:on|off)\b` as an optional value, like `scope_arm`.
  - Files: `experiments/scripts/run_manifest.py`
  - Run: `DATASET_VERSION=v1 pytest experiments/tests -q -k 'run_manifest or sweep or point_metrics'`
  - Pass: PASS, no test file changed
  - Result: `sic` joins `ARM_KEYS`, `OPTIONAL_ARM_KEYS`, `LOG_ARM_KEYS`; `parse_gateway_log` reads it from the new start line; 304 manifest/sweep/point_metrics tests pass (run as `python3 -m pytest`), no test file changed

## Phase 4 — Tests

Every SIC test in `sic_test.go` sets `hs.h.SIC = true` and `hs.h.Epoch = &fakeEpoch{v: testEpoch}`, and ends with one helper, `sicRecords`. It
runs `hs.records(t)`, then checks that `hs.h.Similar.Len()` is 0 and that every record has `sic: "on"` and holds I3 and I4
(`interfaces.md` §H).

- [x] 4.1 `Similar` alone: the most similar entry wins; below τ, another partition, another epoch and NaN do not join; the same key leads; 20
  goroutines released together give exactly one leader; `End` twice and `End(nil)` are safe; only the first `End` sets `Answered`.
  - Files: `gateway/internal/coalesce/similar_test.go` (new)
  - Run: `cd gateway && go test -race ./internal/coalesce`
  - Pass: PASS
  - Result: added `coalesce/similar_test.go` (8 tests incl. 20 goroutines, NaN, End twice); `go test -race ./internal/coalesce` PASS

- [x] 4.2 Conditions 1 and 7, and 6(a).
  - `TestFiveWordingsMakeOneGeneration`: condition 1, first part, word for word. Also: the four hits have `sic_outcome` `reused` and a
    `sic_wait_ms`; the leader has neither.
  - `TestOnlyDifferentQuestionsRunSideBySide`: condition 1, second part, with 4 permits.
  - `TestSICOffIsTodaysPath`: `SIC` false, 2 permits, two similar questions at once: 2 `Answer` calls and one
    `NearestTier2InNamespace` call each.
  - `TestNoFollowerWakesBeforeTheSave`: `slowStore`; while `PutTier2` is held, the follower has not returned and the list has one entry.
  - Files: `gateway/internal/httpapi/sic_test.go` (new)
  - Run: `cd gateway && go test -race -count=1 -run 'TestFive|TestOnly|TestSIC|TestNoFollower' ./internal/httpapi`
  - Pass: PASS
  - Result: added `httpapi/sic_test.go` with `sicHarness`, `sicRecords` and the 4 tests; `go test -race -count=5` PASS

- [x] 4.3 Condition 2, one test each:
  - an edit during the wait (epoch 8 and new text in the fakes and in `fakeEpoch`): the follower embeds once, retrieves twice, gets the new
    text, and its `dataset_epoch_at_retrieval` is 8;
  - the leader fails; is shed (a real shed is instant, so the test holds a list entry itself with `Similar.Lead` and ends it as not
    answered); its client leaves; panics (through `httptest.NewServer`, because `net/http` recovers the panic, and with the log read by
    `readJSONL`, as `TestARealDisconnectIsRecordedAbandoned` avoids `hs.records`). The follower is answered each time;
  - the leader's answer is the fallback (`NoAnswer`): the follower runs its own generation;
  - the gate refuses (the leader's text has words that are in no chunk): the follower runs its own generation, `refusal_cause` `SUPPORT`;
  - below τ, another product, another namespace (the hook makes most chunks of one retrieval policy chunks, with a `kettle` chunk first):
    `Similar.Waiters()` stays 0.
  - Files: `gateway/internal/httpapi/sic_test.go`
  - Run: `cd gateway && go test -race -count=1 -run 'TestSICNever' ./internal/httpapi` (name these tests `TestSICNever…`)
  - Pass: PASS
  - Result: added 10 `TestSICNever...` tests to `sic_test.go` (edit, fails, shed, client leaves, panic, fallback, support gate, below tau, other product, other namespace); `go test -race -count=5` PASS

- [x] 4.4 Condition 3, with 4 permits where it says so:
  - `TestAFailedLeaderIsFollowedByOneGeneration`: 4 permits, four followers, the first `Answer` fails. The second `Answer` is held until
    3 requests wait again. Total 2 `Answer` calls, and 3 of the followers are `TIER2_HIT`;
  - `TestAnEditIsFollowedByOneGeneration`: the same with an edit instead of a failure, and every follower gets the new text;
  - `TestAFollowerWhoseClientLeavesIsAbandoned`: nothing is written, `sic_outcome` `left`, and the leader is answered;
  - `TestAFollowerWhoseClientLeftNeverGenerates`: the follower's client leaves, and **then** the leader's `Answer` fails. Still 1 `Answer` call;
    the follower is `ABANDONED`, nothing is written to it, and its record has no `tier2_search_failed`;
  - `TestAFollowerWhoseClientLeftAtTheSameMoment`: `waitForSimilar` called 100 times with an ended context **and** an ended leader returns `left`
    every time (Go's `select` alone would pick one at random);
  - `TestNoClientMeansNoNewRun` (SIC off, in `leader_left_test.go`): two requests share the leader's words. Their clients leave, then the leader's
    client leaves. Still 1 `Answer` call, three `ABANDONED` records, and 0 permits in use;
  - `TestTwentySimilarRequestsHaveOneLeader`: 20 wordings released together: 1 `Answer` call and 19 hits;
  - `TestOneWaitLimitCoversAllWaits`: `Limits.SICWait` 600 ms, a first leader that fails after about 400 ms and a second one that is held:
    the follower's `sic_wait_ms` is under 900 (a limit for each wait would give about 1,000), with `sic_outcome` `timeout`.
  - Files: `gateway/internal/httpapi/sic_test.go`, `gateway/internal/httpapi/leader_left_test.go`
  - Run: `cd gateway && go test -race -count=3 -run 'TestAFailedLeaderIs|TestAnEditIs|TestAFollowerWhose|TestNoClient|TestTwenty|TestOneWait' ./internal/httpapi`
  - Pass: PASS three times
  - Result: added 7 tests to `sic_test.go` and `TestNoClientMeansNoNewRun` to `leader_left_test.go`; `go test -race -count=3` PASS (3 of 3). The second running question in `TestOneWaitLimitCoversAllWaits` is a list entry held by the test, as in the shed case

- [x] 4.5 Conditions 4, 5 and 11 with SIC on.
  - `TestAQueuedRequestLooksAgain`: 1 permit, queue 4, a `headphones` request holds the permit. A `kettle` question and a second one with the same
    words wait. `seedHit` writes a similar entry, then the gate opens. Both are `TIER2_HIT` on it with `queue_reused` and no `coalesced`; `Answer`
    was called once in all, and the permit is free. The same scene with SIC off makes 2 `Answer` calls;
  - `TestSICSameWordsAfterAnEdit`: the scene of step 1.2 with SIC on;
  - `TestALeaderThatLeavesCostsOneGeneration`: 4 permits; A, two requests with A's words and two similar ones; A's client leaves. One new `Answer`
    call, and all four are answered.
  - Files: `gateway/internal/httpapi/sic_test.go`
  - Run: `cd gateway && go test -race -count=3 -run 'TestAQueuedRequest|TestSICSameWords|TestALeaderThatLeaves' ./internal/httpapi`
  - Pass: PASS three times
  - Result: added 5 tests to `sic_test.go` (queued request on/off, same words after an edit, at one epoch, no retrieval on/off, leader that leaves with 4 permits); `go test -race -count=3` PASS

- [x] 4.6 Condition 10: one test per row of its table, with a limit of 100 ms and a fake that never answers.
  - Embedding: a `MISS`, `timeouts` `["embed"]`. Retrieval: a `MISS`, `["retrieve"]`.
  - LLM answer: `502`, `GENERATION_FAILED` and not `ABANDONED`, `["answer"]`, and 0 permits in use after. A request with the same words that shared
    the run gets the same `502` and the same mark.
  - SIC follower: `sic_outcome` `timeout`, no `timeouts` key, then a normal miss.
  - `DefaultLimits` is 5 s, 15 s, 30 s, 20 s.
  - Files: `gateway/internal/httpapi/limits_test.go` (new)
  - Run: `cd gateway && go test -race -count=3 -run 'TestLimit' ./internal/httpapi` (name these tests `TestLimit…`)
  - Pass: PASS three times
  - Result: added `httpapi/limits_test.go` (embedding, retrieval, answer with a sharer, SIC wait, defaults); `go test -race -count=3 -run TestLimit` PASS

- [x] 4.7 Condition 6(b): after `EnsureCacheIndex`, 200 times: `PutTier2` in its own namespace, then at once `NearestTier2InNamespace`. Count the
  searches that find the entry; the test fails unless it is 200. Follow `tier2_product_test.go` (`testredis`, `dropCacheIndexAtEnd`).
  - Files: `gateway/internal/cache/tier2_visible_test.go` (new)
  - Run: `make test-go GO_TEST_PKGS=./internal/cache/`
  - Pass: PASS. If it finds fewer than 200, **stop**: the design rests on this (U1)
  - Result: added `cache/tier2_visible_test.go`; `make test-go GO_TEST_PKGS=./internal/cache/` PASS, the search found the new entry 200 of 200 times (U1 holds)

- [x] 4.8 Conditions 8 and 10, the start side. A table test of `sicFromEnv` (unset, `on`, `off`, empty, `ON`, `1`; each wrong combination names its variable).
  A table test of `limitsFromEnv` (both defaults, `on` with `RUN_ID`, a wrong value). `incomplete(runCounts{TimeLimits: 1})` and `finishRun` with a
  marked record both refuse the run, as in `tier2_search_error_test.go`. A text test of `main.go`, as in `config_wiring_test.go`: both parses
  come before Redis, both fields are set once, and the new start line comes after them.
  - Files: `gateway/cmd/gateway/sic_env_test.go` (new), `gateway/cmd/gateway/limits_env_test.go` (new)
  - Run: `cd gateway && go test -count=1 ./cmd/gateway`
  - Pass: PASS
  - Result: added `cmd/gateway/sic_env_test.go` (SIC table, main.go text test) and `limits_env_test.go` (limits table, INCOMPLETE verdict, finishRun); `go test ./cmd/gateway` PASS

- [x] 4.9 Condition 9, the manifest, in the style of `test_run_manifest_scope.py`: the arm is read from the records; the log line is read; a run whose log
  and records differ is refused; an older run has no `sic` key and still passes.
  - Files: `experiments/tests/test_run_manifest_sic.py` (new)
  - Run: `DATASET_VERSION=v1 pytest experiments/tests -q -k run_manifest`
  - Pass: PASS
  - Result: added `experiments/tests/test_run_manifest_sic.py` (12 tests incl. an older run); `-k run_manifest` 198 passed

## Phase 5 — Documents

- [x] 5.1 ADR-040: an index row after ADR-039's, and an entry at the end of the file in the form of ADR-037. Content: design.md, "ADR-040 will say". Decided
  by the author, by approving the design of this trail, 2026-12-04. Amends ADR-003 for `SIC=on` only. Invalidates: none.
  - Files: `docs/decisions.md`
  - Run: `grep -c "ADR-040" docs/decisions.md`
  - Pass: at least 2
  - Result: added the ADR-040 index row and entry to `decisions.md`, and a note in ADR-003's status; `grep -c ADR-040` = 3

- [x] 5.2 `interfaces.md` v0.43: the header, the "Current version" line and a row in the version table. In §H: the four keys of design D3; run rule 13 (a run
  with any record that has `timeouts` is not admissible); `t_search_ms` is the sum of a request's searches; a `TIER2_HIT` with `sic_outcome` holds waiting
  time and is left out of hit latency; `ABANDONED` is only a client that left (F-D is fixed); and the start line of step 3.7.
  - Files: `docs/contracts/interfaces.md`
  - Run: `grep -n "v0.43\|sic_outcome\|Run rule 13" docs/contracts/interfaces.md | cut -c1-120`
  - Pass: all three appear
  - Result: `interfaces.md` is at v0.43: header, current-version line, version row, four §H keys plus `cache` ABANDONED and `t_search_ms` rows, the start line, run rule 13; the grep finds v0.43, sic_outcome and Run rule 13

- [x] 5.3 `architecture.md`: the `coalesce/` row (it also lists similar running questions) and the Miss path (the SIC wait comes before `coalesce`). `super-plan.md`:
  the two notes that say "while F-D stands" and "next to F-D" get a short dated remark that 7.0a fixed F-D. Do not mark item 7.0a: `/done` does.
  - Files: `docs/architecture.md`, `docs/super-plan.md`
  - Run: `git diff --stat docs/`
  - Pass: only the files of phase 5, plus the paused sweep's `plan.md` that was already changed
  - Result: `architecture.md` (tree, `coalesce/` row, Miss row, Miss path) and `super-plan.md` (two F-D notes, dated) edited; `git diff --stat docs/` lists those, `decisions.md`, `interfaces.md` and the sweep's `plan.md` (already changed)

## Phase 6 — Run and verify

- [x] 6.0 `make verify`
  - Pass: exits 0; any SKIPPED target listed by name
  - Result: `make verify` exit 0 (go vet, go test ./..., ruff, rag 143 passed, experiments 1,948 passed); no SKIPPED line in the output
- [x] 6.1 Done condition 1 — `cd gateway && go test -count=1 -v -run 'TestFiveWordings|TestOnlyDifferent' ./internal/httpapi`
  - Pass: both PASS
  - Result: `TestFiveWordingsMakeOneGeneration` and `TestOnlyDifferentQuestionsRunSideBySide` PASS
- [x] 6.2 Done condition 2 — `cd gateway && go test -count=1 -v -run 'TestSICNever' ./internal/httpapi`
  - Pass: every case of condition 2 is in the list and PASSes
  - Result: all 10 `TestSICNever...` cases PASS (edit, leader fails, shed, client leaves, panic, fallback, support gate, below tau, other product, other namespace)
- [x] 6.3 Done condition 3 — `cd gateway && go test -race -count=1 ./internal/coalesce ./internal/httpapi`
  - Pass: PASS, no race reported
  - Result: `go test -race -count=1 ./internal/coalesce ./internal/httpapi` PASS, no race reported
- [x] 6.4 Done condition 4 — `cd gateway && go test -count=1 -v -run 'TestAQueuedRequest' ./internal/httpapi`
  - Pass: PASS
  - Result: `TestAQueuedRequestLooksAgain` PASS (sic on and sic off)
- [x] 6.5 Done condition 5 — `cd gateway && go test -count=1 -v -run 'TestSameWords|TestSICSameWords' ./internal/httpapi`, and read `evidence/fail-first-epoch.txt`
  - Pass: PASS now; the saved file shows the FAIL on today's code
  - Result: 5 tests PASS now (plus 2 subtests); `evidence/fail-first-epoch.txt` shows the FAIL on today's code (Answer called 1 time, want 2; old text served)
- [x] 6.6 Done condition 6 — `TestNoFollowerWakesBeforeTheSave`, and `make test-go GO_TEST_PKGS=./internal/cache/`
  - Pass: both PASS
  - Result: `TestNoFollowerWakesBeforeTheSave` PASS; `make test-go GO_TEST_PKGS=./internal/cache/` PASS (the 200-of-200 test included)
- [x] 6.7 Done condition 7 — `TestSICOffIsTodaysPath`, then `git diff --stat -- '*_test.go' '*/tests/*'`
  - Pass: PASS, and the diff lists no file
  - Result: `TestSICOffIsTodaysPath` PASS; `git diff --stat -- '*_test.go' '*/tests/*'` lists no file
- [x] 6.8 Done condition 8 — `cd gateway && go test -count=1 -v -run 'SIC' ./cmd/gateway`
  - Pass: PASS
  - Result: `go test -run SIC ./cmd/gateway` PASS (the SIC table, 15 cases, and the main.go text test)
- [x] 6.9 Done condition 9 — `DATASET_VERSION=v1 pytest experiments/tests -q -k run_manifest_sic`, and
  `grep -n "ADR-040" docs/decisions.md && grep -n "Current version: v0.43" docs/contracts/interfaces.md`
  - Pass: PASS; both lines are found; `sicRecords` is called in every test of `sic_test.go` except the panic case, which makes the same checks itself
  - Result: 12 manifest tests PASS; ADR-040 found in `decisions.md` (index row, ADR-003 note, entry), `Current version: v0.43` found; every test of `sic_test.go` calls `sicRecords` (the three `TestSICNeverWaits...` through `runSideBySide`) except the panic test (checks by hand), `TestSICOffIsTodaysPath` (SIC off, `sic` must say off) and `TestAFollowerWhoseClientLeftAtTheSameMoment` (no harness)
- [x] 6.10 Done condition 10 — `cd gateway && go test -count=1 -v -run 'Limit' ./internal/httpapi ./cmd/gateway`
  - Pass: one PASS for each row of the table, both defaults, and the INCOMPLETE verdict
  - Result: PASS for the 4 table rows (`TestLimitEmbedding`, `Retrieval`, `Answer`, `SICWait`), both defaults (`TestLimitDefaults`, `TestLimitsFromEnv`) and the INCOMPLETE verdict (`TestIncompleteNamesTimeLimits`, `TestFinishRunCountsTimeLimits`)
- [x] 6.11 Done condition 11 — `cd gateway && go test -count=1 -v -run 'TestALeaderThatLeaves|TestALiveFollower|TestAFailedLeaderRecords' ./internal/httpapi`,
  and read `evidence/fail-first-leader-left.txt`
  - Pass: PASS now; the saved file shows the FAIL on today's code
  - Result: `TestALeaderThatLeaves...` (3), `TestALiveFollower...` and `TestAFailedLeaderRecords...` PASS now; `evidence/fail-first-leader-left.txt` shows both FAILs on today's code (502 and an empty 200)

## Phase 7 — A fix found in the main session's check (design.md §4)

- [x] 7.1 A failing test: with the limits on, an ordinary failure of the embedding, the retrieval or the answer has no `timeouts` mark.
  - Files: `gateway/internal/httpapi/limits_test.go`
  - Run: `cd gateway && go test -count=1 -run 'TestLimitIsNotBlamed' ./internal/httpapi`
  - Pass: **FAILS** on all three calls
  - Result: failed on all three; output in `evidence/fail-first-limit-blamed.txt`
- [x] 7.2 `limitRanOut` asks whether the deadline passed, not whether the context ended.
  - Files: `gateway/internal/httpapi/limits.go`
  - Run: `cd gateway && go test -race -count=3 -run 'Limit|OneWait' ./internal/httpapi`
  - Pass: PASS three times
  - Result: passes three times with the race detector

## Phase 8 — A queued request no longer looks in the cache again (the author, at the review, 2026-12-04)

The design changed first: see the `Status` lines of design.md. Condition 4 is gone, and steps 4.5 and 6.4 above stay as they were run.

- [x] 8.1 Remove the second look from the code: the block in `generate` that runs when `permit.Waited > 0`, the field `generation.Hit`, the
  `gen.Hit` case after the error switch, the `view = m.view` line after the `DoAt` loop, and the constant `sicQueueReused`. Fix the comments
  that name `queue_reused` or "after the queue" (`evallog.go` too). Nothing else in `Ask` changes: the SIC wait before the generation,
  the `DoAt` loop, `markLeft` and the time limits stay.
  - Files: `gateway/internal/httpapi/handler.go`, `gateway/internal/httpapi/sic.go`, `gateway/internal/telemetry/evallog.go`
  - Run: `cd gateway && go vet ./internal/httpapi ./internal/telemetry`
  - Pass: vet reports only names that step 8.2 removes from `sic_test.go`, or nothing
  - Result: removed the look after the queue in `generate`, `generation.Hit`, the `gen.Hit` case, the `view = m.view` line and `sicQueueReused`; fixed the comment in `evallog.go`; vet clean
- [x] 8.2 Remove `TestAQueuedRequestLooksAgain`, and its helper `queuedScene` if nothing else uses it, from `sic_test.go`. Both are new in this
  task. Change no other test: if one fails, stop and report.
  - Files: `gateway/internal/httpapi/sic_test.go`
  - Run: `cd gateway && go test -race -count=3 ./internal/coalesce ./internal/httpapi`
  - Pass: PASS three times
  - Result: removed `TestAQueuedRequestLooksAgain` and `queuedScene` from `sic_test.go`; `go test -race -count=3 ./internal/coalesce ./internal/httpapi` PASS, no other test changed
- [x] 8.3 Documents. `interfaces.md` §H: the `sic_outcome` row loses `queue_reused` and "or was served after its wait in the permit queue". The
  version stays v0.43, because it is not committed yet. ADR-040 gains one bullet: a queued request does not look in the cache again before it
  generates, because a simulation (not citable) showed almost no gain.
  - Files: `docs/contracts/interfaces.md`, `docs/decisions.md`
  - Run: `grep -rnE "queue_reused|QueueReused|gen\.Hit" gateway experiments docs/contracts docs/decisions.md docs/architecture.md`
  - Pass: no output
  - Result: `interfaces.md` `sic_outcome` row (and the `t_search_ms` row) lose the queue case, still v0.43; ADR-040 gains the bullet; the grep prints nothing
- [x] 8.4 `make verify`
  - Pass: exits 0; any SKIPPED target listed by name
  - Result: `make verify` exit 0, no SKIPPED line (rag 143 passed, experiments 1,948 passed)
