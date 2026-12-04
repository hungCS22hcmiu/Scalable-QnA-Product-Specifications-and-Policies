# The single command surface for this repo.
# Do not invent ad-hoc invocations — add a target here instead (docs/architecture.md §4).
# Targets report "SKIPPED — <tool> not installed" rather than passing vacuously.

SHELL := /bin/bash
GATEWAY := gateway
RAG := rag
PY := python3

# ruff/pytest install into the pip *user base* (~/Library/Python/<ver>/bin), which a
# non-login /bin/bash does not have on PATH. Without this they are installed but invisible,
# `command -v` fails, and lint/test report "SKIPPED — not installed" — a vacuous pass, the
# exact failure this file's header forbids. Derived, not hardcoded, so a Python upgrade
# does not silently reintroduce the skip.
#
# The other half of that hazard is the *shape* of the guard, fixed 2026-09-21: the old
# `command -v X && X ... || echo "SKIPPED"` also printed "SKIPPED — not installed" when the
# tool was present and FAILED, and exited 0. A live ruff error in fetch_corpus_v1.py had
# been invisible that way. Presence and outcome are now separate: if/else, never `||`.
export PATH := $(PATH):$(shell $(PY) -m site --user-base)/bin

# The frozen generation envelope (ADR-003). One block: env-check verifies all three against the
# LIVE runner, and every recipe inherits them.
#
# OLLAMA_NUM_PARALLEL is the slot count the runner ACTUALLY SERVES. Since Ollama 0.40.19 (ADR-041) the
# server obeys it for Qwen 3.5 (0.33.2 served one slot whatever was requested, finding F1), so it has two
# consumers that must agree: Ollama.app, through `make ollama-env`, and the gateway, which reads it as its
# admission permit count when launched through make (gateway/cmd/gateway/main.go). env-check reads the
# real count from the live runner. One slot for Phase 6; Phase 7's count is item 7.0b.
export OLLAMA_NUM_PARALLEL := 1
# The server build and the weights are part of the envelope too: how many slots a model gets depends on
# the version (Ollama.app auto-updated 0.32.13 -> 0.33.2 unattended on 2026-09-01; auto-update is now
# off), and `ollama pull` can re-point a tag at new weights. Phases 6 and 7 both run on this version.
OLLAMA_VERSION := 0.40.19
LLM_BLOB := sha256-7a3a8d55382135a773916fd7c35044b2a2a3a7b8dee788095d70f122e6d8f520

# llama-server's prompt cache and context checkpoints, both off (ADR-017). Ollama starts the
# runner with no --cache-ram, so the cache is on at 8192 MiB and keeps a copy of every prompt in
# RAM. `make ollama-env` sets them as LLAMA_ARG_CACHE_RAM / LLAMA_ARG_CTX_CHECKPOINTS in
# Ollama.app's environment, and env-check reads them back from the live runner. NOT exported and
# NOT named LLAMA_ARG_*, so no recipe hands them to a process by accident.
RUNNER_CACHE_RAM := 0
RUNNER_CTX_CHECKPOINTS := 0

# The dataset epoch file (item 4.2, ADR-008, interfaces.md E): one integer outside Redis, stamped by
# rag.server on every retrieval and compared by the gateway at write-back. ABSOLUTE, because the gateway
# (cd gateway) and rag.server (cd rag) run from different directories and both must read ONE file.
# Exported, so every recipe inherits it, `seam-check`'s rag.server included. `make epoch-advance` creates it.
DATASET_EPOCH_FILE ?= $(CURDIR)/data/dataset-epoch
export DATASET_EPOCH_FILE

# The dataset version (item 6.0b): v1 is the frozen corpus, v2 the rebuilt one. It is passed as
# `--dataset $(DATASET_VERSION)` to every target of the scripts that were bound to v1, and it is exported,
# so rag.config (ingest, docmeta, the rag.server a `make dev` starts) reads the same value. The default
# moved from v1 to v2 at plan step 9.4 of docs/work/2026-11-15-corpus-v2 (2026-11-16); a v1 command now
# needs DATASET_VERSION=v1. This is not the gate's VERSION (below), which only names the corpus folder,
# and which follows this one unless it is given.
DATASET_VERSION ?= v2
export DATASET_VERSION

# The demo admin service (rag/src/rag/admin.py, demo runs only). DEMO_EDITS_FILE holds the ORIGINAL text and
# vector of every chunk the admin page edited, so a restore is byte-exact; FREEZE_FILE is the freeze the
# corpus is compared with ("pristine"). Both absolute and exported, as DATASET_EPOCH_FILE is.
DEMO_EDITS_FILE ?= $(CURDIR)/data/demo-edits/originals.json
FREEZE_FILE ?= $(CURDIR)/data/$(DATASET_VERSION)-freeze.json
export DEMO_EDITS_FILE FREEZE_FILE

.DEFAULT_GOAL := help
.PHONY: help setup spike ingest docmeta scope-calibrate prompt-probe scope-trial point-metrics select-point reuse-oracle dev measure ask demo-reset demo proto test test-go test-isolation-check lint verify figures check env-check ollama-env redis-check gate-corpus corpus-assemble corpus-index-check corpus-freeze corpus-verify pqa-fetch pqa-build pqa-verify pqa-select pqa-select-verify pqa-audit-sheet pqa-audit-score epqa-fetch pqa-answerability policy-check policy-sources workload-status workload-sheets workload-import workload-labels workload-author-sheet workload-author-score workload-embed workload-build workload-verify load-smoke mu-hit ui seam-check seam-vector-check support-check footprint epoch-advance epoch-race-check update-set-probe update-set-verify cache-reset cache-digest provenance-join update-set-check update-set-score verify-admission judge-gold-check judge-references replay run-manifest run-manifest-check judge judge-sanity sweep sweep-status demo-edits-check test-plan headline-b ablation-draw ablation-rf-sanity ablation-sheet ablation-lock ablation-score ablation-floor floor-v2-draw floor-v2-sheet floor-v2-lock floor-v2-refsheet floor-v2-score audit-draw audit-sheet audit-lock audit-sheet2 audit-lock2 audit-score raw-archive raw-check raw-restore figures-clean-check

help: ## Show targets
	@grep -hE '^[a-z0-9-]+:.*?## ' $(MAKEFILE_LIST) | awk -F':.*?## ' '{printf "  \033[36m%-12s\033[0m %s\n", $$1, $$2}'

setup: ## Report the tooling make verify needs but cannot find
	@command -v redis-server  >/dev/null || echo "  brew install redis"
	@command -v protoc        >/dev/null || echo "  brew install protobuf"
	@command -v ruff          >/dev/null || echo "  pip3 install ruff pytest"
	@echo "  cd $(RAG) && pip3 install -e '.[dev]'"

spike: ## Feasibility spike — measure the memory envelope. SPENT: already frozen
	@echo "Envelope frozen at num_ctx=8192, one generation slot (ADR-003). Re-run only on a"
	@echo "hardware change, and re-freeze deliberately if the numbers move."
	@echo "Baseline:"; vm_stat | head -4; sysctl hw.memsize; sysctl vm.swapusage

# Loads nomic-embed-text: check `sysctl kern.memorystatus_vm_pressure_level` = 1 (normal, green) first, every time.
# The corpus is data/$$DATASET_VERSION (default v2 since 2026-11-16, plan step 9.4 of docs/work/2026-11-15-corpus-v2;
# v1 from 2026-10-29, when the author retired dev-v0, item 4.4).
#   DATASET_VERSION=dev-v0 make ingest   # the old development corpus, only if you need it
# This is NOT Make's VERSION (that one is v1 for the gate, and would flip the default by accident).
ingest: ## Build the index from the corpus in data/$DATASET_VERSION (default v2). Memory check first
	cd $(RAG) && $(PY) -m rag.ingest

# Item 6.0a: one hash per document, docmeta:{doc_id} (category; for products a title vector and the bound
# words). The gateway reads them at start. Loads nomic-embed-text only: check
# `sysctl kern.memorystatus_vm_pressure_level` first, every time. Run it after `make ingest`, and again
# whenever the corpus changes. It is idempotent.
docmeta: ## Item 6.0a: write docmeta:{doc_id} (category, title vector, bound words) to Redis. Embedding model only; memory check first
	cd $(RAG) && $(PY) -m rag.docmeta

env-check: ## Verify the frozen envelope and the runner's prompt cache (ADR-003, ADR-017) against the LIVE runner -- loads both models, ~2.1 GB
	@$(PY) experiments/scripts/env_check.py --frozen-np $(OLLAMA_NUM_PARALLEL) \
	  --ollama-version $(OLLAMA_VERSION) --llm-blob $(LLM_BLOB) \
	  --cache-ram $(RUNNER_CACHE_RAM) --ctx-checkpoints $(RUNNER_CTX_CHECKPOINTS)

# Puts the two runner-cache variables (RUNNER_* above) in launchd's environment and restarts
# Ollama.app, so the runners it starts read them (ADR-017). `launchctl setenv` is lost on reboot, so
# run this after every reboot; env-check fails until you do. While the variables are set, other
# projects' Ollama models also run without the prompt cache. NEVER run it during a run: it kills
# the model server. The app is relaunched through `env -i`: a plain `open` hands the caller's whole
# environment to the app, and every runner would inherit it (design F1). With `env -i` only launchd's
# environment arrives, and the two variables come with it.
ollama-env: ## Set Ollama.app's slot count and turn off its prompt cache, then restart it (ADR-017, ADR-041). After every reboot; never during a run
	launchctl setenv LLAMA_ARG_CACHE_RAM $(RUNNER_CACHE_RAM)
	launchctl setenv LLAMA_ARG_CTX_CHECKPOINTS $(RUNNER_CTX_CHECKPOINTS)
	launchctl setenv OLLAMA_NUM_PARALLEL $(OLLAMA_NUM_PARALLEL)
	@pkill -TERM -x Ollama || true
	@for i in $$(seq 1 30); do pgrep -f -x '.*/ollama serve' >/dev/null || break; sleep 1; done; \
	 if pgrep -f -x '.*/ollama serve' >/dev/null; then \
	   echo "FAIL — ollama serve is still running after 30 s; it was probably started outside Ollama.app."; \
	   echo "       Stop it by hand, then run make ollama-env again."; exit 1; fi
	env -i HOME="$$HOME" USER="$$USER" PATH=/usr/bin:/bin:/usr/sbin:/sbin open -g -a Ollama
	@for i in $$(seq 1 60); do curl -sf -m 2 http://localhost:11434/api/version >/dev/null && break; sleep 1; done; \
	 curl -sf -m 2 http://localhost:11434/api/version >/dev/null || { \
	   echo "FAIL — Ollama did not answer /api/version within 60 s"; exit 1; }
	@pid=$$(pgrep -f -x '.*/ollama serve' | head -1); \
	 echo "  ollama serve pid $$pid, LLAMA_ARG_* and OLLAMA_NUM_PARALLEL in its environment:"; \
	 ps eww -o command= -p "$$pid" | tr ' ' '\n' | grep -E '^OLLAMA_NUM_PARALLEL='; \
	 ps eww -o command= -p "$$pid" | tr ' ' '\n' | grep -E '^LLAMA_ARG_[A-Z_]*=' \
	   || { echo "FAIL — no LLAMA_ARG_* variable reached ollama serve"; exit 1; }
	@echo "  now run make env-check"

redis-check: ## Verify the cache/dependency eviction split is safe (interfaces.md D)
	@redis-cli PING >/dev/null 2>&1 || { echo "redis not reachable — start it (see CLAUDE.md)"; exit 1; }
	@pol=$$(redis-cli CONFIG GET maxmemory-policy | tail -1); \
	 mem=$$(redis-cli CONFIG GET maxmemory | tail -1); \
	 printf 'maxmemory-policy=%s  maxmemory=%s\n' "$$pol" "$$mem"; \
	 test "$$pol" = "noeviction" || { \
	   echo "  FAIL — policy is '$$pol', not noeviction."; \
	   echo "         maxmemory-policy is SERVER-GLOBAL, not per logical DB, so any allkeys-*"; \
	   echo "         setting can evict corpus:* vectors and (from W9) dep:* records. An evicted"; \
	   echo "         dependency record makes its entries permanently unpurgeable and breaks C2"; \
	   echo "         completeness with NO error (interfaces.md D, architecture.md 6 invariant 2)."; \
	   echo "         Fix: redis-cli CONFIG SET maxmemory-policy noeviction"; \
	   exit 1; }
	@test "$$(redis-cli CONFIG GET maxmemory | tail -1)" = "0" || { \
	   echo "  FAIL — maxmemory is set. Cache capacity is round(0.25 * K) entries,"; \
	   echo "         a COUNT, and K is not derived until W8. A byte budget here would evict"; \
	   echo "         by size instead, which is not the bounded cache the study specifies."; \
	   exit 1; }
	@echo "  OK — nothing evictable; capacity stays unset until K is derived (the eviction split Open, W8)"

