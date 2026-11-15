# `gateway/cmd/gateway/` — start-up, configuration and shutdown

**Describes:** commit `4c1affe` (14 Nov 2026). Since 30 Oct: the scope arm's settings (ADR-030), the shutdown that
waits for requests in flight (`29da622`), and the last line `gateway: run ended cleanly` (`4c1affe`). **Files:**
`main.go` (691 lines) and eleven test files.

## 1. Purpose

It reads the configuration, refuses a bad one **before** it touches anything, builds every part, wires them into
the `httpapi.Handler`, serves HTTP, and on shutdown drains everything and **decides whether the run is
admissible**. It serves **C3**: a run that was configured wrong, or lost records, must fail loudly.

## 2. Boundaries

- It imports `httpapi` and every leaf package `httpapi` uses except `coalesce` (`docs/architecture.md` §2).
- `main()` itself has **no test**. Every rule that can be tested is a pure function next to it
  (`retiredEnv`, `gateFromEnv`, `bandFromEnv`, `epochFromEnv`, `mutationFromEnv`, `scopeFromEnv`, `checkDocMeta`,
  `incomplete`, `finishRun`, `runEnd.clean`). Three Go tests read `main.go`'s source to check the wiring and the order
  of the shutdown, and a pytest (`experiments/tests/test_run_manifest_end.py`) checks that `main.go` still prints every
  line that rule 6 reads.

## 3. `main.go`

### Start-up order

1. **Refuse retired or bad settings**, before Redis, the log or the port is opened: `retiredEnv`, then
   `gateFromEnv`, `bandFromEnv`, `epochFromEnv`, `mutationFromEnv` and `scopeFromEnv`. A typo burns no run ID.
2. Connect to Redis and dial the RAG service (`ragclient.New`).
3. `cache.NewStore` and **`EnsureCacheIndex`**: create `idx:cache` if needed and **wait until it is complete**; a
   scan longer than 10 s stops the gateway.
4. **Only with the scope arm on:** `store.LoadDocMeta` reads every `docmeta:*` hash once, and `checkDocMeta` stops the
   start if no product has metadata or a product has no title vector (run `make docmeta` first). Without that check
   the arm would silently fall back to product scope and measure nothing under its own label. With the arm off,
   nothing is read.
5. `deps.New(rdb, store, 1024)` and `SetEpochSource(epochFile)`.
6. The embedder, the thresholds, the lane band and the scope arm (one line: `lane_band=… mixed_lane=… scope_arm=…
   tau_p=…`, which `run_manifest.py` reads), the admission pool, the cache capacity and the evaluation log, each
   **logged** at start with what it means.
7. Build the handler and set **every** dependency on it. `Deps`, `Epoch` and `Invalidator` are always set:
   without them the gateway would register nothing, never discard a stale write-back, or answer 503 to every
   edit, all with no error.
8. Print the support-gate arm **read back from the handler**, not from the parsed variable, so a forgotten
   assignment would show.
9. Register the routes (`/ask`, `/invalidate`, `/products`, `/stats`, and the UI at `/` when `UI_DIR` holds an
   `index.html`) and serve.

### Every environment variable

| Variable | Default | Rule |
| :--- | :--- | :--- |
| `REDIS_URL` | `localhost:6379` | |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | for the query embedding |
| `RAG_GRPC_ADDR` | `localhost:50051` | |
| `HTTP_ADDR` | `:8080` | |
| `DATASET_EPOCH_FILE` | **none** | required; an **absolute** path to a file holding an integer ≥ 1, else the gateway refuses to start (ADR-008) |
| `SUPPORT_GATE` | `on` (unset) | exactly `on` or `off`; set-but-empty, `ON` or ` off` stop the gateway |
| `LANE_SIGMA`, `LANE_SIGMA_HI` | 0.20, = `LANE_SIGMA` | the band must be one of ADR-016's two: [0.20, 0.20) (MIXED off) or [0.20, 0.60) (on); anything else stops the gateway |
| `REUSE_TAU` | 0.85 | a demo value, swept for anything reported; not a number stops the gateway |
| `REUSE_THETA` | 0.60 | the containment counterfactual only (ADR-019) |
| `SCOPE_ARM` | `off` (unset) | exactly `on` or `off`; the scope arm (ADR-030), which stays off (ADR-031) |
| `REUSE_TAU_P` | — | required when `SCOPE_ARM=on`: the shared candidate's threshold, a number in (0, 1] (`make scope-calibrate`); not read when the arm is off |
| `REUSE_TAU_HIGH` | — | **retired** (ADR-004): any non-empty value stops the gateway, because an operator who sets it expects a similarity-only run |
| `OLLAMA_NUM_PARALLEL` | 1 | the admission permits; anything but 1 prints a warning (ADR-003) |
| `GEN_QUEUE_BUDGET` | 2 × permits | the queue budget `q`; pre-registered for item 7.5 |
| `CACHE_CAPACITY` | 0 (unbounded) | entries, LRU, enforced by the gateway; unbounded is logged as giving upper-bound hit rates |
| `RUN_ID` | "" | empty turns the evaluation log off (`make dev`); a reused ID stops the gateway (write-once) |
| `RESULTS_DIR` | `experiments/results` | where `{RUN_ID}/raw/` goes |
| `CONFIG_ID` | 0 | **a label only** until item 6.0; not an integer stops the gateway |
| `MUTATION` | `off` (unset) | **a label only** (no edit runs because of it); exactly `on` or `off`, anything else stops the gateway (`interfaces.md` v0.25) |
| `UI_DIR` | "" | the built demo page |

