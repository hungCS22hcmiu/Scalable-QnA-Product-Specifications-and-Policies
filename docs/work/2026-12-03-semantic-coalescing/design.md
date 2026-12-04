# Semantic in-flight coalescing (SIC)

Status: opened 2026-12-03 · spec approved 2026-12-03 · design approved 2026-12-04 · plan approved 2026-12-04
Spec changed before approval (2026-12-03, the author): the time limits of condition 10 were added.
§3 changed §1–§2 (2026-12-03): **measured runs keep the first three time limits off** (§3 D4: they would have stopped the
sweep); the LLM limit is set in the gateway, not in the RAG service; conditions 4, 5 and 9 each gained one check.
Spec changed after approval (2026-12-04, the author): followers of a failed leader, or after an edit, look at the list again
(conditions 2, 3, 10); **finding F-D is fixed here** (condition 11). Also new: a check with 4 permits (condition 1).
§3 D5 was added after the design's approval, while writing `plan.md` (2026-12-04): details only, no new behaviour.
Condition 3 and D5 now say what happens when a waiting client leaves at any moment (2026-12-04, after the author's question).
Changed at the review (2026-12-04, the author): **a queued request no longer looks in the cache again** (condition 4 is removed). In the
simulation it saved at most about 0.4 LLM runs in a burst and answered nobody more. It never made an answer safer.
Super-plan item: 7.0a — Semantic in-flight coalescing (SIC)

## 1. Spec

**The change.** With `SIC=on`, a Tier-2 miss that is similar to a question already being generated waits for that
answer and then does the normal Tier-2 lookup again, instead of starting its own LLM run. The switch is off by default.

The task also fixes two bugs of same-words coalescing that do not depend on the switch. A question asked just after an edit
can join a run that started before it, and get the old answer (condition 5; found by reading the code). And when the leader's
client leaves, live requests with the same words get an error or an empty `200` (condition 11; known as F-D). It also adds
four time limits (condition 10), so that one stuck call cannot hold a request, or the only permit, for minutes.

Words used below: the **leader** is the request whose LLM run is in progress; a **follower** is a request that waits
for it. "Similar" means the same namespace, the same epoch at retrieval, and a similarity of at least the run's τ.

**Done conditions.** 1 to 6, 8 and 11 are Go tests, run by `make test-go` → PASS.

1. **One generation.** One permit, queue 0, five different wordings of one question in one namespace. The first
   `Answer` is held until the other four wait. Then: `Answer` is called once; the first record is a `MISS` and the
   other four are `TIER2_HIT` on its entry; none is shed. While they wait, the pool has 1 permit in use and 0 queued.
   With 4 permits and one question running: a similar question waits although 3 permits are free, while another product's
   question and a same-product question below τ run at the same time (3 permits in use).
2. **Never a wrong or old answer.** One case each:
   - an edit lands during the wait: the follower reuses nothing, retrieves again with the same vector (no second
     embedding), looks at the list again, and gets the new text;
   - the leader fails, is shed, panics, or its client leaves: the follower looks at the list again, and generates if
     nothing similar is running;
   - the leader's answer is the fallback sentence: the follower runs its own generation;
   - the support gate refuses the leader's answer for the follower: the follower runs its own generation;
   - below τ, another product, or another namespace: the request does not wait at all.
3. **The waiting rules.** A follower waits again only if the leader left no answer or an edit landed, and all its waits
   together last at most 20 s. With 4 permits, a leader that fails while four followers wait is followed by **one** new
   generation, and the other three reuse it. The same holds after an edit. A follower whose client leaves is `ABANDONED`, never
   starts an LLM run, and does not affect the leader. Twenty similar requests released together make exactly one leader. At the
   end of every SIC test the list of running questions is empty. Also run with the race detector:
   `cd gateway && go test -race ./internal/coalesce ./internal/httpapi` → PASS.
4. *(Removed at the review, 2026-12-04. The number stays, so the other conditions keep theirs.)*
5. **The same-words bug.** A test sends the same words twice, with the second retrieval at a newer epoch while the first
   `Answer` is held. On today's code it fails (one generation, the old answer); that output is saved in `evidence/`.
   After the fix there are two generations and the second client gets the new text, with `SIC` off and on. With equal
   epochs there is still one generation. A request whose retrieval failed has no epoch, and never joins a run that has one.
6. **The saved answer is there when a follower looks.** (a) With a slow fake store, no follower wakes before `PutTier2`
   has returned. (b) On the throwaway Redis of `make test-go`, a Tier-2 search straight after `PutTier2` finds the new
   entry 200 times out of 200.
7. **Off means today.** With `SIC` unset or `off`, two similar questions at once make two generations and one Tier-2
   search each. No test that existed before the task is edited: `git diff --stat` over test files lists at most
   `gateway/internal/httpapi/harness_test.go` (scaffolding, see §2). `make verify` exits 0, SKIPPED targets named.
8. **The switch.** A table test in `cmd/gateway`: only `on`, `off` and unset are accepted. `SIC=on` stops the gateway at
   start unless `CONFIG_ID` is 5, cache writes are on and the scope arm is off.
9. **Records.** Every log record names the SIC arm. A request that waited says how it ended and for how long, so its time
   can be left out of the normal hit latency. `run_manifest.py` puts the arm in the manifest, and a new test shows it.
   Invariants I3 and I4 hold on every record of the SIC tests. The ADR (ADR-040) is in force in `docs/decisions.md`, and
   `docs/contracts/interfaces.md` is at v0.43.
10. **The time limits.** One test per row, with a fake that never answers and a short limit set by the test. Another test
    reads the real values.

    | Wait | Limit | When it runs out |
    | :--- | :--- | :--- |
    | Embedding (gateway → Ollama) | 5 s (today 60 s) | the request goes on without a vector, as when an embedding fails |
    | Retrieval (gateway → RAG service) | 15 s (today none) | the request goes on as a miss, as when a retrieval fails |
    | LLM answer (RAG service → Ollama) | 30 s (today 120 s) | Ollama's request is closed, the permit is given back, and the client gets the `502` of a failed generation |
    | SIC follower | 20 s, all its waits together | it stops waiting and goes on as a normal miss |

    The first three are on when `RUN_ID` is unset (the demo) and off in a measured run, unless `TIME_LIMITS=on`. They mark
    the log record, and a run with any such record is not admissible: otherwise a timed-out embedding looks like a normal
    miss and lowers the hit rate with no error. A SIC wait that runs out is only marked. A test shows both defaults.
11. **A client that leaves does not fail the others (F-D).** Three requests have the same words, and the first one's client
    leaves: once during its `Answer`, once while it waits for a permit. One of the other two generates and the other shares
    that answer; neither gets a `502` or an empty `200`. This test fails first on today's code (output in `evidence/`). With
    SIC on, similar questions that wait at the same time add no generation. An LLM failure is still shared, as today.

**Out of scope.**

- Any claim about speed, shed rate or LLM runs saved (item 7.4a). `docs/learning/sic-design.md` has only simulated numbers.
- The slot count and the queue length (item 7.0b), and `v2-burst` (item 7.4a).
- Sharing a fallback answer between followers. Each one runs its own generation.
- A time limit on same-words coalescing. A request that gave up would run the LLM again for the same question, or be told
  "busy" when the answer is almost ready. The LLM limit already ends a stuck run.
- A limit on how many followers may wait. There is none today for the same words either.
- A same-words follower that joined **before** an edit. It gets the leader's answer, as today. Its retrieval was also
  before the edit, and the epoch guard already keeps that answer out of the cache.

## 2. Impact

**Files.**

- `gateway/internal/coalesce/`: a new file for the list of running questions. `coalesce.go` changes for condition 5;
  its key stays the Tier-1 key, because existing tests look a run up by it (`Waiters(key)`).
- `gateway/internal/httpapi/`: `handler.go` (the wait, the second lookup, the epochs, condition 11) and `config.go` (the
  arm). `cascade.go` should not change: the second lookup calls `tryTier2` as it is.
- `gateway/cmd/gateway/main.go` reads `SIC` and refuses wrong combinations; `telemetry/evallog.go` gains the record keys.
- The time limits are set in `httpapi/`, around the three calls. The clients' own limits (60 s, 120 s) stay behind them,
  and no file of the RAG service changes.
- `experiments/scripts/run_manifest.py`: one more optional arm, read as `scope_arm` is.
- New test files for all of these. `httpapi/harness_test.go` may gain behaviour for the new seam (its header allows it);
  no strict check is loosened.
- Docs: `interfaces.md`, `decisions.md`, `super-plan.md` (its F-D notes), `architecture.md` (the `coalesce/` row, the Miss path).

Boundaries hold. `coalesce/` imports no sibling package and never holds a permit. It only says whom to wait for; whether
an answer may be reused is still decided in `reuse/`, by the same rule. `admission/` does not change and stays the only
place that gives out a permit.

**Frozen values touched.** None. SIC has no threshold of its own: it uses the run's τ. The permit count (1), the queue
default (2), `τ_s`, the models and the served prompt do not move. The time limits were never frozen; ADR-040 records them.

**Prior runs invalidated.** None. The seven runs under `experiments/results/` are all configuration 4, sent one question at
a time with `mutation: off`. Nothing was coalesced in them, and no epoch changed. Two of them hold a call that the new
limits would have cut: an embedding of 19.9 s (`2026-11-14T02-18-25_cfg4_scope-on`) and an answer of 30.3 s
(`2026-11-01T21-17-56_cfg4_judgecost`). They stay as recorded: the rule covers runs made after this task.

**Effect on item 6.2 (paused).** No cell has run, so every cell will use this gateway. The sweep runs configurations 1
to 4, where `SIC=on` is refused at start. `sweep.py` does not remove `SIC` from the shell's environment, and an existing
test fixes its list at 15 variables, so this refusal is what protects a cell: it stops the sweep with an error instead of
running with other settings. Two rules follow:

- This task is closed before 6.2's step 3.6, which records the hash of `run_manifest.py`.
- If it is not done when the sweep must start (about 9 Dec), its gateway code is taken out before the first cell, and the
  item moves to Future work. The bug fixes (5 and 11) and the limits (10) can stay if they are finished and tested.

**Contract change.** Yes, `interfaces.md` §H: new record keys, and the rule that a `TIER2_HIT` can include waiting time.
Written by the gateway; read by `run_manifest.py`. §B (the gRPC seam) and §D (the Redis schema) do not change.
`source_chunk_ids`, `t1_key` and `dataset_epoch` keep their meaning. ADR-040 also amends ADR-003 for `SIC=on` only: the
limit "admitted latency is at most (1 + q) service times" no longer holds for a follower, which can wait for leaders
and then again for a permit.

**Measurement change.** Three. First, with `TIME_LIMITS=on`, a run with a timed-out embedding, retrieval or LLM answer is not
admissible (condition 10). Phase 7's overload runs may need another rule, which their own pre-registration entry would set.

Second, only with `SIC=on`: a reused answer counts as a `TIER2_HIT`, but its `t_total_ms` holds the wait
for the leader. A hit-latency or μ_hit figure that includes such records would be wrong, with no error, so the records
are marked (condition 9). Third, in every arm, a live request is no longer counted as `ABANDONED` or `GENERATION_FAILED`
because another client left (condition 11). The sweep sends one question at a time, so this cannot change its results.

**New dependency.** None. No extra LLM or embedding call; the list holds one vector of 768 numbers per running question.

**Cut scope reinstated.** No. SIC reads the vector and the retrieved evidence, never the query text, and predicts nothing.

## 3. Design

**The approach.** SIC is a list of running questions, checked after a Tier-2 miss and before the same-words coalescing. A
follower waits on an entry of that list, then runs the existing Tier-2 lookup again. The alternative it beat: give the
leader's answer to the follower directly, as same-words coalescing does. That is faster by one search, but it needs a second
copy of the namespace, support and purge checks.

### D1. The path of a request

```mermaid
flowchart TD
  A[Tier-1 miss: embed, retrieve] --> B{Tier-2 hit?}
  B -- yes --> H[serve the hit]
  B -- "no, SIC off or skipped" --> S
  B -- "no, SIC on" --> C{wait time left, and a<br/>similar question running?}
  C -- "no, or the same words" --> L[join the list as a leader]
  C -- yes --> W[wait without a permit]
  W -- "client leaves" --> Z[ABANDONED]
  W -- "leader ends, or 20 s in total" --> E{epoch unchanged?}
  E -- no --> R[retrieve again, same vector] --> C
  E -- yes --> N{did the leader<br/>leave an answer?}
  N -- no --> C
  N -- yes --> T{Tier-2 hit now?}
  T -- yes --> H
  T -- no --> L
  L --> S{same words running,<br/>same or newer epoch?}
  S -- yes --> X[wait, then share its result]
  X -- "the leader's client left" --> S
  S -- no --> P[ask for a permit]
  P -- "queue full" --> F[503 busy]
  P -- permit --> G[LLM, save, leave the list, answer]
```

The same path in time, for two shoppers who ask the same thing in different words. A is the leader and B is the follower.

```mermaid
sequenceDiagram
    autonumber
    actor A as Shopper A
    actor B as Shopper B
    participant G as Gateway
    participant S as SIC list
    participant P as Admission
    participant C as Cache
    participant R as RAG service and Ollama

    A->>G: Does this phone support fast charging?
    G->>C: Tier 1 lookup
    C-->>G: miss
    G->>R: embed and retrieve
    R-->>G: chunks and epoch
    G->>C: Tier 2 lookup
    C-->>G: miss
    G->>S: JoinOrLead
    S-->>G: nothing similar, A leads
    Note over G: Same-words coalescing (DoAt) finds no running call
    G->>P: ask for a permit
    P-->>G: permit
    G->>R: generate A's answer

    B->>G: Can I fast-charge this phone?
    Note over G,C: The same lookups as for A, and a Tier 2 miss
    G->>S: JoinOrLead
    S-->>G: wait for A
    Note over B,S: B holds no permit and no queue place. It waits at most 20 s in total

    R-->>G: A's answer
    G->>C: save in both tiers
    G->>P: release the permit
    G->>S: End A, which wakes B
    G-->>A: answer (MISS)

    G->>G: for B, compare the epochs
    alt The epoch changed (an edit landed during the wait)
        G->>R: retrieve again with the same vector
        G->>S: JoinOrLead again
        Note over G,R: B leads, or waits for a new leader. Its answer comes from the new text
    else The epoch is the same
        G->>C: Tier 2 lookup again
        alt A's answer passes every check
            C-->>G: hit
            G-->>B: answer (TIER2_HIT, no LLM run)
        else Nothing can be reused
            C-->>G: miss
            Note over G,R: B goes on as a normal miss and asks for a permit
        end
    end
```

When the first shopper leaves. A2 asks in the same words as A, and B in similar words. The lookups are as above.

```mermaid
sequenceDiagram
    autonumber
    actor A as Shopper A
    actor A2 as Shopper A2
    actor B as Shopper B
    participant G as Gateway
    participant S as SIC list
    participant C as Cache
    participant R as RAG service and Ollama

    A->>G: question
    G->>S: A leads
    G->>R: generate A's answer
    A2->>G: the same words
    G->>S: A2 joins the list
    Note over A2,G: A2 shares A's run (DoAt)
    B->>G: similar words
    G->>S: B waits for A

    A--xG: the client leaves
    G-xR: stop A's run
    G->>S: End A, no answer, which wakes B
    Note over G: A2's client is still there, so A2 calls DoAt again and leads
    G->>R: generate A2's answer
    G->>S: B looks again and waits for A2

    R-->>G: A2's answer
    G->>C: save in both tiers
    G->>S: End A2, which wakes B
    G-->>A2: answer (MISS)
    G->>C: Tier 2 lookup for B
    C-->>G: hit
    G-->>B: answer (TIER2_HIT, no LLM run)
```

- SIC is skipped when there is no vector, no chunks, no namespace, or the Tier-2 search failed. The request is then a
  normal miss.
- **The same words go first.** If a running question has the same Tier-1 key, the request does not wait through SIC. It
  goes on to the same-words coalescing, which shares the answer, as today. It has its own place in the list, so if the first
  client leaves and this request takes over, similar questions that were waiting find it there and wait for it.
- **Waiting again.** If the leader left no answer, or an edit landed, the followers look at the list again. The first one
  leads and the similar ones wait for it, so free permits are not spent on the same question. One 20 s limit covers all the
  waits of a request; when it runs out, the request leads without looking. If there **was** an answer but the follower could
  not reuse it (a fallback, or the support gate refused), it leads without looking too. A fallback would
  probably come back again. After a gate refusal a second wait might help, but nobody has measured how often (U2).
- **A follower joins the list only after its waits.** A request is never in the list while it waits for another one, so two
  requests cannot wait for each other.
- **Leaving the list.** The entry is removed when the leader's coalesced call returns, which is after `Put`, `PutTier2` and
  `Register`. A `defer` removes it again in case of a panic; the second removal does nothing.

### D2. Files

**`gateway/internal/coalesce/similar.go`** (new; imports no sibling package)

```go
type Question struct {
    Key       string    // the Tier-1 key: same words, same product
    Partition string    // lane and namespace
    Epoch     uint64    // at retrieval
    Vec       []float32
}
type Running struct{ /* Question, done channel */ }
func (r *Running) Done() <-chan struct{}
func (r *Running) Answered() bool                                // read after Done: did the leader get an answer?

type Similar struct{ /* mutex, running questions */ }            // the zero value is ready to use
func (s *Similar) JoinOrLead(q Question, tau float64) (wait, mine *Running) // exactly one is non-nil
func (s *Similar) Lead(q Question) *Running                      // join the list without looking
func (s *Similar) End(r *Running, answered bool)                 // safe with nil; only the first call counts
func (s *Similar) Len() int                                      // test seam
func (s *Similar) Waiters() int                                  // test seam
```

`JoinOrLead` looks and joins under one lock. It returns the most similar running question with the same partition, the same
epoch and a cosine of at least τ. The cost is one dot product per running question, and there are only a few.

**`gateway/internal/coalesce/coalesce.go`** (the same-words bug)

```go
func (g *Group[T]) DoAt(key string, epoch uint64, fn func() (T, error)) (T, error, bool)
func (g *Group[T]) Do(key string, fn func() (T, error)) (T, error, bool) // = DoAt(key, 0, fn)
```

A caller joins a running call only when that call's epoch is the same or newer. Epoch 0 means "unknown" (the retrieval
failed) and joins only another 0. A newer caller takes over the key. An unknown caller that cannot join runs alone and does
not take the key. `release` deletes the key only if it still points to its own call.