# There are TWO kinds of run and they need different gates. Conflating them is what makes a
# strict gate get quietly weakened, because it blocks work it was never meant to govern.
#
#   `dev`     — FUNCTIONAL. Demo, MVP, debugging. Proves behaviour. Produces NO citable number:
#               every headline figure is pre-computed and the load clip is pre-recorded
#              . It needs exactly one thing from memory: enough room to load
#               the models without swapping. No app-closing ritual, no pressure zone.
#   `measure` — MEASURED. Anything whose number reaches the thesis. Full discipline; proposal 7's
#               validity rule applies and a failed gate means the run is discarded.
#
# The rule that keeps this honest: a latency printed by `dev` is NOT citable, and the banner says
# so on every run. The hazard was never the relaxed run — it is a demo number drifting onto a slide.

measure: env-check redis-check demo-edits-check ## Gate a MEASURED run (proposal 7 validity rule)
	@zone=$$(sysctl -n kern.memorystatus_vm_pressure_level); \
	 if [ "$$zone" != "1" ]; then \
	   echo "FAIL — memory pressure level $$zone (1=normal/green, 2=warn/yellow, 4=critical/red)."; \
	   echo "       A yellow/red run is invalid and must be discarded and repeated at lower"; \
	   echo "       load. The scale is macOS's own (DISPATCH_MEMORYPRESSURE_*), see ADR-014."; \
	   ps aux -m | awk '{sum+=$$6} END {printf "       currently %.1f GB total RSS\n", sum/1024/1024}'; \
	   exit 1; \
	 fi; \
	 echo "  OK — green. Record swap delta across the run; a run that swapped is invalid."

# rag-server-reuseport (docs/work/2026-10-05-rag-server-reuseport/): three guards keep the gateway on
# the rag.server started HERE. `exec` makes $$! the server's own PID (under /bin/bash 3.2 it was the
# subshell, so the trap orphaned the server on :50051). The port pre-check refuses to start beside a
# listener already there, since the gateway dials localhost:50051 and would reach that one instead.
# And the gateway starts only once THIS PID listens on the port (`lsof -a -p` sees our own process
# even where it cannot see another user's), replacing a fixed `sleep 2` that a server failing to
# bind after 2 s slipped past.
dev: redis-check ## Run redis + rag service + gateway locally (FUNCTIONAL — numbers not citable)
	@command -v redis-stack-server >/dev/null || command -v redis-server >/dev/null \
	  || { echo "redis missing — make setup"; exit 1; }
	@pgrep -q ollama || { echo "FAIL — ollama not running; start it first"; exit 1; }
	@avail=$$(sysctl -n kern.memorystatus_level); \
	 if [ "$$avail" -lt 25 ]; then \
	   echo "FAIL — only $${avail}% memory available; the models need ~2.1 GB resident"; \
	   echo "       (qwen3.5:2b 1.70 + nomic-embed 0.37) and would swap. Close ONE heavy app"; \
	   echo "       or run: sudo purge"; \
	   exit 1; \
	 fi; \
	 echo "  ┌─────────────────────────────────────────────────────────────┐"; \
	 echo "  │  FUNCTIONAL RUN — latencies printed here are NOT citable.    │"; \
	 echo "  │  For a number that reaches the thesis, use: make measure     │"; \
	 echo "  └─────────────────────────────────────────────────────────────┘"; \
	 echo "  memory available: $${avail}% (floor 25%; models need ~2.1 GB of 16 GB)"; \
	 rag_port=$${RAG_GRPC_ADDR:-0.0.0.0:50051}; rag_port=$${rag_port##*:}; \
	 case "$$rag_port" in ''|*[!0-9]*) \
	   echo "FAIL — RAG_GRPC_ADDR must end in :<port> (got '$${RAG_GRPC_ADDR}')"; exit 1;; esac; \
	 held=$$(lsof -t -nP -iTCP:$$rag_port -sTCP:LISTEN 2>/dev/null | sort -u | tr '\n' ' '); \
	 if [ -n "$$held" ]; then \
	   echo "FAIL — :$$rag_port is already held by PID $$held(a stale rag.server?). The gateway would"; \
	   echo "       dial it instead of the server started here. Stop it first."; \
	   exit 1; \
	 fi; \
	 ( cd $(RAG) && exec $(PY) -m rag.server ) & \
	 rag_pid=$$!; \
	 trap 'kill $$rag_pid 2>/dev/null' EXIT INT TERM; \
	 for i in $$(seq 60); do \
	   kill -0 $$rag_pid 2>/dev/null || { echo "FAIL — rag.server exited on startup (if it could not bind, see"; \
	     echo "       lsof -nP -iTCP:$$rag_port -sTCP:LISTEN)"; exit 1; }; \
	   if lsof -a -p $$rag_pid -nP -iTCP:$$rag_port -sTCP:LISTEN >/dev/null 2>&1; then break; fi; \
	   [ $$i -lt 60 ] || { echo "FAIL — rag.server not listening on :$$rag_port after 30 s"; exit 1; }; \
	   sleep 0.5; \
	 done; \
	 echo "  rag.server pid $$rag_pid listening on :$$rag_port"; \
	 admin_pid=; \
	 if [ -z "$${RUN_ID}" ]; then \
	   admin_addr=$${ADMIN_ADDR:-127.0.0.1:8091}; admin_port=$${admin_addr##*:}; \
	   held=$$(lsof -t -nP -iTCP:$$admin_port -sTCP:LISTEN 2>/dev/null | sort -u | tr '\n' ' '); \
	   if [ -n "$$held" ]; then echo "FAIL — :$$admin_port is already held by PID $$held(a stale rag.admin?)."; exit 1; fi; \
	   ( cd $(RAG) && exec $(PY) -m rag.admin ) & \
	   admin_pid=$$!; \
	   trap 'kill $$rag_pid $$admin_pid 2>/dev/null' EXIT INT TERM; \
	   for i in $$(seq 60); do \
	     kill -0 $$admin_pid 2>/dev/null || { echo "FAIL — rag.admin exited on startup"; exit 1; }; \
	     if lsof -a -p $$admin_pid -nP -iTCP:$$admin_port -sTCP:LISTEN >/dev/null 2>&1; then break; fi; \
	     [ $$i -lt 60 ] || { echo "FAIL — rag.admin not listening on :$$admin_port after 30 s"; exit 1; }; \
	     sleep 0.5; \
	   done; \
	   echo "  rag.admin pid $$admin_pid listening on :$$admin_port (demo edits; refused when RUN_ID is set)"; \
	   ( cd $(RAG) && $(PY) -m rag.admin check ) || echo "  WARNING — admin check failed (corpus status unknown)"; \
	   export ADMIN_URL=http://127.0.0.1:$$admin_port; \
	 fi; \
	 if [ -z "$${RUN_ID}" ] && [ -z "$${LANE_SIGMA+x}" ] && [ -z "$${LANE_SIGMA_HI+x}" ]; then \
	   export LANE_SIGMA_HI=0.60; \
	   echo "  MIXED lane ON for this demo run (LANE_SIGMA_HI=0.60, the ADR-016 on arm). A run with RUN_ID,"; \
	   echo "  or with LANE_SIGMA / LANE_SIGMA_HI set, keeps the gateway's own default (off). 2026-11-07, author's demo."; \
	 fi; \
	 cd $(GATEWAY) && RESULTS_DIR=$${RESULTS_DIR:-$(PWD)/experiments/results} \
	   UI_DIR=$${UI_DIR:-$(PWD)/ui/dist} go run ./cmd/gateway

ask: ## One query end to end.  make ask Q="can I return this laptop?" P=product-laptops-b07qvm5x8w
	@test -n "$(Q)" && test -n "$(P)" || { echo 'usage: make ask Q="your question" P=<product_id>  (product_id is required, ADR-025)'; exit 1; }
	curl -sS -X POST localhost:8080/ask -H 'content-type: application/json' \
	  -d '{"question":"$(Q)","product_id":"$(P)"}' | jq .

# Restore a known-cold state so a rehearsal starts where the demo script assumes it does
#. A warm cache turns step 1 into TIER1_HIT and collapses all four steps
# at once, live -- so this runs BEFORE every rehearsal, not once.
#
# FLUSHALL, never FT.DROPINDEX. Dropping the index leaves the t2:* hashes behind; the gateway
# re-creates idx:cache at startup (EnsureCacheIndex) and RediSearch re-indexes those orphans,
# giving a warm cache that PRESENTS as cold -- the exact failure this target exists to prevent.
#
# Only data/dev-v0/ is restored and checked: it is the corpus `make ingest` reads. A wider path would
# also run `git checkout` over the tracked data/pqa-manifest.json (item 3.1) and silently revert a
# regenerated, uncommitted manifest, and would list it as a file that "WILL be ingested".
demo-reset: ## Restore the dev-v0 corpus, flush both tiers, pre-warm nothing. Refuses while Redis holds any other corpus (v1)
	@redis-cli PING >/dev/null 2>&1 || { echo "FAIL -- redis not reachable (see CLAUDE.md)"; exit 1; }
	@# The demo still runs on dev-v0 (docs/Issue_phase4.md, Issue 2), but the working corpus is v1 since
	@# 2026-10-29. FLUSHALL + a dev-v0 ingest would wipe v1, idx:cache, dep: and entry: in one run, so
	@# count every corpus chunk whose dataset_version is not dev-v0. Read per key, not through idx:corpus,
	@# so a dropped index cannot hide them; a chunk with no version counts as not dev-v0.
	@other=$$(redis-cli --scan --pattern 'corpus:*' \
	   | awk '{print "HGET \"" $$0 "\" dataset_version"}' | redis-cli | grep -cvx 'dev-v0' || true); \
	 if [ "$$other" != "0" ]; then \
	   echo "FAIL -- Redis holds $$other corpus chunk(s) that are not dev-v0 (the working corpus is v1)."; \
	   echo "       demo-reset runs FLUSHALL and re-ingests dev-v0, so it would wipe v1, idx:cache, dep: and"; \
	   echo "       entry:. Restoring v1 afterwards takes make ingest, then make corpus-index-check."; \
	   echo "       The demo moves to v1 in Phase 8 (docs/Issue_phase4.md, Issue 2). Nothing was changed."; \
	   exit 1; \
	 fi
	@lsof -ti tcp:8080 >/dev/null 2>&1 && { \
	   echo "FAIL -- the gateway is still listening on :8080. Stop it first, THEN reset."; \
	   echo "       FLUSHALL drops idx:cache along with the keys (verified 2026-09-05), and the"; \
	   echo "       gateway only calls EnsureCacheIndex at startup. Resetting under a live gateway"; \
	   echo "       leaves it writing t2:* records into an index that no longer exists: step 3"; \
	   echo "       never reaches TIER2_HIT and NOTHING reports an error."; \
	   echo "       Order is: stop dev -> make demo-reset -> make dev."; \
	   exit 1; } || true
	@pgrep -q ollama || { echo "FAIL -- ollama not running; the re-ingest needs nomic-embed-text"; exit 1; }
	@foreign=$$(redis-cli --scan | grep -cvE '^(corpus:|t1:|t2:|dep:|entry:|lru:)' || true); \
	 if [ "$$foreign" != "0" ]; then \
	   echo "FAIL -- $$foreign key(s) here do not belong to the thesis."; \
	   echo "       FLUSHALL wipes EVERY database on the server, so this refuses rather than"; \
	   echo "       destroying an unrelated project's data (CLAUDE.md: this machine is shared)."; \
	   echo "       Inspect: redis-cli --scan | grep -vE '^(corpus:|t1:|t2:|dep:|entry:|lru:)'"; \
	   exit 1; \
	 fi
	@dirty=$$(git status --porcelain -- data/dev-v0/ | grep -v '^??' || true); \
	 if [ -n "$$dirty" ]; then \
	   echo "  restoring corpus files edited since the last commit (step 5 undoes itself here):"; \
	   printf '%s\n' "$$dirty" | sed 's/^/    /'; \
	   git checkout -- data/dev-v0/; \
	 else echo "  corpus clean -- nothing to restore"; fi
	@untracked=$$(git status --porcelain -- data/dev-v0/ | grep '^??' || true); \
	 if [ -n "$$untracked" ]; then \
	   echo "  NOTE -- untracked files left in place (not deleted); they WILL be ingested:"; \
	   printf '%s\n' "$$untracked" | sed 's/^/    /'; \
	 fi
	@echo "  flushing both tiers and the corpus index (FLUSHALL)"
	@redis-cli FLUSHALL >/dev/null
	@# Pinned: rag.config reads DATASET_VERSION from the environment (item 3.6), and an exported
	@# DATASET_VERSION=v1 would otherwise leak in and rehearse the demo on the frozen corpus.
	@DATASET_VERSION=dev-v0 $(MAKE) --no-print-directory ingest
	@t1=$$(redis-cli --scan --pattern 't1:*' | wc -l | tr -d ' '); \
	 t2=$$(redis-cli --scan --pattern 't2:*' | wc -l | tr -d ' '); \
	 c=$$(redis-cli --scan --pattern 'corpus:*' | wc -l | tr -d ' '); \
	 printf '  corpus:%s  t1:%s  t2:%s\n' "$$c" "$$t1" "$$t2"; \
	 if [ "$$t1" != "0" ] || [ "$$t2" != "0" ]; then \
	   echo "  FAIL -- cache is not cold; step 1 would answer TIER1_HIT and the script collapses."; \
	   exit 1; \
	 fi; \
	 if [ "$$c" = "0" ]; then \
	   echo "  FAIL -- corpus is empty; every question would MISS with no sources listed."; \
	   exit 1; \
	 fi; \
	 echo "  OK -- cold cache, corpus indexed. Ready to rehearse the four steps."

# The four demo questions, pinned. They are NOT interchangeable with paraphrases of
# themselves: the trap (Q4) clears tau=0.85 by only 0.019 and fails theta=0.60, and an
# off-hand rewording drops it below tau -- at which point a fixed threshold refuses it too
# and step 4 proves nothing. Re-derived and verified 2026-09-05.
DEMO_Q1 := Am I entitled to a full refund on my headphones 30 days after delivery?
DEMO_Q3 := Is a full refund possible for my headphones 30 days after delivery?
DEMO_Q4 := Am I entitled to a full refund on my sofa 30 days after delivery?
# Since ADR-025 every /ask names its product. These are Tier 2.md Example A's v1 products (headphones H1
# and the sofa), so on v1 the steps play out as Example A does, not as the dev-v0 comment above says.
DEMO_P_HEADPHONES := product-electronics-b07zj7qg33
DEMO_P_SOFA := product-furniture-b019x98zxm
DEMO_PAUSE ?= 2

demo: ## Rehearse the four demo steps against a cold cache
	@command -v jq >/dev/null || { echo "FAIL -- jq not installed"; exit 1; }
	@lsof -ti tcp:8080 >/dev/null 2>&1 || { echo "FAIL -- gateway not listening on :8080. Run: make dev"; exit 1; }
	@warm=$$(( $$(redis-cli --scan --pattern 't1:*' | wc -l) + $$(redis-cli --scan --pattern 't2:*' | wc -l) )); \
	 if [ "$$warm" -ne 0 ]; then \
	   echo "FAIL -- cache is warm ($$warm entries). Step 1 would answer TIER1_HIT and all four"; \
	   echo "       steps collapse at once. Stop the gateway, run 'make demo-reset', 'make dev'."; \
	   exit 1; \
	 fi
	@tmp=$$(mktemp -d); trap 'rm -rf $$tmp' EXIT; \
	 tau=$${REUSE_TAU:-0.85}; theta=$${REUSE_THETA:-0.60}; \
	 ask() { curl -sS -X POST localhost:8080/ask -H 'content-type: application/json' \
	           -d "$$(jq -nc --arg q "$$1" --arg p "$$3" '{question:$$q, product_id:$$p}')" > "$$2"; }; \
	 num() { case "$$1" in null) printf '%s' "—";; *) printf "$$2" "$$1";; esac; }; \
	 line() { printf '    %s  ·  %s ms  ·  similarity %s  ·  source_overlap %s\n' \
	   "$$(jq -r .cache "$$1")" "$$(jq -r .latency_ms "$$1")" \
	   "$$(num "$$(jq -r .similarity "$$1")" '%.4f')" \
	   "$$(num "$$(jq -r .source_overlap "$$1")" '%.2f')"; }; \
	 hdr() { printf '\n\033[1m── Step %s · %s\033[0m\n    Q: %s\n' "$$1" "$$2" "$$3"; }; \
	 printf '  cold cache verified (t1:0 t2:0)  ·  tau=%s theta=%s — DEMO values, swept later\n' "$$tau" "$$theta"; \
	 printf '  latencies here are NOT citable (dev-v0, make dev)\n'; \
	 \
	 hdr 1 "fresh question — the cost every uncached system pays" "$(DEMO_Q1)"; \
	 ask "$(DEMO_Q1)" "$$tmp/1.json" "$(DEMO_P_HEADPHONES)"; line "$$tmp/1.json"; sleep $(DEMO_PAUSE); \
	 \
	 hdr 2 "exact repeat — Tier 1" "$(DEMO_Q1)"; \
	 ask "$(DEMO_Q1)" "$$tmp/2.json" "$(DEMO_P_HEADPHONES)"; line "$$tmp/2.json"; sleep $(DEMO_PAUSE); \
	 \
	 hdr 3 "paraphrase — Tier 2, different words, same evidence" "$(DEMO_Q3)"; \
	 ask "$(DEMO_Q3)" "$$tmp/3.json" "$(DEMO_P_HEADPHONES)"; line "$$tmp/3.json"; sleep $(DEMO_PAUSE); \
	 \
	 hdr 4 "the trap — high similarity, different evidence" "$(DEMO_Q4)"; \
	 ask "$(DEMO_Q4)" "$$tmp/4.json" "$(DEMO_P_SOFA)"; line "$$tmp/4.json"; \
	 printf '\n    The refusal is arithmetic, not a model score — check it by eye:\n\n'; \
	 jq -r --slurpfile e "$$tmp/1.json" '\
	   ($$e[0].sources) as $$src | (.sources) as $$got | \
	   ["    cached entry grounded in (headphones):"] \
	   + ($$src | map("      " + (if (. as $$c | $$got | index($$c)) then "\u2713 " else "  " end) + .)) \
	   + ["", "    retrieved now (sofa):"] \
	   + ($$got | map("      " + (if (. as $$c | $$src | index($$c)) then "\u2713 " else "  " end) + .)) \
	   | .[]' "$$tmp/4.json"; \
	 ov=$$(jq -r .source_overlap "$$tmp/4.json"); \
	 if [ "$$ov" = null ]; then \
	   printf '\n    no cached entry in the namespace this question resolves to  →  MISS, generate instead\n'; \
	 else \
	   printf '\n    cache %s  ·  overlap_decision %s  ·  source_overlap %s\n' \
	     "$$(jq -r .cache "$$tmp/4.json")" "$$(jq -r .overlap_decision "$$tmp/4.json")" "$$(num "$$ov" '%.2f')"; \
	 fi; \
	 \
	 hits=$$(cat $$tmp/[1-4].json | jq -r 'select(.cache|test("HIT")) | .cache' | wc -l | tr -d ' '); \
	 printf '\n\033[1m── Counters\033[0m\n    requests 4  ·  hits %s  ·  hit rate %s%%  ·  generations avoided %s\n\n' \
	   "$$hits" "$$(( hits * 25 ))" "$$hits"