**Why `SUPPORT_GATE`, the lane band, the epoch file, `MUTATION` and `SCOPE_ARM` use `os.LookupEnv`.** `getenv` reads
an empty value as unset, so `SUPPORT_GATE=` would quietly run the default arm under a run ID meant for the other.
These five tell "unset" from "set but empty" and refuse the second.

### Shutdown order, and the run verdict

Shutdown has two jobs. The evaluation log is buffered, so a hard exit would lose records with no trace. And a
request in flight must finish **before** the dependency map and the log close: its write-back puts the entry in the
tiers first and registers it after, so an exit between the two leaves an entry no purge can reach (invariant 1).

On the first SIGINT or SIGTERM:
1. **Stop taking requests and wait.** `srv.Shutdown` gets **60 s** (`shutdownGrace`) for the requests in flight. At one
   permit and a queue of 2, up to three generations can be in line, so 60 s is a choice, not a bound. If it runs out:
   `WARNING requests still in flight`, and the run is not clean.
2. **Wait for that to finish.** `ListenAndServe` returns as soon as `Shutdown` **starts**, so `main` waits on
   `shutdownDone` before it closes anything (this was finding F-F, fixed in `29da622`).
3. **`depMap.Close`** drains the dependency writer. If the map dropped, failed to register or failed to purge
   anything, a warning says the map is **incomplete**. `LateDiscards` are reported separately: they are discarded
   write-backs, not incompleteness.
4. **`finishRun`** closes the evaluation log **first** (which drains its buffer), **then** reads its counters. Read
   before, they would under-count and an incomplete run would look complete.
5. **`incomplete`** names every condition that makes the run inadmissible: dropped records, failed line writes,
   missing answer files, guard refusals, Tier-2 search errors (run rule 12), or a failed close. If any fired, the
   gateway exits with **`THIS RUN IS INCOMPLETE`**.
6. **The last line.** `runEnd.clean()` is true only when the server stopped because `Shutdown` was called, every
   request finished within the grace, the map closed with nothing dropped or failed, and the log closed complete.
   Then the gateway prints **`gateway: run ended cleanly`** as its last line; otherwise it says the run did not end
   cleanly. Rule 6 of the manifest admits a run only on that line (`interfaces.md` §I).

**A second Ctrl-C forces the exit** (`signal.Stop` after the first): the way out when a generation hangs. Records
still buffered are then lost, and no end line is printed, so rule 6 refuses the run.

**Why a dedicated end line.** Commit `29da622` renamed the shutdown line that rule 6 looked for, so every run after it
read as inadmissible until item 6.0a found it at its first manifest. The fix (`4c1affe`) prints one line whose text is
a constant, `runEndedLine`, and a pytest checks that the manifest script and `main.go` agree on it, so a rename now
fails a test instead of voiding runs.

### `spaHandler(dir)`

Serves the built demo page: a real file where one exists, `index.html` everywhere else, so the page's own router
can own paths like `/p/{doc_id}`. The UI is served by the gateway, so no Node process runs at demo time.

## 4. Callers and callees

- **Started by** `make dev` (with `rag.server`), the live checks (`make epoch-race-check`, `make update-set-check`),
  and by hand (`go run ./cmd/gateway`).
- **Builds** every internal package and wires them into `httpapi.Handler`.

## 5. Tests that pin it

| Test | Guarantees |
| :--- | :--- |
| `TestRetiredEnvRefusesTauHigh` | `REUSE_TAU_HIGH` stops the gateway |
| `TestGateFromEnv`, `TestGateFromEnvErrorShowsTheValue` | only `on` / `off`; the error shows the bad value |
| `TestBandFromEnv`, `TestBandFromEnvRunsBeforeSideEffects` | only the two pinned bands; checked before anything opens |
| `TestEpochFromEnv`, `TestEpochFromEnvRunsBeforeSideEffects` | the epoch file rules; checked before anything opens |
| `TestMutationFromEnv`, `TestMutationFromEnvErrorShowsTheValue`, `TestMutationFromEnvRunsBeforeSideEffects` | only `on` / `off`; the error shows the bad value; checked before anything opens, and the handler takes the parsed value |
| `TestMainWiresDeps`, `TestMainWiresEpoch` | `main.go` sets the dependency map and the epoch source (they read the source file) |
| `TestIncompleteNamesTheConditionThatFired`, `TestIncompleteReportsTheCounts`, `TestACleanRunIsComplete`, `TestIncompleteNamesTier2SearchFailures` | the run verdict |
| `TestFinishRunReadsTheCountersAfterTheBufferHasDrained` and three more `TestFinishRun*` | close first, read the counters after |
| `TestRunEndClean` | `clean()` is false for each of nine ways to lose something, true for a clean stop |
| `TestMainPrintsRunEndedLast` | in `main.go`: `Shutdown` → wait → map → log → INCOMPLETE exit → the end line, printed once, guarded by `clean()` |

**Not pinned by a test:** `scopeFromEnv` and `checkDocMeta`. The arm is off, so neither runs in a measured run today.

## 6. Silent failures to watch

- **`CONFIG_ID` is a label only.** Setting `CONFIG_ID=1` still runs the full system: a record's `config_id` does not
  yet name the path that ran (item 6.0). `MUTATION` is a label too, but since v0.25 only `on` or `off` is accepted.
- **`OLLAMA_NUM_PARALLEL` above 1** only warns. A measured run must check `permits` against `make env-check`'s
  `ENVELOPE` line.
- **`CACHE_CAPACITY=0`** gives upper-bound hit rates. Set it to `round(0.25 × K)` for a measured run.
- **A second Ctrl-C** loses buffered records; rule 6 refuses such a run, so it cannot be cited by mistake.
- **`SCOPE_ARM=on` without `make docmeta`** stops the start (above); the reverse, docmeta written and the arm off, is
  harmless.

## 7. Commit

`4c1affe`.