**When the leader's client leaves (F-D).** `DoAt` itself does not choose a new leader. The handler calls it in a loop: the
leader's function marks its error as `errLeaderLeft` when its own request context has ended, and a sharer whose client is still
there calls `DoAt` again. The first one leads and the others share. Each round removes a client that left, so the loop ends. A
shed, a real LLM failure and an LLM time limit carry no such mark and are shared, as today.

Both fixes apply in every configuration. An old answer that arrives through coalescing would be charged to the cache in item
6.5, where `(3, on)` must show only the staleness of its cache.

**`gateway/internal/httpapi/`**

- `tier2_serve.go` (new): three parts of `Ask` moved out, because they now run from more than one place.
  `lookupTier2(...) tier2Outcome`; `describeTier2(rec, outcome, retrieved)`, which clears every Tier-2 field of the record
  before it fills them; `serveTier2Hit(...)`. The first lookup behaves as today.
- `sic.go` (new): `waitForSimilar(ctx, r) (outcome string, waited time.Duration)` and `epochUnchanged(retrieved) bool`. The
  second is false when the epoch cannot be read, so nothing is reused. The 20 s deadline is set once, at the first wait.
- `limits.go` (new): `type Limits struct { Embed, Retrieve, Answer, SICWait time.Duration }` (zero means no limit),
  `DefaultLimits`, and `withLimit(ctx, d)`.