proto: ## Regenerate gRPC stubs from contracts/ (never hand-edit stubs)
	@command -v protoc >/dev/null || { echo "SKIPPED — protoc not installed (make setup)"; exit 0; }
	protoc -I contracts \
	  --go_out=$(GATEWAY) --go_opt=module=github.com/hung/thesis/gateway \
	  --go-grpc_out=$(GATEWAY) --go-grpc_opt=module=github.com/hung/thesis/gateway \
	  contracts/rag/v1/rag.proto
	mkdir -p $(RAG)/src/rag/pb
	cd $(RAG) && $(PY) -m grpc_tools.protoc -I ../contracts \
	  --python_out=src/rag/pb --grpc_python_out=src/rag/pb ../contracts/rag/v1/rag.proto

# Bugfix 2026-10-29 (docs/work/2026-10-29-redis-index-lifecycle/). On this server FLUSHDB and FLUSHALL
# drop EVERY search index in EVERY DB, and an index covers every DB. So a Go test that flushes "its own"
# DB on :6379 deletes the live idx:corpus and idx:cache. The Go Redis tests therefore run only on a
# throwaway redis-server that this target starts and stops (the search module, no persistence, its own
# port), and the target fails if a sentinel index on :6379 does not survive. Nothing else starts one.
#  - It refuses to start when the port is taken, so a stray server is loud, never reused.
#  - The sentinel's prefix matches no key. It is dropped without DD.
#  - GATEWAY_TEST_REDIS_REQUIRED=1 turns a dead or missing test server into a FAIL, not a SKIP.
#  - -p 1: the packages share one test server, and one package's FLUSHDB would drop another's index.
#  - GO_TEST_PKGS / GO_TEST_FLAGS let one step run a subset: make test-go GO_TEST_PKGS=./internal/cache/
TEST_REDIS_PORT ?= 6390
REDISEARCH_SO ?= $(shell $(PY) -c 'import os,shutil;print(os.path.dirname(os.path.dirname(os.path.realpath(shutil.which("redis-server")))))')/lib/redisearch.so
GO_TEST_PKGS ?= ./...
GO_TEST_FLAGS ?=

test-go: ## Go tests on a throwaway Redis (:6390); fails if the live server loses an index
	@set -u; port=$(TEST_REDIS_PORT); so="$(REDISEARCH_SO)"; pid=; tdir=; sentinel=idx:gotest-sentinel; \
	 cleanup() { \
	   if [ -n "$$pid" ]; then kill "$$pid" 2>/dev/null; wait "$$pid" 2>/dev/null; fi; \
	   redis-cli FT.DROPINDEX $$sentinel >/dev/null 2>&1; \
	   if [ -n "$$tdir" ]; then rm -rf "$$tdir"; fi; \
	   return 0; \
	 }; \
	 trap cleanup EXIT; trap 'exit 130' INT TERM; \
	 if [ ! -f "$$so" ]; then echo "FAIL: search module not found at $$so"; exit 1; fi; \
	 if lsof -nP -iTCP:$$port -sTCP:LISTEN >/dev/null 2>&1; then \
	   echo "FAIL: port $$port is taken (a stray test server?). Refusing to start; free the port and run again."; exit 1; \
	 fi; \
	 if ! redis-cli PING 2>/dev/null | grep -qx PONG; then echo "FAIL: the live redis on :6379 is not answering"; exit 1; fi; \
	 redis-cli FT.DROPINDEX $$sentinel >/dev/null 2>&1; \
	 if ! redis-cli FT.CREATE $$sentinel ON HASH PREFIX 1 gotest-sentinel-nomatch: SCHEMA f TEXT | grep -qx OK; then \
	   echo "FAIL: could not create $$sentinel on :6379"; exit 1; \
	 fi; \
	 tdir=$$(mktemp -d -t gotest-redis); \
	 redis-server --port $$port --bind 127.0.0.1 --save "" --appendonly no --dir "$$tdir" --loadmodule "$$so" >"$$tdir/server.log" 2>&1 & \
	 pid=$$!; \
	 up=0; \
	 for i in $$(seq 1 100); do \
	   if redis-cli -p $$port PING 2>/dev/null | grep -qx PONG; then up=1; break; fi; \
	   if ! kill -0 "$$pid" 2>/dev/null; then break; fi; \
	   sleep 0.1; \
	 done; \
	 if [ $$up -ne 1 ]; then echo "FAIL: the test redis did not start on :$$port"; cat "$$tdir/server.log"; exit 1; fi; \
	 ( cd $(GATEWAY) && GATEWAY_TEST_REDIS=127.0.0.1:$$port GATEWAY_TEST_REDIS_REQUIRED=1 go test -p 1 $(GO_TEST_FLAGS) $(GO_TEST_PKGS) ); rc=$$?; \
	 if redis-cli FT._LIST | grep -qx $$sentinel; then \
	   redis-cli FT.DROPINDEX $$sentinel >/dev/null; gone=0; \
	 else \
	   echo "FAIL: $$sentinel is gone: a Go test reached the live server on :6379 and its FLUSHDB dropped the indexes"; gone=1; \
	 fi; \
	 if [ $$rc -ne 0 ] || [ $$gone -ne 0 ]; then exit 1; fi

# DC 1 of the same bugfix: the same run, named for what it proves. `make verify` runs it through `test`.
test-isolation-check: test-go ## Bugfix 2026-10-29: the Go tests must not drop the live server's indexes

test: ## Run all tests (the Go Redis tests on their own throwaway server)
	@$(MAKE) --no-print-directory test-go
	@# The suites are v1's (ADR-035): pin v1 so the exported default never reaches them; a v2 test names its path.
	@if command -v pytest >/dev/null; then (cd $(RAG) && DATASET_VERSION=v1 pytest); \
	else echo "pytest SKIPPED — not installed"; fi
	@# experiments/ has its own suite and is NOT covered by rag/pyproject.toml's testpaths.
	@# Invoked separately rather than by widening testpaths, because rag/ is an installed package
	@# and experiments/scripts/ is a directory of runnable scripts -- different import stories.
	@if command -v pytest >/dev/null; then DATASET_VERSION=v1 pytest experiments/tests -q; \
	else echo "pytest SKIPPED — not installed"; fi

lint: ## Format check + vet + python lint
	@out=$$(gofmt -l $(GATEWAY)); test -z "$$out" || { echo "gofmt needed:"; echo "$$out"; exit 1; }
	cd $(GATEWAY) && go vet ./...
	@if command -v ruff >/dev/null; then ruff check $(RAG) experiments; \
	else echo "ruff SKIPPED — not installed"; fi

verify: lint ## Full verification: lint + build + test
	cd $(GATEWAY) && go build ./...
	@$(MAKE) --no-print-directory test

# Item 1.4: texts flows Python -> Go, positionally aligned, checked against Redis as the oracle
# (docs/work/2026-10-05-carry-chunk-text/design.md 3d). Two guards make it a check that cannot pass
# while proving nothing:
#  - It OWNS its rag.server: started from the working tree on a private port and killed on exit,
#    never whatever answers on :50051, which can be stale (rag-server-reuseport). `exec` makes
#    $$! the server's own PID, so the trap kills the server, not just a subshell.
#  - It fails unless the log shows every subtest PASS. `go test -run` with no match exits 0 and
#    prints PASS, and so does a skip; -count=1 alone does not stop a cached result being read.
# Loads nomic-embed-text (the query is embedded), not the LLM. Not a measurement: the pressure
# level is recorded, not gated on. Pass SEAM_LOG=<path> to keep the log as evidence.
SEAM_PORT ?= 50052
SEAM_REDIS_URL ?= redis://localhost:6379/0
SEAM_LOG ?=

seam-check: ## Item 1.4: texts flow Python -> Go aligned, oracle = Redis (NOT a measurement)
	@set -euo pipefail; \
	 log="$(SEAM_LOG)"; [ -n "$$log" ] || log=$$(mktemp -t seam-check); \
	 echo "  memory pressure level: $$(sysctl -n kern.memorystatus_vm_pressure_level) (1 = normal/green, 2 = warn, 4 = critical; recorded, not gated)"; \
	 redis-cli -u $(SEAM_REDIS_URL) PING >/dev/null 2>&1 || { echo "FAIL — redis unreachable at $(SEAM_REDIS_URL)"; exit 1; }; \
	 n=$$( (lsof -t -nP -iTCP:50051 -sTCP:LISTEN 2>/dev/null || true) | sort -u | wc -l | tr -d ' '); \
	 echo "  info: $$n process(es) listening on :50051 (rag-server-reuseport; not used by this check)"; \
	 if lsof -t -nP -iTCP:$(SEAM_PORT) -sTCP:LISTEN >/dev/null 2>&1; then \
	   echo "FAIL — port $(SEAM_PORT) already has a listener; SO_REUSEPORT would share it"; exit 1; \
	 fi; \
	 ( cd $(RAG) && RAG_GRPC_ADDR=127.0.0.1:$(SEAM_PORT) REDIS_URL=$(SEAM_REDIS_URL) exec $(PY) -m rag.server ) & \
	 rag_pid=$$!; \
	 trap 'kill $$rag_pid 2>/dev/null || true' EXIT INT TERM; \
	 for i in $$(seq 60); do \
	   kill -0 $$rag_pid 2>/dev/null || { echo "FAIL — rag.server exited on startup"; exit 1; }; \
	   if nc -z 127.0.0.1 $(SEAM_PORT) 2>/dev/null; then break; fi; \
	   [ $$i -lt 60 ] || { echo "FAIL — rag.server not listening on $(SEAM_PORT) after 30 s"; exit 1; }; \
	   sleep 0.5; \
	 done; \
	 echo "  rag.server pid $$rag_pid on 127.0.0.1:$(SEAM_PORT), started from the working tree"; \
	 ( cd $(GATEWAY) && RAG_SEAM_ADDR=127.0.0.1:$(SEAM_PORT) REDIS_URL=$(SEAM_REDIS_URL) \
	   go test -count=1 -v -run '^TestSeam$$' ./internal/ragclient/ ) 2>&1 | tee "$$log"; \
	 for want in TestSeam TestSeam/L1 TestSeam/L2 TestSeam/L3 TestSeam/shift; do \
	   grep -q -- "--- PASS: $$want (" "$$log" || { echo "FAIL — no '--- PASS: $$want' in $$log"; exit 1; }; \
	 done; \
	 if grep -qE -- '--- SKIP|no tests to run|\(cached\)' "$$log"; then \
	   echo "FAIL — the test did not genuinely run (a skip, no matching test, or a cached result)"; exit 1; \
	 fi; \
	 echo "  PASS — texts aligned with chunk_ids on L1-L3, splice fired, shift rejected. Log: $$log"

# Item 7.0: the vector path (docs/work/2026-11-29-embed-once/design.md section 3). seam-check's guards,
# same reasons: it OWNS its rag.server on a private port, and it fails unless the log shows every subtest
# PASS. The startup block is COPIED from seam-check, not shared, so that editing this target can never
# reopen item 1.4's verified one. The embedding is made by the gateway's own embed.Client. Loads
# nomic-embed-text, not the LLM. Not a measurement; the pressure level is recorded, not gated on.
seam-vector-check: ## Item 7.0: Retrieve with the gateway's vector returns the text path's chunks, oracle = Redis (NOT a measurement)
	@set -euo pipefail; \
	 log="$(SEAM_LOG)"; [ -n "$$log" ] || log=$$(mktemp -t seam-vector-check); \
	 echo "  memory pressure level: $$(sysctl -n kern.memorystatus_vm_pressure_level) (1 = normal/green, 2 = warn, 4 = critical; recorded, not gated)"; \
	 redis-cli -u $(SEAM_REDIS_URL) PING >/dev/null 2>&1 || { echo "FAIL — redis unreachable at $(SEAM_REDIS_URL)"; exit 1; }; \
	 n=$$( (lsof -t -nP -iTCP:50051 -sTCP:LISTEN 2>/dev/null || true) | sort -u | wc -l | tr -d ' '); \
	 echo "  info: $$n process(es) listening on :50051 (rag-server-reuseport; not used by this check)"; \
	 if lsof -t -nP -iTCP:$(SEAM_PORT) -sTCP:LISTEN >/dev/null 2>&1; then \
	   echo "FAIL — port $(SEAM_PORT) already has a listener; SO_REUSEPORT would share it"; exit 1; \
	 fi; \
	 ( cd $(RAG) && RAG_GRPC_ADDR=127.0.0.1:$(SEAM_PORT) REDIS_URL=$(SEAM_REDIS_URL) exec $(PY) -m rag.server ) & \
	 rag_pid=$$!; \
	 trap 'kill $$rag_pid 2>/dev/null || true' EXIT INT TERM; \
	 for i in $$(seq 60); do \
	   kill -0 $$rag_pid 2>/dev/null || { echo "FAIL — rag.server exited on startup"; exit 1; }; \
	   if nc -z 127.0.0.1 $(SEAM_PORT) 2>/dev/null; then break; fi; \
	   [ $$i -lt 60 ] || { echo "FAIL — rag.server not listening on $(SEAM_PORT) after 30 s"; exit 1; }; \
	   sleep 0.5; \
	 done; \
	 echo "  rag.server pid $$rag_pid on 127.0.0.1:$(SEAM_PORT), started from the working tree"; \
	 ( cd $(GATEWAY) && RAG_SEAM_ADDR=127.0.0.1:$(SEAM_PORT) REDIS_URL=$(SEAM_REDIS_URL) \
	   go test -count=1 -v -run '^TestSeamVector$$' ./internal/ragclient/ ) 2>&1 | tee "$$log"; \
	 for want in TestSeamVector TestSeamVector/power TestSeamVector/power-scoped TestSeamVector/policy TestSeamVector/policy-scoped TestSeamVector/crossed; do \
	   grep -q -- "--- PASS: $$want (" "$$log" || { echo "FAIL — no '--- PASS: $$want' in $$log"; exit 1; }; \
	 done; \
	 if grep -qE -- '--- SKIP|no tests to run|\(cached\)' "$$log"; then \
	   echo "FAIL — the test did not genuinely run (a skip, no matching test, or a cached result)"; exit 1; \
	 fi; \
	 echo "  PASS — the gateway's vector returns the text path's chunks (ids, order, texts, scores within 1e-6), and the crossed case follows the vector. Log: $$log"

# Item 2.1: the lexical support gate fed with text from the running retrieval service
# (docs/work/2026-10-10-support-gate-lexical-arm/plan.md, step 8b). seam-check's guards, same
# reasons: it OWNS its rag.server on a private port (never whatever answers on :50051), and it
# fails unless the log shows every subtest PASS. The startup block is COPIED from seam-check, not
# shared, so that editing this target can never reopen item 1.4's verified one.
# Retrieval only: loads nomic-embed-text (the query is embedded), not the LLM. Not a measurement,
# and not a request to /ask (the gate is not wired in yet). Same SEAM_* variables.
support-check: ## Item 2.1: lexical support gate on live retrieved text, oracle = Redis (NOT a measurement)
	@set -euo pipefail; \
	 log="$(SEAM_LOG)"; [ -n "$$log" ] || log=$$(mktemp -t support-check); \
	 echo "  memory pressure level: $$(sysctl -n kern.memorystatus_vm_pressure_level) (1 = normal/green, 2 = warn, 4 = critical; recorded, not gated)"; \
	 redis-cli -u $(SEAM_REDIS_URL) PING >/dev/null 2>&1 || { echo "FAIL — redis unreachable at $(SEAM_REDIS_URL)"; exit 1; }; \
	 n=$$( (lsof -t -nP -iTCP:50051 -sTCP:LISTEN 2>/dev/null || true) | sort -u | wc -l | tr -d ' '); \
	 echo "  info: $$n process(es) listening on :50051 (rag-server-reuseport; not used by this check)"; \
	 if lsof -t -nP -iTCP:$(SEAM_PORT) -sTCP:LISTEN >/dev/null 2>&1; then \
	   echo "FAIL — port $(SEAM_PORT) already has a listener; SO_REUSEPORT would share it"; exit 1; \
	 fi; \
	 ( cd $(RAG) && RAG_GRPC_ADDR=127.0.0.1:$(SEAM_PORT) REDIS_URL=$(SEAM_REDIS_URL) exec $(PY) -m rag.server ) & \
	 rag_pid=$$!; \
	 trap 'kill $$rag_pid 2>/dev/null || true' EXIT INT TERM; \
	 for i in $$(seq 60); do \
	   kill -0 $$rag_pid 2>/dev/null || { echo "FAIL — rag.server exited on startup"; exit 1; }; \
	   if nc -z 127.0.0.1 $(SEAM_PORT) 2>/dev/null; then break; fi; \
	   [ $$i -lt 60 ] || { echo "FAIL — rag.server not listening on $(SEAM_PORT) after 30 s"; exit 1; }; \
	   sleep 0.5; \
	 done; \
	 echo "  rag.server pid $$rag_pid on 127.0.0.1:$(SEAM_PORT), started from the working tree"; \
	 ( cd $(GATEWAY) && RAG_SEAM_ADDR=127.0.0.1:$(SEAM_PORT) REDIS_URL=$(SEAM_REDIS_URL) \
	   go test -count=1 -v -run '^TestSupportLive$$' ./internal/ragclient/ ) 2>&1 | tee "$$log"; \
	 for want in TestSupportLive TestSupportLive/fidelity TestSupportLive/paraphrase-query TestSupportLive/warranty-query; do \
	   grep -q -- "--- PASS: $$want (" "$$log" || { echo "FAIL — no '--- PASS: $$want' in $$log"; exit 1; }; \
	 done; \
	 if grep -qE -- '--- SKIP|no tests to run|\(cached\)' "$$log"; then \
	   echo "FAIL — the test did not genuinely run (a skip, no matching test, or a cached result)"; exit 1; \
	 fi; \
	 echo "  PASS — fixture text matches Redis, live retrieval scored, texts aligned. Verdicts are LOGGED, not asserted. Log: $$log"

epoch-advance: ## Item 4.2: advance the dataset epoch (ADR-008); creates the file at 1
	cd $(RAG) && $(PY) -m rag.epoch advance