- `handler.go`: the fields `SIC bool`, `Similar coalesce.Similar` and `Limits Limits`, all zero by default, which is today's
  path.

**`gateway/cmd/gateway/main.go`**: `sicFromEnv` and `limitsFromEnv`, read before any connection opens, as the other
switches are. One new start line, read back from the handler: `gateway: sic=<on|off> time_limits=<on|off>`.

**`gateway/internal/telemetry/evallog.go`**: the keys of D3, and a counter of records with a timeout. `main.go` adds it to the
reasons a run is INCOMPLETE. Rule 6 then refuses the run, so `run_manifest.py`'s rules do not change.

**`experiments/scripts/run_manifest.py`**: `sic` joins `ARM_KEYS`, `OPTIONAL_ARM_KEYS` and `LOG_ARM_KEYS`.

**Docs**: ADR-040; `interfaces.md` v0.43 (§H: the keys of D3, run rule 13 for time limits, and `t_search_ms` as the sum of a
request's searches); `architecture.md` (the `coalesce/` row and the Miss path).

### D3. The log

| Key | Present | Value |
| :--- | :--- | :--- |
| `sic` | every record | `on` or `off` |
| `sic_outcome` | only if it waited for a leader | `reused`, `alone`, `timeout`, `left` |
| `sic_wait_ms` | only if it waited for a leader | all its waits together |
| `timeouts` | only if a limit ran out | a list of `embed`, `retrieve`, `answer` |

A hit after a wait is a `TIER2_HIT` with `sic_outcome` `reused`. A hit-latency figure keeps only the records
with no `sic_outcome`.

### D4. Why measured runs keep the time limits off

Six runs recorded their embedding times. In one of them, the second request waited 19.9 s for its embedding, right after the
models had loaded. With a 5 s limit, that run would not count.

Every sweep cell starts after `ollama stop`, so every cell loads its models the same way. One in six is a rough rate from one
event, but it would mean about 9 of the 52 cells. The sweep also does not repeat such a run by itself. `sweep.py` stops on it,
and stops again at every resume, until the author moves the run away by hand.

In the sweep, a slow call costs only time: the questions go one by one and the answer is still right. So a measured run waits, as
today. Phase 7 sets `TIME_LIMITS=on` if its design needs the limits. The SIC limit does not depend on this switch.

### D5. Details the plan needs

**The wait, in code.** `m` holds the vector, the retrieval, the last Tier-2 outcome and its view (`missState`).

```go
func (h *Handler) followSimilar(ctx context.Context, req askRequest, key string, m *missState,
	rec *telemetry.Record, t *stageTimings) (mine *coalesce.Running, end followEnd) {
	var deadline time.Time // one limit for all the waits, set at the first one
	left := func() (*coalesce.Running, followEnd) { rec.SICOutcome = sicLeft; return nil, followLeft }
	for h.sicApplies(m) {
		q := m.question(key)
		if !deadline.IsZero() && !time.Now().Before(deadline) {
			return h.Similar.Lead(q), followGenerate
		}
		wait, lead := h.Similar.JoinOrLead(q, h.Thresholds.Tau)
		if lead != nil {
			return lead, followGenerate
		}
		if deadline.IsZero() && h.Limits.SICWait > 0 {
			deadline = time.Now().Add(h.Limits.SICWait)
		}
		outcome, waited := waitForSimilar(ctx, wait, deadline) // sicAlone (the leader ended), sicTimeout or sicLeft
		rec.AddSICWait(outcome, waited)
		if outcome == sicLeft {
			return left()
		}
		if !h.epochUnchanged(m.retrieved) {
			h.retrieveAgain(ctx, req, m, rec, t) // and NO lookup: see below
			if ctx.Err() != nil {
				return left()
			}
			continue
		}
		if outcome == sicTimeout || !wait.Answered() {
			continue
		}
		m.lookup(ctx, h, req, rec, t)
		if ctx.Err() != nil {
			return left()
		}
		if m.t2.Served {
			rec.SICOutcome = sicReused
			return nil, followHit
		}
		return h.Similar.Lead(q), followGenerate
	}
	return nil, followGenerate
}
```

- **A client that leaves while its request waits.** `ctx` is the request's own context. `waitForSimilar` returns `sicLeft` whenever it has
  ended, even if the leader ended at the same moment. The two later checks cover the retrieval and the lookup. `m.lookup` leaves the
  record alone when `ctx` has ended: a search cut short by the client is not a failed search, and must not void a run (rule 12).
- **`sicApplies`**: `h.SIC`, a vector, at least one chunk, a namespace, and no failed search.
- **No lookup straight after an edit.** An edit advances the epoch first and purges after (`interfaces.md` §E). A lookup between
  the two could still find the old answer.
- **`retrieveAgain`** replaces `m.retrieved` (nil if it fails) and sets an outcome with the new lane and namespace and no candidate.
  The record then names the new chunks and epoch, and no judged candidate.
- **`describeTier2`** clears every Tier-2 field first, except two that stay once set: `Tier2SearchFailed` (rule 12 must still void the
  run) and `InvalidatedEntryID` (it names the first one met).

**The generation, in code.** `generate` is today's closure.

```go
for {
	gen, err, shared = h.Generations.DoAt(t1Key, epochOf(m.retrieved), generate) // 0 when there is no retrieval
	if !(shared && errors.Is(err, errLeaderLeft) && ctx.Err() == nil) {
		break
	}
}
h.Similar.End(mine, err == nil)
```

- **`DoAt`**, with running epoch R and caller epoch C: join when both are 0, or when C > 0 and R ≥ C. Otherwise a caller with C > 0 takes
  the key, and a caller with C = 0 runs alone without it.
- **`errLeaderLeft`** wraps the closure's error (`%w: %w`) when the closure's own `ctx` has ended. `ErrShed` is never wrapped.
- **Same words, and the client leaves.** The request stays in `DoAt` until the run ends, as today. It holds no permit and no queue place,
  and the `ctx.Err() == nil` of the loop keeps it from starting a new run.
- **A time limit that ran out** becomes `errAnswerLimit`, which wraps no context error, so it is a `502` for the leader and its sharers.
  The gRPC server can report the deadline a moment before the client's own timer, so the check also accepts the status code
  (`ragclient.IsDeadline`), and only when a limit is set and the request's own context is alive.

### Failure modes, silent ones first

1. **A follower wakes before the answer is saved,** or Redis has not indexed it yet. It finds nothing and runs the LLM. SIC
   then looks useless, with no error. Condition 6.
2. **An old answer after an edit.** The epoch is compared after every wait, and the purge check runs as on any hit.
   Conditions 2 and 5.
3. **The record mixes two lookups:** a hit with the similarity of the first, refused candidate. False hits are then counted
   under the wrong cause. `describeTier2` clears the fields first. Condition 9 (I3, I4).
4. **Waiting time counted as hit speed.** μ_hit comes out too low. Condition 9 (`sic_outcome`).
5. **A leader that never leaves the list.** Every similar question waits 20 s for nothing, and then gets a correct answer.
   Condition 3 (an empty list after each test, the panic case included).
6. **A time limit filed as "the client left".** The request then leaves the failure count. The handler checks that the
   client's own context is still alive. Condition 10.
7. **SIC or the limits on in the sweep by accident.** `SIC=on` is refused outside configuration 5. A stray `TIME_LIMITS=on`
   shows in the start line, and a timeout makes the run INCOMPLETE. Conditions 8 and 10.
8. **Moving code out of `Ask` changes today's path.** Condition 7: the existing tests, unedited.
9. **A live request fails because another client left (F-D).** It gets an error or an empty `200`, and a load test can count
   the empty one as a success. Condition 11.
10. **Followers of a failed leader run the LLM together.** Every answer is right, but free permits are spent on one question. The
    test uses 4 permits. Condition 3.

### Edge cases

- **A lookup just before the save.** A request can miss in Tier 2, then reach the list just after the leader left it. It runs
  the LLM once more. The answer is right and the gap is microseconds, so nothing guards it.
- **Many followers and no reusable answer** (a fallback). They all ask for a permit together, and admission control refuses
  those that do not fit. The ones in the queue each run the LLM.
- **The LLM is down, or the queue is full.** Each new leader fails at once and wakes the rest, so they fail one after another.
  Every round removes one request, and the 20 s limit still holds.
- **The leader's client leaves in the middle of the LLM run.** Ollama's run is stopped, as today, and the new leader starts from
  the beginning. The work done so far is lost, but every waiting client gets an answer.
- **The leader's client leaves after the LLM has answered, but before the save in Tier 2 is done.** The save can then fail. The
  followers are told there is an answer, find nothing, and all ask for a permit together, so some can get a `503`. No answer is
  wrong, and the gap is a few milliseconds, so nothing guards it. A save that fails in Redis has the same effect.
- **An edit while a request is in the queue.** It reuses nothing and generates from its chunk IDs. `Answer` reads their current
  text, as today.
- **A timed-out LLM answer.** The gateway's deadline ends the RPC, and the RAG service then closes its Ollama request, as it does
  when a client leaves (`rag/tests/test_server_cancel.py`). Ollama can stay busy a little longer (F-L's residual).

### Unknowns

- **U1. Is a new entry searchable at once?** Reasoned: Redis indexes a hash while it writes it. Condition 6(b) settles it.
- **U2. How often can a follower really reuse the answer?** The draft assumes 85 %. With the support gate on it may be much
  lower: in an exploratory `v1` run (2026-11-15, `citable: no`) the gate refused 71 of the 167 candidates it judged. Item 6.2
  decides whether configuration 5 has the gate, and item 7.4a measures the share (`sic_outcome`).
- **U3. The RAG service runs 4 RPCs at a time** (`server.py`, `max_workers=4`). With 1 slot that is enough. With 4 slots, four
  answers would fill it, and every `Retrieve` would wait for one to end. This is for item 7.0b, not this task.

### ADR-040 will say

SIC is an arm, off by default, in configuration 5 only. It has no threshold of its own. A follower never copies an answer,
and waits again only if the leader left none or an edit landed. The same-words rule now compares epochs, and a client that
leaves no longer fails the others (F-D). The four time limits, and where they are off. ADR-003's waiting limit does not hold
for a SIC follower.

### Verification

| Condition | Shown by |
| :--- | :--- |
| 1, 2, 6a | `httpapi/sic_test.go`, on the existing harness with a fake epoch source |
| 3 | `httpapi/sic_test.go`, `coalesce/similar_test.go`, and the `-race` command |
| 5 | `httpapi/coalesce_epoch_test.go`, run first on today's code; `coalesce/epoch_test.go` for `DoAt` |
| 6b | `cache/tier2_visible_test.go`, on the throwaway Redis |
| 7 | `httpapi/sic_test.go` with the switch off; `git diff --stat`; `make verify` |
| 8 | `cmd/gateway/sic_env_test.go` |
| 9 | `httpapi/sic_test.go` checks every record; `experiments/tests/test_run_manifest_sic.py`; the two documents |
| 10 | `httpapi/limits_test.go`; `cmd/gateway/limits_env_test.go`, for the defaults and the INCOMPLETE verdict |
| 11 | `httpapi/leader_left_test.go`, run first on today's code; the existing `abandon_test.go` and `generatems_test.go`, unedited |

The tests need three more things from the fakes: a retrieval epoch and an answer that a test can change, and an embedder and a
`Retrieve` that can hang. They go in a new file, `httpapi/sic_seams_test.go`, so `harness_test.go` is not edited.

## 4. Findings

**An ordinary failure was marked as a time limit** (2026-12-04, found by the main session while it read the executor's code).

- **Cause.** The gateway cancels the limited context as soon as a call returns, and `limitRanOut` then asked only whether that context
  had ended. It always had. So with the limits on, any failed embedding, retrieval or LLM answer got a `timeouts` mark.
- **Effect.** One normal failure would make a run with `TIME_LIMITS=on` inadmissible, for a reason that is not true. Answers and status
  codes were right. The tests missed it because each of them used a call that really never answers.
- **Fix.** `limitRanOut` now asks whether the **deadline** passed. `TestLimitIsNotBlamedForAnOrdinaryFailure` failed first on all three
  calls (`evidence/fail-first-limit-blamed.txt`). No existing test changed.