# Item 4.2 DC 10: the live race. The script owns both processes (rag.server on :50053, the gateway on
# :18080) and its own epoch file in a temp directory, so it never touches data/dataset-epoch. Loads the
# LLM: check the pressure level first, every time. Never run beside `make verify` or another Redis test.
EVIDENCE ?= docs/work/2026-10-28-epoch-guard/evidence/race

epoch-race-check: ## Item 4.2 DC 10: epoch advanced mid-generation, write-back discarded (loads the LLM, NOT a measurement)
	@echo "  memory pressure level: $$(sysctl -n kern.memorystatus_vm_pressure_level) (1 = normal/green, 2 = warn, 4 = critical; recorded, not gated)"
	$(PY) experiments/scripts/epoch_race_check.py --evidence-dir $(EVIDENCE)

# Item 4.4: the update set and the edit path (docs/work/2026-10-29-update-set/design.md). All five are
# citable: no. The probe loads the embedding model, the live run loads both models: check the pressure
# level first, every time; it is recorded and never gates (design.md section 1). While update-set-check
# runs, Redis differs from v1: run nothing else against Redis or Ollama.
# EVIDENCE has a default above (4.2's), so the two targets below insist it was given on the command line.
update-set-probe: ## Item 4.4: qa_id -> chunk_ids for every validation query, IDs only (v1 in Redis; OUT=file)
	@test -n "$(OUT)" || { echo "FAIL -- give OUT=<file>, e.g. OUT=docs/work/2026-10-29-update-set/evidence/private/probe.json (qa_ids and chunk IDs stay private)"; exit 1; }
	@echo "  memory pressure level: $$(sysctl -n kern.memorystatus_vm_pressure_level) (1 = normal/green, 2 = warn, 4 = critical; recorded, not gated)"
	$(PY) experiments/scripts/update_set.py probe --out $(OUT)

update-set-verify: ## Item 4.4: check data/update-set-v1.json offline (counts, before/after, 30 -> 14 day edit, hash)
	$(PY) experiments/scripts/update_set.py verify

cache-reset: ## Item 4.4: delete t1: t2: lru: dep: entry: keys by SCAN+UNLINK, never FLUSHDB; refuses under a gateway
	$(PY) experiments/scripts/cache_reset.py

cache-digest: ## Item 6.0: one sha256 over the t1: t2: lru: dep: entry: keys, to show a write-disabled run changed nothing (OUT=<new file>)
	@test -n "$(OUT)" || { echo 'usage: make cache-digest OUT=<file>  (the file must not exist)'; exit 2; }
	@$(PY) experiments/scripts/cache_digest.py --out "$(OUT)"

# Item 6.0: M15, decisions changed by provenance (docs/contracts/metrics.md). Reads two runs' raw/ and the cache digest taken
# at the start of each (make cache-digest); no model, writes nothing unless OUT names a new file. It REFUSES a run that is
# not write-disabled, a pair that is not (3 or 3p, 4), repeated identities, and digests that differ or are fewer than two.
#   make provenance-join RUNS="<run_id of 3 or 3p> <run_id of 4>" DIGESTS="<file> <file>"
provenance-join: ## Item 6.0: M15, decisions changed by provenance, 3 or 3p against 4, static-cache runs only (RUNS="<a> <b>" DIGESTS="<files>")
	@test -n "$(RUNS)" -a -n "$(DIGESTS)" || { echo 'usage: make provenance-join RUNS="<run_id 3|3p> <run_id 4>" DIGESTS="<digest file> <digest file>"'; exit 2; }
	@$(PY) experiments/scripts/provenance_join.py $(RUNS) --digests $(DIGESTS) $(if $(OUT),--out "$(OUT)",)

update-set-check: ## Item 4.4: live run, fill + 20 edits + completeness/exactness/precision + a forced race (EVIDENCE=new dir)
	@test "$(origin EVIDENCE)" = "command line" || { echo "FAIL -- give EVIDENCE=<new folder>, e.g. EVIDENCE=docs/work/2026-10-29-update-set/evidence/live1"; exit 1; }
	@echo "  memory pressure level: $$(sysctl -n kern.memorystatus_vm_pressure_level) (1 = normal/green, 2 = warn, 4 = critical; recorded, not gated)"
	$(PY) experiments/scripts/update_set_check.py --evidence-dir $(EVIDENCE)

update-set-score: ## Item 4.4: score a saved run from its evidence folder (IDs in private/), never Redis; prints score.json (EVIDENCE=dir)
	@test "$(origin EVIDENCE)" = "command line" || { echo "FAIL -- give EVIDENCE=<folder>" >&2; exit 1; }
	@$(PY) experiments/scripts/score_update_set.py $(EVIDENCE)

# Item 5.1: the judge harness (docs/work/2026-10-30-judge-harness/design.md). All citable: no. One model is
# loaded at a time: the reference writer for judge-references (ADR-023), the generator for run-manifest, the judge for judge and
# judge-sanity, which refuse while the generator is loaded. The targets that load a model print the memory
# pressure level, and the scripts stop at 4 (judge-references, judge, judge-sanity, replay): check it first,
# every time. A missing argument fails with a usage line.
#
#   make judge-gold-check SPLIT=validation                      # offline: the gold labels
#   make judge-references SPLIT=validation                      # loads the reference writer; ~1 hour
#   DATASET_VERSION=v2 make judge-references SPLIT=validation REUSE_FROM=experiments/references/validation
#                                                               # v2: copies v1's matching references byte for byte
#   DATASET_VERSION=v2 make judge-references SPLIT=test         # v2 only: the test split is built there
#   RUN_ID=<id> CONFIG_ID=4 ... make dev                        # a run, then in a second shell:
#   make replay SPLIT=validation                                # every query once, seeded order
#   (stop the gateway, SIGINT)  make run-manifest RUN_ID=<id> GATEWAY_LOG=<file> SPLIT=validation
#   ollama stop <the generator>; make judge RUN_ID=<id>         # loads the judge
# Item 6.0a: the tau_P rule of design.md section 1 on the stored validation vectors and the title vectors in
# Redis (run `make docmeta` first). Read-only, no model. OUT is where the JSON result goes.
SCOPE_TRIAL_EVIDENCE := docs/work/2026-11-13-tier2-scope-by-evidence/evidence
scope-calibrate: ## Item 6.0a: tau_P from the stored validation vectors and the title vectors in Redis; read-only, no model (OUT=file)
	$(PY) experiments/scripts/scope_calibrate.py --out "$(or $(OUT),$(SCOPE_TRIAL_EVIDENCE)/scope-calibrate.json)"

# Item 6.0a, done condition 4 (citable: no): the old and the served generator prompt on 120 seeded validation
# queries. Loads the embedding model and the generator: check `sysctl kern.memorystatus_vm_pressure_level`
# first, every time. The answers hold Amazon-PQA wording and go to evidence/private/; an existing OUT is never
# overwritten, so a second probe (the P2 prompt) needs its own OUT and SUMMARY.
prompt-probe: ## Item 6.0a: old vs served generator prompt on 120 seeded validation queries (loads the generator, citable: no; OUT= SUMMARY=)
	$(PY) experiments/scripts/prompt_probe.py \
	  --out "$(or $(OUT),$(SCOPE_TRIAL_EVIDENCE)/private/prompt-probe.jsonl)" \
	  --summary "$(or $(SUMMARY),$(SCOPE_TRIAL_EVIDENCE)/prompt-probe.json)"

# Item 6.0a: the two trial runs (arm off, then arm on) after `make judge` on each: the table of done
# condition 11 and the adoption verdict. Reads raw/ and judge/, writes only OUT. No model.
#   make scope-trial RUNS="<run_id off> <run_id on>"
scope-trial: ## Item 6.0a: per lane and arm hits, judged correct/wrong, Wilson intervals, and the adoption verdict (RUNS="<off> <on>"; OUT=file)
	@test -n "$(RUNS)" || { echo 'usage: make scope-trial RUNS="<run_id off> <run_id on>"'; exit 2; }
	$(PY) experiments/scripts/scope_trial.py $(RUNS) --out "$(or $(OUT),$(SCOPE_TRIAL_EVIDENCE)/scope-trial.json)"

# Item 6.1: the numbers of one judged run (a', absolute M08, M20, the layers), and the objective over several. They
# read raw/ and judge/ and print; no model, nothing written under experiments/results/. The recipes are quiet (@), so
# stdout is JSON and can be redirected. WORKLOAD adds the slices of Entry 11 of docs/preregistration.md.
#   make point-metrics RUN_ID=<id> [WORKLOAD=data/workload-v1-validation.json]
#   make select-point RUNS="<id> <id> ..."
point-metrics: ## Item 6.1: a', absolute M08, M20, layers and (WORKLOAD=<file>) the Entry 11 slices of one judged run; read-only, no model
	@test -n "$(RUN_ID)" || { echo 'usage: make point-metrics RUN_ID=<id> [WORKLOAD=<file>]'; exit 2; }
	@$(PY) experiments/scripts/point_metrics.py --run-id "$(RUN_ID)" $(if $(WORKLOAD),--workload "$(WORKLOAD)",) $(if $(FLOOR),--floor "$(FLOOR)",)

select-point: ## Item 6.1: the H1 verdict and Entry 11's objective over judged runs; read-only, no model (RUNS="<id> <id> ...")
	@test -n "$(RUNS)" || { echo 'usage: make select-point RUNS="<run_id> <run_id> ..."'; exit 2; }
	@$(PY) experiments/scripts/select_point.py $(RUNS) --workload "$(if $(filter command line,$(origin WORKLOAD)),$(WORKLOAD),data/workload-$(DATASET_VERSION)-validation.json)" $(if $(FLOOR),--floor "$(FLOOR)",)

# Item 6.1, review change 1: M22, the reuse oracle of one run (docs/contracts/metrics.md). A judge-free reading of
# every hit-or-miss decision against the workload's labels: rho, recall, precision, the false misses by cause. It reads
# raw/ and the workload file and prints JSON; no model, nothing written under experiments/results/. Quiet (@), like
# point-metrics, so stdout can be redirected. RUN_ID and WORKLOAD are both required.
#   make reuse-oracle RUN_ID=<id> WORKLOAD=data/workload-v1-validation.json
reuse-oracle: ## Item 6.1 (review change): M22, the reuse oracle of one run; read-only, no model (RUN_ID=<id> WORKLOAD=<file>)
	@test -n "$(RUN_ID)" -a -n "$(WORKLOAD)" || { echo 'usage: make reuse-oracle RUN_ID=<id> WORKLOAD=<file>'; exit 2; }
	@$(PY) experiments/scripts/reuse_oracle.py --run-id "$(RUN_ID)" --workload "$(WORKLOAD)"

judge-gold-check: ## Item 5.1: audit the workload's gold labels, offline (SPLIT=validation)
	@test -n "$(SPLIT)" || { echo "usage: make judge-gold-check SPLIT=validation"; exit 2; }
	$(PY) experiments/scripts/judge_references.py --dataset $(DATASET_VERSION) gold-check --split "$(SPLIT)"

judge-references: ## Item 5.1: one gold-anchored reference per query; needs corpus-index-check to pass (loads the reference writer, ADR-023; SPLIT=validation, v2 also test; REUSE_FROM=<set>)
	@test -n "$(SPLIT)" || { echo "usage: make judge-references SPLIT=validation|test [REUSE_FROM=<finished set>]  (test is v2's)"; exit 2; }
	@echo "  memory pressure level: $$(sysctl -n kern.memorystatus_vm_pressure_level) (1 = normal/green, 2 = warn, 4 = critical; the script stops at 4)"
	$(PY) experiments/scripts/judge_references.py --dataset $(DATASET_VERSION) build --split "$(SPLIT)" $(if $(REUSE_FROM),--reuse-from "$(REUSE_FROM)",)

replay: ## Item 5.1: send every query of a split once to the gateway on :8080, seeded order (SPLIT=validation)
	@test -n "$(SPLIT)" || { echo "usage: make replay SPLIT=validation"; exit 2; }
	$(PY) experiments/scripts/replay.py --dataset $(DATASET_VERSION) --split "$(SPLIT)"

run-manifest: ## Item 5.1: write results/RUN_ID/manifest.yaml from raw/ and the gateway log; stop the gateway first (loads both models; PRESSURE=<pressure.jsonl>, required unless RUN_ID ends in -explore)
	@test -n "$(RUN_ID)" -a -n "$(GATEWAY_LOG)" -a -n "$(SPLIT)" || { \
	   echo "usage: make run-manifest RUN_ID=<id> GATEWAY_LOG=<file> SPLIT=validation"; exit 2; }
	@echo "  memory pressure level: $$(sysctl -n kern.memorystatus_vm_pressure_level) (1 = normal/green, 2 = warn, 4 = critical; recorded, not gated)"
	$(PY) experiments/scripts/run_manifest.py write --dataset $(DATASET_VERSION) --run-id "$(RUN_ID)" --gateway-log "$(GATEWAY_LOG)" \
	  --split "$(SPLIT)" --frozen-np $(OLLAMA_NUM_PARALLEL) --ollama-version $(OLLAMA_VERSION) \
	  --llm-blob $(LLM_BLOB) --cache-ram $(RUNNER_CACHE_RAM) --ctx-checkpoints $(RUNNER_CTX_CHECKPOINTS) \
	  --require-pressure $(if $(PRESSURE),--pressure "$(PRESSURE)",)

run-manifest-check: ## Item 5.1: check results/RUN_ID/manifest.yaml: fields, arms against the records (GATEWAY_LOG= also checks the log)
	@test -n "$(RUN_ID)" || { echo "usage: make run-manifest-check RUN_ID=<id> [GATEWAY_LOG=<file>]"; exit 2; }
	$(PY) experiments/scripts/run_manifest.py check --run-id "$(RUN_ID)" --repo "$(CURDIR)" $(if $(GATEWAY_LOG),--gateway-log "$(GATEWAY_LOG)",)

judge: ## Item 5.1: judge every served answer of results/RUN_ID/raw/ (loads the judge; unload the generator first)
	@test -n "$(RUN_ID)" || { echo "usage: make judge RUN_ID=<id>"; exit 2; }
	@echo "  memory pressure level: $$(sysctl -n kern.memorystatus_vm_pressure_level) (1 = normal/green, 2 = warn, 4 = critical; the script stops at 4)"
	$(PY) experiments/scripts/judge.py run --run-id "$(RUN_ID)"

judge-sanity: ## Item 5.1: judge hand-made pairs; any wrong verdict exits 1 (loads the judge; FILE=<sanity.jsonl>)
	@test -n "$(FILE)" || { echo "usage: make judge-sanity FILE=<sanity.jsonl>"; exit 2; }
	@echo "  memory pressure level: $$(sysctl -n kern.memorystatus_vm_pressure_level) (1 = normal/green, 2 = warn, 4 = critical; the script stops at 4)"
	$(PY) experiments/scripts/judge.py sanity --file "$(FILE)"

# Item 6.2: the configuration sweep (docs/work/2026-11-18-config-sweep/design.md). `sweep` runs each cell of the cell file as a
# chain of the targets above (cache-reset, the gateway, replay, run-manifest with the run's pressure samples, judge,
# point-metrics) and resumes from what experiments/results/ holds; it never removes or edits a run. It waits for pressure 1
# before each cell and records it during the run (citable: yes, valid only in green). LIMIT=1 is the pilot. DRY=1 prints the
# cells and their environments and starts nothing. SPLIT=test is refused until cells-v2-test.json is committed and its sha256
# is in docs/preregistration.md.
SWEEP_EVIDENCE ?= docs/work/2026-11-18-config-sweep/evidence

sweep: demo-edits-check ## Item 6.2: run the cells of a cell file, resumable; waits for green pressure (SPLIT=validation|test CELLS=<file> DRY=1 LIMIT=n)
	$(if $(DRY),,caffeinate -i )$(PY) experiments/scripts/sweep.py run --split "$(or $(SPLIT),validation)" \
	  $(if $(CELLS),--cells "$(CELLS)",) $(if $(DRY),--dry,) $(if $(LIMIT),--limit $(LIMIT),) --evidence "$(SWEEP_EVIDENCE)"

# A measured run refuses while a demo edit is not restored: the admin page can change the frozen corpus, and
# a run on a changed corpus is not the run the freeze describes. Fails only when the corpus is modified.
demo-edits-check: ## Fail unless the corpus is pristine and no demo edit is saved (Redis up)
	@cd $(RAG) && $(PY) -m rag.admin check --strict

sweep-status: ## Item 6.2: one row per cell; exit 0 only when every cell has exactly one done run (SPLIT= CELLS= IDS=1 prints the done RUN_IDs)
	@$(PY) experiments/scripts/sweep.py status --split "$(or $(SPLIT),validation)" $(if $(CELLS),--cells "$(CELLS)",) $(if $(IDS),--ids,)

test-plan: ## Item 6.2: write experiments/sweep/cells-v2-test.json from the 52 validation runs; refuses an existing file; read-only, no model
	@$(PY) experiments/scripts/headline_b.py plan

headline-b: ## Item 6.2: Entry 11's reading of Headline B on the test runs, with Wilson intervals; read-only, no model
	@$(PY) experiments/scripts/headline_b.py read $(if $(FLOOR),--floor "$(FLOOR)",)

# Item 5.2: the labelling ablation (docs/work/2026-11-11-labelling-ablation/design.md). Five steps, in this
# order; each writer refuses when its output exists. Only ablation-rf-sanity (citable: no) loads the judge, and
# it refuses while the generator is loaded. The reference-free run (ablation-rf) was removed by Entry 6 of
# docs/preregistration.md: judge-rf-v1 failed its sanity check and is used for no score. The sheets hold
# question and PQA text, so they are written under the trail's gitignored evidence/private/.
#
#   make ablation-draw RUN_ID=<id>          # twice: the second run prints `identical`
#   make ablation-rf-sanity                 # the 12 sanity pairs; three runs, same verdicts
#   make ablation-sheet RUN_ID=<id>         # the blind sheet
#   (the author labels the sheet)
#   make ablation-lock RUN_ID=<id>          # locks the labels, writes the second sheet
#   (the author marks the second sheet)
#   make ablation-score RUN_ID=<id>         # scores and prints the tables
ABLATION_TRAIL := docs/work/2026-11-11-labelling-ablation
ABLATION_SANITY := docs/work/2026-10-30-judge-harness/evidence/private/sanity-v1.jsonl

ablation-draw: ## Item 5.2: draw the labelling sample from results/RUN_ID; a second run says identical (RUN_ID=<id>)
	@test -n "$(RUN_ID)" || { echo "usage: make ablation-draw RUN_ID=<id>"; exit 2; }
	$(PY) experiments/scripts/label_ablation.py draw --run-id "$(RUN_ID)"

ablation-rf-sanity: ## Item 5.2: the 12 sanity pairs through the reference-free judge; a wrong verdict exits 1 (loads the judge, citable: no; FILE=<sanity.jsonl>)
	@echo "  memory pressure level: $$(sysctl -n kern.memorystatus_vm_pressure_level) (1 = normal/green, 2 = warn, 4 = critical; the script stops at 4)"
	$(PY) experiments/scripts/label_ablation.py rf-sanity --file "$(or $(FILE),$(ABLATION_SANITY))"

ablation-sheet: ## Item 5.2: write the author's blind sheet to the trail's evidence/private/ (RUN_ID=<id>)
	@test -n "$(RUN_ID)" || { echo "usage: make ablation-sheet RUN_ID=<id>"; exit 2; }
	$(PY) experiments/scripts/label_ablation.py sheet --run-id "$(RUN_ID)" --sheet "$(ABLATION_TRAIL)/evidence/private/sheet.md"

ablation-lock: ## Item 5.2: lock the author's labels, then write the second sheet to evidence/private/refsheet.md (RUN_ID=<id>)
	@test -n "$(RUN_ID)" || { echo "usage: make ablation-lock RUN_ID=<id>"; exit 2; }
	$(PY) experiments/scripts/label_ablation.py lock --run-id "$(RUN_ID)" --sheet "$(ABLATION_TRAIL)/evidence/private/sheet.md" --refsheet "$(ABLATION_TRAIL)/evidence/private/refsheet.md"

ablation-score: ## Item 5.2: score the ablation, write refcheck.jsonl and scores.json, print the tables (RUN_ID=<id>)
	@test -n "$(RUN_ID)" || { echo "usage: make ablation-score RUN_ID=<id>"; exit 2; }
	$(PY) experiments/scripts/label_ablation.py score --run-id "$(RUN_ID)" --sheet "$(ABLATION_TRAIL)/evidence/private/sheet.md" --refsheet "$(ABLATION_TRAIL)/evidence/private/refsheet.md"

ablation-floor: ## Item 5.3: the judge's noise floor and the correction, from the locked ablation files (RUN_ID=<id>)
	@test -n "$(RUN_ID)" || { echo "usage: make ablation-floor RUN_ID=<id>"; exit 2; }
	$(PY) experiments/scripts/noise_floor.py --run-id "$(RUN_ID)"

# ADR-039 (item 6.2, docs/work/2026-11-18-config-sweep/design.md section 3 D3). Part A measures the judge's floor again on
# `v2` (150 hits, 30 a family); Part B is the author's hand audit of the two headline points on test (300 hits a point,
# two passes). Sheets and samples hold PQA text or the point of an item, so they go under the trail's gitignored
# evidence/private/; the tracked outputs are floor-v2.json, hand-audit.json and hand-audit.txt (counts and hashes). No model
# is loaded. FLOOR=<file> makes point-metrics, select-point and headline-b read that floor (unset: ADR-026's).
#
#   make floor-v2-draw RUNS="$(make -s sweep-status IDS=1)"   # twice: the second prints `identical`
#   make floor-v2-sheet                                      # then the author labels it
#   make floor-v2-lock                                       # locks the labels, writes the reference sheet
#   (the author marks the reference sheet)  make floor-v2-score
#   make audit-draw RUNS="<test run of 4> <test run of 3>" ; make audit-sheet ; (pass 1) ; make audit-lock && make audit-sheet2
#   (pass 2) ; make audit-lock2 && make audit-score
FLOOR_V2_DIR := docs/work/2026-11-18-config-sweep/evidence/private/floor-v2
AUDIT_DIR := docs/work/2026-11-18-config-sweep/evidence/private/audit

floor-v2-draw: ## ADR-039 A: draw 30 hits a family from the 52 validation runs; a second run says identical (RUNS="<id> ...")
	@test -n "$(RUNS)" || { echo 'usage: make floor-v2-draw RUNS="$$(make -s sweep-status IDS=1)"'; exit 2; }
	$(PY) experiments/scripts/label_ablation.py floor-draw --dir "$(FLOOR_V2_DIR)" --runs $(RUNS)

floor-v2-sheet: ## ADR-039 A: the floor's blind sheet under evidence/private/floor-v2/
	$(PY) experiments/scripts/label_ablation.py floor-sheet --dir "$(FLOOR_V2_DIR)"

floor-v2-lock: ## ADR-039 A: lock the author's floor labels, then write the reference sheet
	$(PY) experiments/scripts/label_ablation.py floor-lock --dir "$(FLOOR_V2_DIR)"
	$(PY) experiments/scripts/label_ablation.py floor-refsheet --dir "$(FLOOR_V2_DIR)"

floor-v2-refsheet: ## ADR-039 A: write the reference sheet alone, from the locked labels
	$(PY) experiments/scripts/label_ablation.py floor-refsheet --dir "$(FLOOR_V2_DIR)"

floor-v2-score: ## ADR-039 A: score the v2 floor into evidence/floor-v2.json (counts and hashes)
	$(PY) experiments/scripts/label_ablation.py floor-score --dir "$(FLOOR_V2_DIR)"

audit-draw: ## ADR-039 B: draw 300 hits a point from the two test runs, one shuffle (RUNS="<test run of 4> <test run of 3>")
	@test -n "$(RUNS)" || { echo 'usage: make audit-draw RUNS="<test run of 4> <test run of 3>"'; exit 2; }
	$(PY) experiments/scripts/label_ablation.py audit-draw --dir "$(AUDIT_DIR)" --runs $(RUNS)

audit-sheet: ## ADR-039 B: pass 1, the blind sheet of both points
	$(PY) experiments/scripts/label_ablation.py audit-sheet --dir "$(AUDIT_DIR)"

audit-lock: ## ADR-039 B: lock pass 1
	$(PY) experiments/scripts/label_ablation.py audit-lock --dir "$(AUDIT_DIR)"

audit-sheet2: ## ADR-039 B: pass 2, the entry MISS of each hit marked incorrect
	$(PY) experiments/scripts/label_ablation.py audit-sheet2 --dir "$(AUDIT_DIR)"

audit-lock2: ## ADR-039 B: lock pass 2
	$(PY) experiments/scripts/label_ablation.py audit-lock2 --dir "$(AUDIT_DIR)"

audit-score: ## ADR-039 B: hand a', Wilson 95 %, holds and certified into evidence/hand-audit.json and .txt
	$(PY) experiments/scripts/label_ablation.py audit-score --dir "$(AUDIT_DIR)"

# The raw archive (item 5.4, ADR-027). A run's raw/ and judge/ hold PQA text, so they are gitignored. `raw-archive`
# writes one tar per run to $(RAW_ARCHIVE_DIR), outside the repository and never pushed, and the tracked hash list
# results/<run>/archive.sha256. Run it right after the run's last write-once step (`make judge` for a judged run).
# `raw-restore` puts the two folders back on a clean checkout and checks them against the list.
RAW_ARCHIVE_DIR ?= $(HOME)/thesis-raw-archive

raw-archive: ## Item 5.4: archive a run's raw/ and judge/ outside the repo and write archive.sha256 (RUN_ID=<id>)
	@test -n "$(RUN_ID)" || { echo "usage: make raw-archive RUN_ID=<id>"; exit 2; }
	$(PY) experiments/scripts/raw_archive.py archive --run-id "$(RUN_ID)" --archive-dir "$(RAW_ARCHIVE_DIR)"

raw-check: ## Item 5.4: check raw/ and judge/ against archive.sha256 (RUN_ID=<id>; without it, every run)
	$(PY) experiments/scripts/raw_archive.py check $(if $(RUN_ID),--run-id "$(RUN_ID)") --archive-dir "$(RAW_ARCHIVE_DIR)"

raw-restore: ## Item 5.4: put raw/ and judge/ back from the archive, then check them (RUN_ID=<id>)
	@test -n "$(RUN_ID)" || { echo "usage: make raw-restore RUN_ID=<id>"; exit 2; }
	$(PY) experiments/scripts/raw_archive.py restore --run-id "$(RUN_ID)" --archive-dir "$(RAW_ARCHIVE_DIR)"

figures-clean-check: ## Item 5.4: a clean copy plus the archive draws byte-identical figures (the Phase 5 exit)
	RAW_ARCHIVE_DIR="$(RAW_ARCHIVE_DIR)" bash experiments/scripts/figures_clean_check.sh

load-smoke: ## k6 harness shakedown against a LOCAL gateway (NOT a measurement)
	@command -v k6 >/dev/null || { echo "SKIPPED -- k6 not installed"; exit 0; }
	@lsof -ti tcp:8080 >/dev/null 2>&1 || { echo "FAIL -- no gateway on :8080 (make dev)"; exit 1; }
	@echo "  ┌─────────────────────────────────────────────────────────────┐"
	@echo "  │  SHAKEDOWN ONLY. The load generator is CO-HOSTED with the    │"
	@echo "  │  system under test, so these numbers are NOT citable.        │"
	@echo "  │  Co-hosted is the supported regime (ADR-001): a thesis       │"
	@echo "  │  figure is a bound, never a ceiling. experiments/k6/README.md │"
	@echo "  └─────────────────────────────────────────────────────────────┘"
	k6 run -e RATE_RPS=2 -e VUS=4 -e DURATION=20s experiments/k6/ask.js

# The corpus sensitivity gate (data-card.md 7). Nothing is frozen until all five criteria pass,
# and the script refuses to print a snapshot digest until they do. G5 is lexical: the author's read
# of every policy document is its other half.
#
#   make gate-corpus                       # G1..G5 against data/v1 -- needs redis + ollama + ingest
#   make gate-corpus STRUCTURAL=1          # G3/G4/G5 only -- needs a workload; before one exists,
#                                          # make policy-check runs G5 on the policy documents
#   make gate-corpus VERSION=dev-v0 ...    # shakedown; dev-v0 is NOT gated
#   make gate-corpus STRUCTURAL=1 CORPUS_DIR=<dir>   # a scratch corpus (item 3.4: the drafts and
#                                          # the policies), before data/v1 exists; never frozen
# The workload's two split files are found by name beside WORKLOAD (workload-v1-validation.json,
# workload-v1-test.json), re-derived from it, and hashed with it.
#
# Stage 2 first checks that the index in Redis is the corpus on disk, then loads nomic-embed-text.
# Check `sysctl kern.memorystatus_vm_pressure_level` = 1 (normal, green) before it, every time: the gate reads the
# level itself and writes every reading to the report, and a run with any reading but 1 is discarded.
#   ACCEPT_FAILED=G1     ADR-014 ONLY: let a run in which G1 is the only failure print the digest as a
#                        RECORDED FAILURE (exit code 3, passed stays false). Only G1, only v1, only for
#                        the pinned files. Use it for item 3.6's two freeze runs, with REPORT= and
#                        RETRIEVAL_OUT= pointing at NEW folders (data/v1-draft/gate/run1/ holds the
#                        failed first run). Exit codes: 0 pass, 3 recorded failure, 1 anything else.
#   REPORT=<file>        also write the full result as JSON
#   RETRIEVAL_OUT=<dir>  write each split's retrieval (ids and sets, no text) -- under data/v1-draft/
#   VECTORS=<file>       compare this run's query vectors with item 3.4's (data/v1-draft/workload/vectors.json)
VERSION ?= $(DATASET_VERSION)
WORKLOAD ?= data/workload-$(VERSION).json
CORPUS_DIR ?=
gate-corpus: ## Run the corpus sensitivity gate and, if it passes, print the snapshot hash. Memory check first
	@test -d "$(or $(CORPUS_DIR),data/$(VERSION))" || { \
	   echo "FAIL -- no corpus at $(or $(CORPUS_DIR),data/$(VERSION))"; exit 1; }
	@test -f "$(WORKLOAD)" || { \
	   echo "FAIL -- no workload at $(WORKLOAD)"; \
	   echo "        It must live OUTSIDE data/$(VERSION)/: rag.ingest globs that directory and"; \
	   echo "        asserts doc_id == filename, so a workload file dropped in it breaks ingestion."; \
	   exit 1; }
	$(PY) experiments/scripts/corpus_gate.py --dataset $(DATASET_VERSION) --version $(VERSION) --workload $(WORKLOAD) \
	  $(if $(CORPUS_DIR),--corpus-dir "$(CORPUS_DIR)",) \
	  $(if $(STRUCTURAL),--structural-only,) $(if $(REPORT),--report $(REPORT),) \
	  $(if $(RETRIEVAL_OUT),--retrieval-out $(RETRIEVAL_OUT),) $(if $(VECTORS),--vectors $(VECTORS),) \
	  $(if $(ACCEPT_FAILED),--accept-failed $(ACCEPT_FAILED),)

# Item 3.6: freezing v1 (docs/work/2026-10-22-corpus-freeze/design.md 2.2). In order:
#   make corpus-assemble                          # data/v1/ from the drafts and the policy documents
#   DATASET_VERSION=v1 make ingest                # memory check first
#   make corpus-index-check                       # is the index the corpus?
#   make gate-corpus REPORT=data/v1-draft/gate/run1/report.json RETRIEVAL_OUT=data/v1-draft/gate/run1 \
#        VECTORS=data/v1-draft/workload/vectors.json
#   ...the same from a fresh ingest, into run2/
#   make corpus-freeze                            # data/v1-freeze.json, once
#   make corpus-verify
# Since 2026-10-29 Redis keeps v1 (dev-v0 is retired, item 4.4 design section 4). Every v1 run, and every reference generation,
# starts with `DATASET_VERSION=v1 make ingest` and `make corpus-index-check`. None of these four is
# part of `make verify`: data/v1/ is gitignored.
corpus-assemble: ## Item 3.6: build data/v1/ from the drafts and the policy documents (bytes, copied)
	$(PY) experiments/scripts/freeze_corpus.py --dataset $(DATASET_VERSION) assemble

# Reads Redis and Ollama's tag list. Loads no model, so there is no memory check.
corpus-index-check: ## Item 3.6: is the index in Redis the v1 corpus on disk? (Redis and Ollama up)
	$(PY) experiments/scripts/freeze_corpus.py --dataset $(DATASET_VERSION) check-index

RUN1 ?= data/$(DATASET_VERSION)-draft/gate/run1/report.json
RUN2 ?= data/$(DATASET_VERSION)-draft/gate/run2/report.json
corpus-freeze: ## Item 3.6: write data/v1-freeze.json from two passing gate runs, or two that record G1 as failed (ADR-014); once
	$(PY) experiments/scripts/freeze_corpus.py --dataset $(DATASET_VERSION) freeze --run1 $(RUN1) --run2 $(RUN2)

# Reads Ollama's tag list. Loads no model, so there is no memory check.
corpus-verify: ## Item 3.6: do the v1 files, chunks, model and config still match data/v1-freeze.json?
	$(PY) experiments/scripts/freeze_corpus.py --dataset $(DATASET_VERSION) verify

# Item 3.1: the Amazon-PQA builder (docs/data-card.md 1, ADR-002). The builder has NO network code.
# pqa-fetch is the only step that touches the network, and it only downloads: the builder verifies
# every byte by sha256 before it parses a line. The pinned file list lives in build_pqa.py only; this
# target reads it with --list, so there is no second copy to drift. The & in led_&_lcd_tvs is %26 in
# the URL and & in the file name; the list already says so.
#
#   make pqa-fetch     # download or resume into data/raw/pqa/ (gitignored, never redistributed)
#   make pqa-build     # Stops 0-3, then data/v1-draft/pqa/*.jsonl and the tracked data/pqa-manifest.json
#   make pqa-verify    # offline: hash the files on disk against the manifest
PQA_DIR ?= data/raw/pqa
pqa-fetch: ## Item 3.1: download or resume the six Amazon-PQA files into data/raw/pqa/ (network; ~1.9 GB)
	@command -v curl >/dev/null || { echo "FAIL -- curl not found"; exit 1; }
	@mkdir -p "$(PQA_DIR)"
	@list=$$(mktemp); trap 'rm -f "$$list"' EXIT; \
	 $(PY) experiments/scripts/build_pqa.py --dataset $(DATASET_VERSION) --list > "$$list" || exit 1; \
	 while read -r file url size; do \
	   have=$$( [ -f "$(PQA_DIR)/$$file" ] && wc -c < "$(PQA_DIR)/$$file" | tr -d ' ' ); \
	   if [ "$${have:-0}" = "$$size" ]; then echo "  present  $$file"; continue; fi; \
	   echo "  fetching $$file ($${have:-0} of $$size bytes)"; \
	   curl -fL --retry 5 --retry-delay 5 -C - -o "$(PQA_DIR)/$$file" "$$url" || exit 1; \
	 done < "$$list"
	@echo "  done. Next: make pqa-build (it checks every file by sha256 before parsing)"

pqa-build: ## Item 3.1: verify, parse and check the six PQA files; write data/v1-draft/pqa/ and data/pqa-manifest.json
	$(PY) experiments/scripts/build_pqa.py --dataset $(DATASET_VERSION)

pqa-verify: ## Item 3.1: offline -- hash the PQA files and the interim files on disk against data/pqa-manifest.json
	$(PY) experiments/scripts/build_pqa.py --dataset $(DATASET_VERSION) --verify

# Item 3.2: select into the thick tail (docs/work/2026-10-19-pqa-thick-tail-selection/design.md).
# Reads the interim only through iter_interim; writes gitignored drafts under data/v1-draft/ and the
# tracked data/pqa-selection.json (counts and digests only). No model is loaded.
#
#   make pqa-select          # select 152 products, print the funnel and the report
#   make pqa-select-verify   # offline: hash the drafts against data/pqa-selection.json
#   make pqa-audit-sheet     # data/v1-draft/audit/sheet.csv: 100 questions, no tag, for the author to mark
#   make pqa-audit-score     # score the marked sheet into the task trail (counts only)
AUDIT_OUT ?= docs/work/2026-10-19-pqa-thick-tail-selection/evidence/audit.json
pqa-select: ## Item 3.2: select 152 products into data/v1-draft/products/ and data/pqa-selection.json
	$(PY) experiments/scripts/select_pqa.py --dataset $(DATASET_VERSION)

pqa-select-verify: ## Item 3.2: offline -- hash the selection drafts against data/pqa-selection.json
	$(PY) experiments/scripts/select_pqa.py --dataset $(DATASET_VERSION) --verify

pqa-audit-sheet: ## Item 3.2: write the blind audit sheet (gitignored) for the author to mark
	$(PY) experiments/scripts/select_pqa.py --dataset $(DATASET_VERSION) --audit-sheet

pqa-audit-score: ## Item 3.2: score the marked audit sheet into AUDIT_OUT (counts only)
	$(PY) experiments/scripts/select_pqa.py --dataset $(DATASET_VERSION) --audit-score $(AUDIT_OUT)

# Item 3.2, design 3.1: ePQA (CDLA-Sharing-1.0) at a pinned commit, for the answerability check only.
# Same shape as pqa-fetch: the file list lives in answerability_check.py (--list); the script checks
# every byte by sha256 before it reads one. Each run appends the time and the hashes to EPQA_LOG, so
# the trail shows the labels were fetched AFTER the rule was committed (review L6).
EPQA_DIR ?= data/raw/epqa
EPQA_LOG ?= docs/work/2026-10-19-pqa-thick-tail-selection/evidence/epqa-fetch.log
epqa-fetch: ## Item 3.2: download the three ePQA CSVs into data/raw/epqa/ (network; 46 MB)
	@command -v curl >/dev/null || { echo "FAIL -- curl not found"; exit 1; }
	@mkdir -p "$(EPQA_DIR)"
	@list=$$(mktemp); trap 'rm -f "$$list"' EXIT; \
	 $(PY) experiments/scripts/answerability_check.py --list > "$$list" || exit 1; \
	 while read -r file url size; do \
	   have=$$( [ -f "$(EPQA_DIR)/$$file" ] && wc -c < "$(EPQA_DIR)/$$file" | tr -d ' ' ); \
	   if [ "$${have:-0}" = "$$size" ]; then echo "  present  $$file"; continue; fi; \
	   echo "  fetching $$file ($${have:-0} of $$size bytes)"; \
	   curl -fL --retry 5 --retry-delay 5 -C - -o "$(EPQA_DIR)/$$file" "$$url" || exit 1; \
	 done < "$$list"
	@{ date -u +"%Y-%m-%dT%H:%M:%SZ epqa-fetch"; shasum -a 256 "$(EPQA_DIR)"/*.csv; } | tee -a "$(EPQA_LOG)"

pqa-answerability: ## Item 3.2: agreement of the answerability rule with ePQA's labels (counts only)
	$(PY) experiments/scripts/answerability_check.py

# Item 3.3: the authored policy documents (docs/work/2026-10-20-policy-documents/design.md 6).
# Offline: no Redis, no Ollama. The folder is the dataset's (data/policies-v1 or data/policies-v2, the
# tracked SOURCE of its policies, not a dataset version -- never pass it as VERSION=); POLICY_DIR=<dir>
# overrides it. G5 is corpus_gate.check_g5, the one implementation.
POLICY_DIR ?=
policy-check: ## Item 3.3: check the policy documents (schema, terms, >= 3 chunks, G5)
	$(PY) experiments/scripts/check_policies.py --dataset $(DATASET_VERSION) $(if $(POLICY_DIR),--dir $(POLICY_DIR),)

policy-sources: ## Item 3.3: brand and risky-title counts of the 3.2 selection (counts only)
	$(PY) experiments/scripts/check_policies.py --dataset $(DATASET_VERSION) --product-counts

# Item 3.4: the workload's model layer (docs/work/2026-10-21-workload-generator/rules.md). Sheets
# hold PQA text, so they go to a scratch directory OUTSIDE the repository (the script refuses any
# other); the model layer is data/v1-draft/workload/model-layer.jsonl (gitignored). sheets and
# import refuse to run while rules.md is uncommitted or changed. No model is loaded.
#   make workload-status                                 # open tasks per round, counts only
#   make workload-sheets ROUND=label OUT=<scratch dir>   # ROUND: label, write, check
#   make workload-import IN=<scratch dir>/label-01.rows.jsonl
workload-status: ## Item 3.4: open model-layer tasks per round (counts only)
	$(PY) experiments/scripts/build_workload.py --dataset $(DATASET_VERSION) status

workload-sheets: ## Item 3.4: write one round's open tasks as sheets, OUTSIDE the repository
	@test -n "$(ROUND)" -a -n "$(OUT)" || { echo "usage: make workload-sheets ROUND=label|write|check OUT=<dir>"; exit 2; }
	$(PY) experiments/scripts/build_workload.py --dataset $(DATASET_VERSION) sheets --round $(ROUND) --out "$(OUT)"

workload-import: ## Item 3.4: import a rows file (MODEL=<id> records the writer; the default is nominal)
	@test -n "$(IN)" || { echo "usage: make workload-import IN=<rows file>"; exit 2; }
	$(PY) experiments/scripts/build_workload.py --dataset $(DATASET_VERSION) import "$(IN)" $(if $(MODEL),--model "$(MODEL)",)

workload-labels: ## Item 3.4: write the pass-1 report, evidence/labels.md (counts only)
	$(PY) experiments/scripts/build_workload.py --dataset $(DATASET_VERSION) labels

# Plan step 10, the author's read: 30 kept rows (5 per type) in a gitignored CSV under
# data/v1-draft/workload/; the author marks rule_ok and shopper yes or no, then the score writes
# evidence/author-read.md (counts only) and exits 1 when 3 or more rows break their rule.
#   make workload-author-sheet            # FORCE=1 overwrites a sheet that already has marks
#   make workload-author-score
# v2 (done condition 6): N=60 reads 60 rows, 6 or 7 a department, seeded; the score is reported, never gated.
#   DATASET_VERSION=v2 make workload-author-sheet N=60 && DATASET_VERSION=v2 make workload-author-score N=60
workload-author-sheet: ## Item 3.4: write the author's 30-row read sheet (gitignored); v2: N=60 rows, per department
	$(PY) experiments/scripts/build_workload.py --dataset $(DATASET_VERSION) author-sheet $(if $(FORCE),--force,) $(if $(N),--n $(N),)

workload-author-score: ## Item 3.4: score the marked read sheet into evidence/author-read.md (v2: read-60.md, never gated)
	$(PY) experiments/scripts/build_workload.py --dataset $(DATASET_VERSION) author-score $(if $(N),--n $(N),)

# After the three rounds: embed (nomic-embed-text through Ollama; check memory first, never Qwen),
# build (no model, deterministic: data/workload-v1*.json, gitignored, and the tracked
# data/workload-manifest.json), verify (re-hash and re-check; the gate's own split-file check).
#   make workload-embed && make workload-build && make workload-verify
workload-embed: ## Item 3.4: embed every workload query (nomic-embed-text; memory check first)
	$(PY) experiments/scripts/build_workload.py --dataset $(DATASET_VERSION) embed

workload-build: ## Item 3.4: build data/workload-v1*.json and data/workload-manifest.json (no model)
	$(PY) experiments/scripts/build_workload.py --dataset $(DATASET_VERSION) build

workload-verify: ## Item 3.4: re-hash and re-check the workload files against the manifest
	$(PY) experiments/scripts/build_workload.py --dataset $(DATASET_VERSION) verify

mu-hit: ## mu_hit probe shakedown against a LOCAL gateway (NOT a measurement)
	@command -v k6 >/dev/null || { echo "SKIPPED -- k6 not installed"; exit 0; }
	@lsof -ti tcp:8080 >/dev/null 2>&1 || { echo "FAIL -- no gateway on :8080 (make dev)"; exit 1; }
	@echo "  ┌─────────────────────────────────────────────────────────────┐"
	@echo "  │  SHAKEDOWN ONLY -- CO-HOSTED generator, numbers NOT citable. │"
	@echo "  │  Co-hosted is the supported regime (ADR-001): a recorded     │"
	@echo "  │  mu_hit is a LOWER BOUND, never a ceiling (item 7.2).        │"
	@echo "  │  See experiments/k6/README.md.                               │"
	@echo "  └─────────────────────────────────────────────────────────────┘"
	k6 run -e MODE=$${MODE:-tier1} -e RATE_RPS=$${RATE_RPS:-60} -e VUS=$${VUS:-20} \
	  -e DURATION=$${DURATION:-20s} -e PROBE_SIZE=$${PROBE_SIZE:-5} experiments/k6/mu_hit.js

# Item 1.6: what a co-hosted k6 costs the machine at the rates the sweep offers. EXPLORATORY: memory
# pressure is recorded, never gated, so the figure is indicative (ADR-001), not a measurement. Needs the
# stack up (`make dev`, ideally with RUN_ID and an absolute RESULTS_DIR outside the repo) and both models
# loadable. The output directory is required and is never overwritten.
#
#   make footprint OUT=docs/work/<task>/evidence/footprint            # 2,8,16,32 req/s x 3 reps, 60 s, + mixed row
#   make footprint OUT=... RATES=2,8 DURATION=15 REPS=1 MIXED=0       # a short shakedown (nothing from it is kept)
#   make footprint OUT=... RATES= MIXED=1                              # the mixed row alone
#
# IT DELETES CACHE KEYS. At the start of the run, and before every mixed repetition, it deletes `t1:` `t2:` and
# `lru:` keys from the Redis the SUT uses (never `corpus:`, and it ABORTS rather than delete the dependency
# region `dep:` `entry:`), because the mixed workload is seeded and a second repetition would otherwise find the
# whole workload already cached. Do not run it against a stack whose cache has been deliberately populated
# (item 6.3's static-cache arm). NO_FLUSH=1 skips the deletion and is refused together with MIXED.
# Exit status 4 means the run finished but some rows were EXCLUDED from the table: read 'Rows left out'.
RATES ?= 2,8,16,32
DURATION ?= 60
REPS ?= 3
MIXED ?= 1
footprint: ## Item 1.6: k6's CPU/RSS at the sweep's rates, co-hosted (EXPLORATORY; DELETES t1:/t2:/lru: cache keys). Needs `make dev`
	@command -v k6 >/dev/null || { echo "FAIL -- k6 not installed"; exit 1; }
	@test -n "$(OUT)" || { echo "FAIL -- OUT=<directory> is required (never overwritten)"; exit 1; }
	@echo "  ┌─────────────────────────────────────────────────────────────┐"
	@echo "  │  EXPLORATORY. Co-hosted generator, pressure recorded not     │"
	@echo "  │  gated: the figure is INDICATIVE (ADR-001), never citable.   │"
	@echo "  │  DELETES the t1:/t2:/lru: cache keys (never corpus:) first.  │"
	@echo "  └─────────────────────────────────────────────────────────────┘"
	$(PY) experiments/scripts/loadgen_footprint.py run --rates "$(RATES)" --duration $(DURATION) --reps $(REPS) \
	  $(if $(filter-out 0 no false,$(MIXED)),--mixed,) $(if $(NO_FLUSH),--no-flush,) --llm-blob $(LLM_BLOB) --out $(OUT)

# The admission self-check ("docs/1-System Docs/Admission Control/Admission Control.md" §12): 8 distinct and
# 5 identical questions at once, against a running gateway. citable: no. It loads both models: check the
# pressure level first, every time; it is recorded, not gated. Start the stack with the queue off, or the
# burst queues instead of shedding:
#   GEN_QUEUE_BUDGET=0 make dev        then, in a second shell:   make verify-admission
# With one permit: 1 x 200 and 7 x 503, and the 5 identical questions share one generation. Each run writes
# two cache entries, so run `make cache-reset` before a measured run (run rule 11).
verify-admission: ## Admission self-check: shed + coalescing on a running gateway (GEN_QUEUE_BUDGET=0 make dev first; NOT a measurement)
	@echo "  memory pressure level: $$(sysctl -n kern.memorystatus_vm_pressure_level) (1 = normal/green, 2 = warn, 4 = critical; recorded, not gated)"
	GATEWAY_URL=$${GATEWAY_URL:-http://localhost:8080} experiments/scripts/verify_admission.sh

ui: ## Build the demo UI bundle. Node is BUILD-time only.
	@command -v npm >/dev/null || { echo "SKIPPED -- npm not installed"; exit 0; }
	@echo "  Building to ui/dist. The gateway serves it; no dev server runs at demo time,"
	@echo "  so nothing competes with the model for the memory envelope."
	cd ui && npm install --no-audit --no-fund && npm run build
	@echo "  OK -- restart 'make dev' to pick it up, then open http://localhost:8080"

figures: ## Regenerate every figure from raw/ (raw is write-once); refuses a run whose raw/ is missing or changed
	PYTHONHASHSEED=0 $(PY) experiments/scripts/make_figures.py

# NOTE: uses grep, not rg. `rg` is a zsh alias here, not a binary on PATH, so under
# make's /bin/bash it silently vanished and every check reported "clean" — a vacuous
# pass, which is the exact failure mode this repo's verification discipline forbids.
DOCSRC := $(shell find docs -name '*.md' -not -path 'docs/archive/*') README.md CLAUDE.md

check: ## Documentation consistency sweep
	@echo "--- dropped scope appearing as a live commitment ---"
	@grep -n -E 'learned predictor|predictor-gated|semantic routing' $(DOCSRC) || echo "  clean"
	@echo "--- approximate index must always say never mid-study ---"
	@grep -n 'HNSW' $(DOCSRC) || echo "  clean"
	@echo "--- stale schedule references ---"
	@grep -n -E 'Sep 13|W5.W9|W10.W22|W9 report' $(DOCSRC) || echo "  clean"
	@echo "--- untracked files ---"
	@git status --short
