// Command gateway is the resource-governing HTTP gateway (Final_Proposal.md §6.1).
// It wires packages together and holds no logic of its own.
package main

import (
	"context"
	"errors"
	"fmt"
	"log"
	"net/http"
	"os"
	"os/signal"
	"path/filepath"
	"strconv"
	"strings"
	"syscall"
	"time"

	"github.com/hung/thesis/gateway/internal/admission"
	"github.com/hung/thesis/gateway/internal/cache"
	"github.com/hung/thesis/gateway/internal/catalog"
	"github.com/hung/thesis/gateway/internal/deps"
	"github.com/hung/thesis/gateway/internal/embed"
	"github.com/hung/thesis/gateway/internal/httpapi"
	"github.com/hung/thesis/gateway/internal/ragclient"
	"github.com/hung/thesis/gateway/internal/reuse"
	"github.com/hung/thesis/gateway/internal/telemetry"
	"github.com/redis/go-redis/v9"
)

func getenv(key, def string) string {
	if v := os.Getenv(key); v != "" {
		return v
	}
	return def
}

func getenvFloat(key string, def float64) float64 {
	if v := os.Getenv(key); v != "" {
		if f, err := strconv.ParseFloat(v, 64); err == nil {
			return f
		}
		log.Fatalf("gateway: %s=%q is not a number", key, v)
	}
	return def
}

// retiredEnv refuses a setting that no longer does anything. REUSE_TAU_HIGH was the similarity-only
// short-circuit, retired with the unfiltered cascade phase (interfaces.md v0.10, ADR-004). Setting
// it was the only way to make this gateway serve on similarity alone, so an operator who sets it
// expects a configuration-3 baseline; ignoring it would hand them a provenance run labelled as
// one. Non-empty rather than merely set: getenvFloat reads "" as unset, so an empty value never
// enabled the short-circuit.
func retiredEnv(getenv func(string) string) error {
	if getenv("REUSE_TAU_HIGH") != "" {
		return errors.New("REUSE_TAU_HIGH is retired (interfaces.md v0.10, ADR-004): the gateway no " +
			"longer serves on similarity alone through this variable. Unset it. Configuration 3, similarity " +
			"alone, is chosen with CONFIG_ID=3 (item 6.0, ADR-036)")
	}
	return nil
}

// gateFromEnv reads the support gate's switch (item 2.4, interfaces.md H v0.14): SUPPORT_GATE is "on" or
// "off", and unset means "on". It takes os.LookupEnv's shape and not getenv's on purpose: getenv reads
// an empty value as unset, so `make dev SUPPORT_GATE=` would quietly run the gate-on arm while the
// operator asked for something else. Set-but-empty, "ON", " off" and every other value are errors, and
// the caller stops the process, before it opens Redis or the evaluation log: a run id burned by a typo
// is the F-M pattern that configFromEnv closes for CONFIG_ID. Pure, on retiredEnv's pattern, so the
// rule is testable. On error the Gate returned is GateOn.
func gateFromEnv(lookup func(string) (string, bool)) (reuse.Gate, error) {
	v, set := lookup("SUPPORT_GATE")
	if !set {
		return reuse.GateOn, nil
	}
	g, err := reuse.ParseGate(v)
	if err != nil {
		return reuse.GateOn, fmt.Errorf("SUPPORT_GATE=%q is not \"on\" or \"off\" (unset means \"on\"): "+
			"the support gate's arm is chosen for the whole run, so a value that is almost right stops the gateway", v)
	}
	return g, nil
}

// bandFromEnv reads the MIXED lane's band (item 4.5, interfaces.md H v0.16, ADR-016) from LANE_SIGMA and
// LANE_SIGMA_HI, in os.LookupEnv's shape as gateFromEnv does, and for the same reason: getenvFloat reads
// an empty value as unset and runs the default, so `LANE_SIGMA_HI=0,60` would quietly run the off arm
// under a run id meant for the on arm. Unset LANE_SIGMA is reuse.PinnedLo; unset LANE_SIGMA_HI equals
// LANE_SIGMA. Set-but-empty, unparseable (spaces included) and unpinned values are errors that name both
// values and ADR-016, and the caller stops the process before it opens Redis or the evaluation log. The
// band must be one of the two ADR-016 pins, [0.20, 0.20) (off, the default) or [0.20, 0.60) (on). Pure,
// on gateFromEnv's pattern, so the rule is testable. On error the band returned is the closed one.
func bandFromEnv(lookup func(string) (string, bool)) (reuse.LaneBand, error) {
	closed := reuse.LaneBand{Lo: reuse.PinnedLo, Hi: reuse.PinnedLo}
	loRaw, loSet := lookup("LANE_SIGMA")
	hiRaw, hiSet := lookup("LANE_SIGMA_HI")
	show := func(v string, set bool) string {
		if !set {
			return "unset"
		}
		return strconv.Quote(v)
	}
	refuse := func(why string) (reuse.LaneBand, error) {
		return closed, fmt.Errorf("LANE_SIGMA=%s LANE_SIGMA_HI=%s %s: ADR-016 pins two bands, "+
			"[%.2f, %.2f) (MIXED off, the default) and [%.2f, %.2f) (MIXED on, LANE_SIGMA_HI=%.2f). "+
			"The arm is chosen for the whole run, so a value that is almost right stops the gateway",
			show(loRaw, loSet), show(hiRaw, hiSet), why,
			reuse.PinnedLo, reuse.PinnedLo, reuse.PinnedLo, reuse.PinnedHiOn, reuse.PinnedHiOn)
	}

	lo := reuse.PinnedLo
	if loSet {
		v, err := strconv.ParseFloat(loRaw, 64)
		if err != nil {
			return refuse("has a LANE_SIGMA that is not a number")
		}
		lo = v
	}
	hi := lo
	if hiSet {
		v, err := strconv.ParseFloat(hiRaw, 64)
		if err != nil {
			return refuse("has a LANE_SIGMA_HI that is not a number")
		}
		hi = v
	}
	band := reuse.LaneBand{Lo: lo, Hi: hi}
	if !band.Pinned() {
		return refuse("is not a pinned band")
	}
	return band, nil
}

// epochFromEnv opens the dataset epoch file named by DATASET_EPOCH_FILE (item 4.2, interfaces.md §E,
// ADR-008), in os.LookupEnv's shape as gateFromEnv and bandFromEnv are. Unset and set-but-empty are
// both errors, and so is everything deps.OpenEpochFile refuses: a relative path, a missing file, a
// value that is not an integer, a value below 1. Without a readable epoch the write-back guard could
// only fail closed on every request, or never fire, and neither is a run to start. The caller stops
// the process before it opens Redis, the RAG connection or the evaluation log. Pure apart from the
// file read, on bandFromEnv's pattern, so the rule is testable. On error the file returned is nil.
func epochFromEnv(lookup func(string) (string, bool)) (*deps.EpochFile, uint64, error) {
	v, set := lookup("DATASET_EPOCH_FILE")
	if !set || v == "" {
		return nil, 0, errors.New("DATASET_EPOCH_FILE is not set (or is empty): the gateway needs the dataset " +
			"epoch file that rag.server also reads (ADR-008). `make epoch-advance` creates it")
	}
	f, n, err := deps.OpenEpochFile(v)
	if err != nil {
		return nil, 0, fmt.Errorf("DATASET_EPOCH_FILE=%q: %w", v, err)
	}
	return f, n, nil
}

// mutationFromEnv reads the run's mutation arm (interfaces.md §H: `mutation` is off|on, v0.25), in
// os.LookupEnv's shape as gateFromEnv is and for the same reason: getenv reads an empty value as unset, so
// `MUTATION=` would quietly label a run "off". Unset means "off". Set-but-empty, "ON", " on" and every other
// value are errors, and the caller stops the process before it opens Redis or the evaluation log: a run is
// identified by (config_id, mutation), so a misspelt value names the wrong run, and invariant I13 reads it.
// Pure, on gateFromEnv's pattern, so the rule is testable. On error the value returned is "off".
func mutationFromEnv(lookup func(string) (string, bool)) (string, error) {
	v, set := lookup("MUTATION")
	if !set {
		return "off", nil
	}
	if v != "off" && v != "on" {
		return "off", fmt.Errorf("MUTATION=%q is not \"on\" or \"off\" (unset means \"off\"): a run is "+
			"identified by (config_id, mutation), so a value that is almost right stops the gateway", v)
	}
	return v, nil
}

// configFromEnv reads CONFIG_ID (item 6.0, ADR-019, ADR-033, ADR-034, ADR-036): the configuration that chooses the
// served path and labels every record. The value is exactly one of 1, 2, 3, 3p, 4, 5, and "3p" is
// configuration 3' (the nearest entry of the same product): it gives id 3 and productBaseline true. It takes
// os.LookupEnv's shape as gateFromEnv does, so set-but-empty, "0", "6", "3P", "3'" and " 3" are errors.
//
// Unset means 5, the full system, but only when RUN_ID is unset or empty too: that is a functional run, as
// `make dev` is. With RUN_ID set the gateway stops, because a measured run labelled 5 whatever was meant
// would be a plausible wrong number. Every error names the variable and the value, and the caller stops the
// process before it opens Redis, the RAG connection or the evaluation log. Pure, so the rule is testable. On
// error the id returned is 0.
func configFromEnv(lookup func(string) (string, bool)) (id int, productBaseline bool, err error) {
	v, set := lookup("CONFIG_ID")
	if !set {
		if run, _ := lookup("RUN_ID"); run != "" {
			return 0, false, fmt.Errorf("CONFIG_ID is unset while RUN_ID=%q is set: a measured run must name its "+
				"configuration (1, 2, 3, 3p, 4 or 5), because unset would label it 5 whatever was meant", run)
		}
		return 5, false, nil
	}
	switch v {
	case "1", "2", "3", "4", "5":
		n, _ := strconv.Atoi(v)
		return n, false, nil
	case "3p":
		return 3, true, nil
	}
	return 0, false, fmt.Errorf("CONFIG_ID=%q is not one of 1, 2, 3, 3p, 4, 5 (unset means 5, and only without "+
		"RUN_ID): the configuration is chosen for the whole run, so a value that is almost right stops the gateway", v)
}

// checkConfigArms applies the arm rules of configuration id (design.md section 3.3) and returns the support
// gate the handler is given. Configurations 1, 2, 3 and 3' (id 1 to 3) have no support gate, no MIXED lane
// and no scope arm: SUPPORT_GATE must be unset or "off", the band must be the closed one and SCOPE_ARM must be
// off, so a record says support_gate "off" and mixed_lane "off" because the gate did not run and no composite
// key was used. They get GateOff. Configurations 4 and 5 keep the arm as parsed, plus invariant I12 at start:
// the gate off needs MIXED off. band and scopeOn are what bandFromEnv and scopeFromEnv returned. Pure, on
// gateFromEnv's pattern. Every error names the variable and its value. On error the gate returned is GateOn.
func checkConfigArms(id int, lookup func(string) (string, bool), band reuse.LaneBand, scopeOn bool) (reuse.Gate, error) {
	gate, err := gateFromEnv(lookup)
	if err != nil {
		return reuse.GateOn, err
	}
	mixedOn := band.Arm() == "on"
	if id >= 1 && id <= 3 {
		if raw, set := lookup("SUPPORT_GATE"); set && gate != reuse.GateOff {
			return reuse.GateOn, fmt.Errorf("SUPPORT_GATE=%q with CONFIG_ID %d: configurations 1 to 3 have no support "+
				"gate, so SUPPORT_GATE must be unset or \"off\"", raw, id)
		}
		if mixedOn {
			hi, _ := lookup("LANE_SIGMA_HI")
			return reuse.GateOn, fmt.Errorf("LANE_SIGMA_HI=%q with CONFIG_ID %d: configurations 1 to 3 have no MIXED "+
				"lane, so the band must be the closed one (unset LANE_SIGMA_HI)", hi, id)
		}
		if scopeOn {
			raw, _ := lookup("SCOPE_ARM")
			return reuse.GateOn, fmt.Errorf("SCOPE_ARM=%q with CONFIG_ID %d: configurations 1 to 3 have no scope arm, "+
				"so SCOPE_ARM must be off", raw, id)
		}
		return reuse.GateOff, nil
	}
	if gate == reuse.GateOff && mixedOn {
		raw, _ := lookup("SUPPORT_GATE")
		hi, _ := lookup("LANE_SIGMA_HI")
		return reuse.GateOn, fmt.Errorf("SUPPORT_GATE=%q with LANE_SIGMA_HI=%q: the support gate off needs the "+
			"MIXED lane off (interfaces.md invariant I12), so the run would name an arm no ADR defines", raw, hi)
	}
	return gate, nil
}

// writesFromEnv reads CACHE_WRITES (item 6.0, ADR-034, ADR-036): "on" or "off", unset meaning "on", in
// os.LookupEnv's shape. "off" is the static-cache arm: the run reads the cache and writes nothing to it.
// Configuration 1 never writes, so it always returns writesOff true, and CACHE_WRITES=on with it is an error.
// Set-but-empty, "OFF" and every other value are errors that name the variable and the value. Pure, on
// gateFromEnv's pattern. On error writesOff is false.
func writesFromEnv(lookup func(string) (string, bool), id int) (writesOff bool, err error) {
	v, set := lookup("CACHE_WRITES")
	if set && v != "on" && v != "off" {
		return false, fmt.Errorf("CACHE_WRITES=%q is not \"on\" or \"off\" (unset means \"on\"): the arm is chosen "+
			"for the whole run, so a value that is almost right stops the gateway", v)
	}
	if id == 1 {
		if set && v == "on" {
			return false, fmt.Errorf("CACHE_WRITES=%q with CONFIG_ID 1: configuration 1 has no cache and never "+
				"writes to it (unset CACHE_WRITES, or set \"off\")", v)
		}
		return true, nil
	}
	return set && v == "off", nil
}

// sicFromEnv reads the SIC arm (item 7.0a, ADR-040): SIC is "on" or "off" in os.LookupEnv's shape, unset
// meaning "off". Set-but-empty, "ON", "1" and every other value are errors that name the variable and the
// value. "on" needs configuration 5 (CONFIG_ID), cache writes on (writesOff false) and the scope arm off
// (scopeOn false), and each refusal names the variable that is wrong: a SIC wait reuses what a leader wrote,
// so it means nothing without writes, and only configuration 5 has the epoch source it compares. The sweep
// runs configurations 1 to 4, so a stray SIC=on stops it here instead of changing a cell. Pure, on
// writesFromEnv's pattern. On error on is false.
func sicFromEnv(lookup func(string) (string, bool), id int, writesOff, scopeOn bool) (on bool, err error) {
	v, set := lookup("SIC")
	if !set {
		return false, nil
	}
	if v != "on" && v != "off" {
		return false, fmt.Errorf("SIC=%q is not \"on\" or \"off\" (unset means \"off\"): the arm is chosen for the "+
			"whole run, so a value that is almost right stops the gateway", v)
	}
	if v == "off" {
		return false, nil
	}
	if id != 5 {
		return false, fmt.Errorf("SIC=on needs CONFIG_ID=5, and CONFIG_ID is %d: only configuration 5 has the epoch "+
			"source a waiting request compares (unset SIC, or set CONFIG_ID=5)", id)
	}
	if writesOff {
		return false, errors.New("SIC=on needs cache writes on, and CACHE_WRITES is \"off\": a waiting request reuses " +
			"what the leader wrote (unset CACHE_WRITES, or unset SIC)")
	}
	if scopeOn {
		return false, errors.New("SIC=on needs the scope arm off, and SCOPE_ARM is \"on\": the two have not been " +
			"combined (set SCOPE_ARM=off, or unset SIC)")
	}
	return true, nil
}

// limitsFromEnv reads the time limits (item 7.0a, ADR-040): TIME_LIMITS is "on", "off" or unset, in
// os.LookupEnv's shape. Unset means "on" when RUN_ID is unset or empty (the demo) and "off" otherwise (a
// measured run), because a slow call there costs only time while a limit would void the run. "off" sets
// Embed, Retrieve and Answer to zero (no limit) and keeps SICWait: the SIC wait does not depend on this
// switch. Anything else, the empty string included, is an error that names the variable. Pure.
func limitsFromEnv(lookup func(string) (string, bool)) (httpapi.Limits, error) {
	v, set := lookup("TIME_LIMITS")
	if set && v != "on" && v != "off" {
		return httpapi.Limits{}, fmt.Errorf("TIME_LIMITS=%q is not \"on\" or \"off\" (unset means \"on\" without RUN_ID "+
			"and \"off\" with it): the switch is chosen for the whole run, so a value that is almost right stops "+
			"the gateway", v)
	}
	if !set {
		runID, _ := lookup("RUN_ID")
		v = "on"
		if runID != "" {
			v = "off"
		}
	}
	limits := httpapi.DefaultLimits
	if v == "off" {
		limits.Embed, limits.Retrieve, limits.Answer = 0, 0, 0
	}
	return limits, nil
}

// scopeArmDefault is the scope arm when SCOPE_ARM is unset. It is "off" until the adoption rule of the
// item 6.0a trial (design.md section 1) says otherwise, and the decision is an ADR (ADR-031).
const scopeArmDefault = "off"

// scopeFromEnv reads the scope arm (item 6.0a, ADR-030): SCOPE_ARM is "on" or "off", unset means
// scopeArmDefault, and with the arm on REUSE_TAU_P (the shared candidate's threshold, calibrated by
// `make scope-calibrate`) is required. It takes os.LookupEnv's shape as gateFromEnv and mutationFromEnv
// do, and for the same reason: set-but-empty, "ON", " on" and every other value stop the process before
// it opens Redis or the evaluation log, because the arm is chosen for the whole run and a record's
// scope_arm names it. With the arm on, REUSE_TAU_P must be a number in (0, 1]. With the arm off it is not
// read: tau_p is 0, and a shared candidate then can never pass (reuse.DecideLane). Pure, so the rule is
// testable. On error the values returned are off and 0.
func scopeFromEnv(lookup func(string) (string, bool)) (on bool, tauP float64, err error) {
	arm := scopeArmDefault
	if v, set := lookup("SCOPE_ARM"); set {
		arm = v
	}
	if arm != "off" && arm != "on" {
		return false, 0, fmt.Errorf("SCOPE_ARM=%q is not \"on\" or \"off\" (unset means %q): the scope arm is "+
			"chosen for the whole run, so a value that is almost right stops the gateway", arm, scopeArmDefault)
	}
	if arm == "off" {
		return false, 0, nil
	}
	raw, set := lookup("REUSE_TAU_P")
	if !set || raw == "" {
		return false, 0, errors.New("SCOPE_ARM=on needs REUSE_TAU_P (the shared candidate's similarity threshold, " +
			"printed by `make scope-calibrate`): without it a shared candidate could never pass")
	}
	f, perr := strconv.ParseFloat(raw, 64)
	if perr != nil || !(f > 0 && f <= 1) {
		return false, 0, fmt.Errorf("REUSE_TAU_P=%q is not a number in (0, 1]", raw)
	}
	return true, f, nil
}

// checkDocMeta refuses a metadata set the scope arm cannot run on: no `product-*` document at all (the
// metadata was never written: run `make docmeta`), or a product with no title vector. With either, the
// projection is impossible and a request would silently fall back to product scope, so the arm would
// measure nothing under its own label.
func checkDocMeta(meta map[string]cache.DocMeta) error {
	products := 0
	for id, m := range meta {
		if !strings.HasPrefix(id, "product-") {
			continue
		}
		products++
		if len(m.TitleVec) == 0 {
			return fmt.Errorf("docmeta:%s has no title_vec: run `make docmeta`", id)
		}
	}
	if products == 0 {
		return errors.New("no docmeta:product-* hash in Redis: run `make docmeta` before starting with SCOPE_ARM=on")
	}
	return nil
}

// reuseDocMeta converts the cache package's metadata to reuse's. The two types have the same fields and
// are kept apart so that reuse/ imports nothing from this repository.
func reuseDocMeta(in map[string]cache.DocMeta) map[string]reuse.DocMeta {
	out := make(map[string]reuse.DocMeta, len(in))
	for id, m := range in {
		out[id] = reuse.DocMeta{Category: m.Category, TitleVec: m.TitleVec, BoundWords: m.BoundWords}
	}
	return out
}

// runCounts is everything that can make a finished run inadmissible. A struct rather than
// positional arguments, so two int64 counts cannot be passed in the wrong order.
type runCounts struct {
	Dropped        int64 // records lost to a full buffer
	WriteErrors    int64 // record lines that failed to encode
	GuardRefusals  int64 // records whose answer text did not hash to their answer_sha256
	AnswersMissing int   // hashes a record names that have no file in raw/answers/
	CloseErr       error // the evaluation log did not close cleanly

	// Tier2SearchFailures counts records marked tier2_search_failed: a Tier-2 search returned an error
	// and the request degraded to a MISS that looks like a colder cache (interfaces.md §H rule 12).
	Tier2SearchFailures int64

	// TimeLimits counts records marked with a time limit that ran out: an embedding, a retrieval or an
	// answer (interfaces.md §H rule 13). The request went on as a normal miss and looks like one.
	TimeLimits int64
}

// finishRun closes the evaluation log and then decides whether the run is admissible. Both in one
// function so the ORDER is testable: Close drains the buffer, and read before it, the counters
// under-count (records still queued are not yet missing, refused or failed) and an INCOMPLETE run
// reads as complete. A nil log, as `make dev` runs with, is complete.
func finishRun(l *telemetry.Logger) (closeErr, verdict error) {
	closeErr = l.Close()
	verdict = incomplete(runCounts{
		Dropped:        l.Dropped(),
		WriteErrors:    l.WriteErrors(),
		GuardRefusals:  l.GuardRefusals(),
		AnswersMissing: l.AnswersMissing(),
		CloseErr:       closeErr,

		Tier2SearchFailures: l.Tier2SearchFailures(),
		TimeLimits:          l.TimeLimitRecords(),
	})
	return closeErr, verdict
}

// incomplete says why a finished run cannot be admitted, or returns nil (interfaces.md v0.11, §H
// "The answer store", rule 6; ADR-005). Pure, on retiredEnv's pattern, so the rule is testable: a
// log.Fatalf in main() is not, and the Dropped branch it replaces had never been run by any test.
// A guard refusal voids the run because it means a call site skipped SetAnswer, a defect, and a
// later successful retry of the same hash would otherwise mask it.
func incomplete(c runCounts) error {
	var why []string
	if c.Dropped > 0 {
		why = append(why, fmt.Sprintf("%d evaluation record(s) were dropped", c.Dropped))
	}
	if c.WriteErrors > 0 {
		why = append(why, fmt.Sprintf("%d record line(s) failed to write", c.WriteErrors))
	}
	if c.AnswersMissing > 0 {
		why = append(why, fmt.Sprintf("%d answer(s) named by a record have no file in raw/answers/", c.AnswersMissing))
	}
	if c.GuardRefusals > 0 {
		why = append(why, fmt.Sprintf("%d record(s) carried an answer_sha256 that its text does not hash to (a call site skipped SetAnswer)", c.GuardRefusals))
	}
	if c.Tier2SearchFailures > 0 {
		why = append(why, fmt.Sprintf("%d request(s) hit a Tier-2 search error (interfaces.md §H rule 12)", c.Tier2SearchFailures))
	}
	if c.TimeLimits > 0 {
		why = append(why, fmt.Sprintf("%d request(s) ran into a time limit (interfaces.md §H rule 13)", c.TimeLimits))
	}
	if c.CloseErr != nil {
		why = append(why, fmt.Sprintf("the evaluation log did not close cleanly: %v", c.CloseErr))
	}
	if len(why) == 0 {
		return nil
	}
	return errors.New(strings.Join(why, "; "))
}

// runEndedLine starts the gateway's last line when a run ended with nothing lost. run_manifest.py
// reads it for rule 6 (interfaces.md §I), and a pytest checks that the text it looks for is printed
// here, so renaming the line fails a test instead of voiding every later run (design.md §4 of
// docs/work/2026-11-13-tier2-scope-by-evidence: `29da622` renamed the old shutdown line and rule 6
// stopped holding).
const runEndedLine = "gateway: run ended cleanly"

// runEnd is how the process ended. A struct, like runCounts, so two errors cannot be passed in the
// wrong order.
type runEnd struct {
	ServeErr    error // what ListenAndServe returned: http.ErrServerClosed after a Shutdown
	ShutdownErr error // srv.Shutdown: not nil when requests were still in flight at shutdownGrace
	DepCloseErr error // depMap.Close

	DepDropped, DepRegisterErrors, DepPurgeErrors int64

	CloseErr error // the evaluation log's Close
	Verdict  error // finishRun's verdict
}

// clean says whether nothing was lost: the server stopped because Shutdown was called, every request
// in flight finished within the grace, the dependency map closed with nothing dropped or failed, and
// the evaluation log closed complete. Only then does main print runEndedLine, as its last line. The
// shutdown line itself is printed when shutdown STARTS, so it cannot show this: a second Ctrl-C kills
// the process after it, losing buffered records with no INCOMPLETE line.
func (e runEnd) clean() bool {
	return errors.Is(e.ServeErr, http.ErrServerClosed) &&
		e.ShutdownErr == nil && e.DepCloseErr == nil &&
		e.DepDropped == 0 && e.DepRegisterErrors == 0 && e.DepPurgeErrors == 0 &&
		e.CloseErr == nil && e.Verdict == nil
}

// shutdownGrace is how long a shutdown waits for in-flight requests. At one permit plus the default
// queue budget of 2 (ADR-003), up to three generations can be in line, and no token cap bounds one,
// so 60 s is a choice, not a bound. A second Ctrl-C forces the exit.
const shutdownGrace = 60 * time.Second

func getenvInt(key string, def int) int {
	if v := os.Getenv(key); v != "" {
		if n, err := strconv.Atoi(v); err == nil {
			return n
		}
		log.Fatalf("gateway: %s=%q is not an integer", key, v)
	}
	return def
}

// spaHandler serves the built single-page app: real files where they exist, index.html
// everywhere else. The fallback is what lets the client-side router own /p/{doc_id} -- without
// it, opening a product page directly (or reloading one, which the demo does constantly when
// driving several tabs) would 404 on a path the server has never heard of.
func spaHandler(dir string) http.Handler {
	files := http.FileServer(http.Dir(dir))
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		clean := filepath.Clean(r.URL.Path)
		if clean != "/" {
			if _, err := os.Stat(filepath.Join(dir, clean)); err == nil {
				files.ServeHTTP(w, r)
				return
			}
		}
		http.ServeFile(w, r, filepath.Join(dir, "index.html"))
	})
}

func main() {
	if err := retiredEnv(os.Getenv); err != nil {
		log.Fatalf("gateway: %v", err)
	}
	// Right after retiredEnv and before ANYTHING with a side effect (Redis, the RAG connection,
	// telemetry.Open): a bad SUPPORT_GATE must not leave a run directory behind.
	supportGate, err := gateFromEnv(os.LookupEnv)
	if err != nil {
		log.Fatalf("gateway: %v", err)
	}
	// The MIXED lane's band is read the same way and for the same reason (item 4.5, ADR-016): a band
	// that is not one of the two pinned ones, or a typo that would fall back to the default, must stop
	// the process before it opens Redis or leaves a run directory behind.
	band, err := bandFromEnv(os.LookupEnv)
	if err != nil {
		log.Fatalf("gateway: %v", err)
	}
	// The dataset epoch file, for the same reason and in the same place (item 4.2, ADR-008): no epoch,
	// no start. The path is logged so a run can show that the gateway and rag.server read ONE file.
	epochFile, epochNow, err := epochFromEnv(os.LookupEnv)
	if err != nil {
		log.Fatalf("gateway: %v", err)
	}
	log.Printf("gateway: dataset_epoch_file=%s epoch=%d (ADR-008)", epochFile.Path(), epochNow)
	// The mutation arm, for the same reason and in the same place (interfaces.md v0.25): a misspelt
	// MUTATION would label the run wrongly with no error, and a run is named by (config_id, mutation).
	mutation, err := mutationFromEnv(os.LookupEnv)
	if err != nil {
		log.Fatalf("gateway: %v", err)
	}

	// The scope arm, for the same reason and in the same place (item 6.0a, ADR-030): a misspelt SCOPE_ARM
	// or a missing REUSE_TAU_P must not leave a run directory behind, and a record's scope_arm names the arm.
	scopeOn, tauP, err := scopeFromEnv(os.LookupEnv)
	if err != nil {
		log.Fatalf("gateway: %v", err)
	}

	// The configuration (item 6.0, ADR-036): CONFIG_ID chooses the served path and labels every record, so
	// an unknown value, an unset one under RUN_ID, or an arm setting the configuration cannot have stops
	// the process here, before it opens Redis or leaves a run directory behind. The gate returned is the
	// one the handler is given: GateOff for configurations 1 to 3, as parsed for 4 and 5.
	configID, productBaseline, err := configFromEnv(os.LookupEnv)
	if err != nil {
		log.Fatalf("gateway: %v", err)
	}
	supportGate, err = checkConfigArms(configID, os.LookupEnv, band, scopeOn)
	if err != nil {
		log.Fatalf("gateway: %v", err)
	}
	writesOff, err := writesFromEnv(os.LookupEnv, configID)
	if err != nil {
		log.Fatalf("gateway: %v", err)
	}
	// SIC and the time limits (item 7.0a, ADR-040), for the same reason and in the same place: a SIC=on in a
	// sweep cell, or a misspelt TIME_LIMITS, must stop the process before it opens Redis or leaves a run
	// directory behind.
	sicOn, err := sicFromEnv(os.LookupEnv, configID, writesOff, scopeOn)
	if err != nil {
		log.Fatalf("gateway: %v", err)
	}
	timeLimits, err := limitsFromEnv(os.LookupEnv)
	if err != nil {
		log.Fatalf("gateway: %v", err)
	}

	redisAddr := getenv("REDIS_URL", "localhost:6379")
	ollamaURL := getenv("OLLAMA_BASE_URL", "http://localhost:11434")
	ragGRPCAddr := getenv("RAG_GRPC_ADDR", "localhost:50051")
	httpAddr := getenv("HTTP_ADDR", ":8080")

	rdb := redis.NewClient(&redis.Options{Addr: redisAddr})

	rag, err := ragclient.New(ragGRPCAddr)
	if err != nil {
		log.Fatalf("gateway: connecting to RAG service at %s: %v", ragGRPCAddr, err)
	}
	defer rag.Close()

	store := cache.NewStore(rdb, embed.Dim)

	// Idempotent: creates idx:cache on first run, no-ops afterwards. Done at startup rather than
	// lazily so a schema problem surfaces here, not on the first user request. It returns only when
	// the index is COMPLETE (FT.INFO: indexing 0, percent_indexed 1), because FT.CREATE indexes the
	// existing t2:* hashes in the background and a search during that scan misses silently; a scan
	// that does not finish in 10 s is an error here, and the gateway does not serve
	// (docs/work/2026-10-29-redis-index-lifecycle/design.md section 1, problem 3).
	if err := store.EnsureCacheIndex(context.Background()); err != nil {
		log.Fatalf("gateway: creating %s: %v", cache.CacheIndexName, err)
	}
	// An idx:cache made before item 6.0 has no product_id field, and EnsureCacheIndex cannot add one: it
	// would answer every configuration-3' search with nothing and no error. Stop here, with the fix in the
	// message (done condition 7).
	if err := store.CheckCacheIndex(context.Background()); err != nil {
		log.Fatalf("gateway: %v", err)
	}

	// The scope arm reads the document metadata once, here, and never on the hit path. With the arm on a
	// product without a title vector stops the start; with it off nothing is read.
	var docMeta map[string]reuse.DocMeta
	if scopeOn {
		loaded, err := store.LoadDocMeta(context.Background())
		if err != nil {
			log.Fatalf("gateway: loading document metadata: %v", err)
		}
		if err := checkDocMeta(loaded); err != nil {
			log.Fatalf("gateway: document metadata: %v", err)
		}
		docMeta = reuseDocMeta(loaded)
		log.Printf("gateway: document metadata: %d documents loaded for the scope arm", len(docMeta))
	}

	// C2: the dependency map. One writer goroutine owns dep:* and entry:*; *cache.Store is its Purger
	// (deps/ imports no internal package). 1024 queued messages is far above one write-back at a time
	// (ADR-003); a full queue makes Register wait, never drop. Closed at shutdown, below.
	depMap := deps.New(rdb, store, 1024)
	// The writer's late check reads the same epoch file as the write-back guard (interfaces.md §E): it
	// closes the gap between that guard and the registration. Without a source the gap stays open and
	// nothing shows it (TestMainWiresEpoch reads this file for it).
	depMap.SetEpochSource(epochFile)

	// nomic-embed-text, 768-dim -- frozen, and must match the dim idx:cache declares.
	embedder := embed.New(ollamaURL, embed.Model)

	// tau and theta are DEMO VALUES, not frozen. Read from env so "what about tau = 0.86?" is a
	// five-second restart rather than an argument. Both are swept for anything reported
	// (proposal 9.4, rules.md #10).
	thresholds := reuse.Thresholds{
		Tau:   getenvFloat("REUSE_TAU", 0.85),
		Theta: getenvFloat("REUSE_THETA", 0.60),
		// TauP is calibrated, not swept, and read only with the scope arm on (scopeFromEnv).
		TauP: tauP,
	}
	// The lane band is the two-lane experiment's selector. It is NOT a demo value and not swept: ADR-016
	// pins two bands and the MIXED lane is an on/off arm, read and checked by bandFromEnv above. The
	// default LANE_SIGMA = 0.20 sits in the gap measured on dev-v0 2026-09-06: spec questions scored 0.00
	// and policy questions 0.40-0.80, nothing in between.
	//
	// LANE_SIGMA_HI defaults to LANE_SIGMA, which COLLAPSES the band and turns the MIXED lane off -- the
	// original two-lane rule, bit for bit. That default is deliberate: turning the lane on is a RULE
	// CHANGE, so it must be asked for (LANE_SIGMA_HI=0.60) and every record names the arm in mixed_lane.
	// Stratum D is "impossible in dev-v0" per data-card.md 2 -- it needs the product<->policy join key of
	// the v1 corpus model requirement 1 -- so the arm's effect is read on v1, not on this corpus.
	//
	// [0.20, 0.60) is the MEASURED band, not a guess: on dev-v0 2026-09-06, policy_frac was 0.00 for all
	// 10 spec questions, 0.20-0.40 for 5 of 6 mixed ones and 0.60-0.80 for all 10 policy ones. An earlier
	// comment here claimed dev-v0 "cannot calibrate the band"; that was reasoning ahead of measurement
	// and it was WRONG -- MIXED and POLICY separate cleanly. The real boundary problem is at Lo: the
	// sixth mixed question retrieved zero policy chunks and so classifies SPEC, with its policy half
	// ungrounded. See approvals.md.
	log.Printf("gateway: tau=%.3f theta=%.2f dim=%d index=%s  (all DEMO values, swept later)",
		thresholds.Tau, thresholds.Theta, embed.Dim, cache.CacheIndexName)
	// scope_arm and tau_p sit on this line, next to mixed_lane, because run_manifest.py reads the arm from
	// it and compares it with the records' scope_arm (ADR-010). tau_p is n/a with the arm off.
	tauPText := "n/a"
	if scopeOn {
		tauPText = fmt.Sprintf("%.4f", tauP)
	}
	scopeArm := "off"
	if scopeOn {
		scopeArm = "on"
	}
	log.Printf("gateway: lane_band=[%.2f,%.2f) mixed_lane=%s scope_arm=%s tau_p=%s (pinned, ADR-016; "+
		"scope arm: ADR-030)", band.Lo, band.Hi, band.Arm(), scopeArm, tauPText)

	// Admission control. The permit count is the frozen generation slot count (ADR-003): the slots
	// the model runner ACTUALLY serves, which `make env-check` verifies against the live runner.
	// Ollama 0.33.2 serves the qwen35 architecture at one slot whatever is requested (finding F1),
	// so the frozen value is 1. It arrives as OLLAMA_NUM_PARALLEL, exported by the Makefile's
	// envelope block, and the fallback matches it for a gateway launched outside make.
	//
	// The permits must equal the served slots: any surplus queues INSIDE Ollama, where this
	// gateway can neither see nor shed it, and every shed rate would then describe Ollama's queue.
	//
	// The variable is shared with Ollama's own, so a shell opened while launchd still exported the
	// old 4 hands a gateway started outside make 4 permits with no error. That is F1 again, from
	// the gateway's side. It is said loudly here rather than refused, because a demo may set a
	// different pool on purpose; a measured run asserts permits == ENVELOPE np instead (P1).
	const frozenSlots = 1 // ADR-003; must match the Makefile's OLLAMA_NUM_PARALLEL
	permits := getenvInt("OLLAMA_NUM_PARALLEL", frozenSlots)
	if permits != frozenSlots {
		log.Printf("gateway: WARNING admission permits=%d but the model server serves %d slot(s) "+
			"(ADR-003). Surplus permits queue invisibly inside Ollama, so no shed rate from this "+
			"run describes the frozen gateway. OLLAMA_NUM_PARALLEL=%d came from the environment; "+
			"launch through make, or unset it.", permits, frozenSlots, permits)
	}
	// Queue budget: how many callers may WAIT rather than be shed. Zero means shed immediately
	// once the permits are gone. At one slot this choice sets the S2 shed rate directly, so it is
	// a pre-registered parameter of item 7.5, recorded per run, and no shed rate is read at this
	// default (ADR-003). The default 2 x permits allows about two service times of waiting.
	queueBudget := getenvInt("GEN_QUEUE_BUDGET", 2*permits)
	pool := admission.New(permits, queueBudget)
	log.Printf("gateway: admission permits=%d queue_budget=%d  (permits = the frozen served slot count,\n"+
		"         ADR-003; must equal np in the ENVELOPE line `make env-check` prints)",
		permits, queueBudget)

	// Bounded cache. the capacity ratio fixes capacity at round(0.25 * K) ENTRIES, where K is the frozen
	// workload's distinct-query count -- so the absolute number is not knowable until the corpus
	// is frozen, and 0 (unbounded) is the honest default until then. It is logged either way:
	// an unbounded run is a valid thing to measure and never a thing to measure by accident,
	// because every hit rate it produces is an upper bound no deployment reaches.
	capacity := getenvInt("CACHE_CAPACITY", 0)
	capacityNote := "UNBOUNDED -- hit rates are an upper bound; set CACHE_CAPACITY=round(0.25*K) once K is frozen"
	if capacity > 0 {
		capacityNote = "entries, LRU, enforced by the gateway (see cache/capacity.go)"
	}
	log.Printf("gateway: cache_capacity=%d  %s", capacity, capacityNote)

	// Per-request evaluation log (interfaces.md H). RUN_ID empty disables it, which is
	// what `make dev` runs with: a functional run must not leave a file that looks like a
	// measurement. raw/ is write-once, so a reused RUN_ID refuses to start rather than appending
	// to a finished run.
	evalLog, err := telemetry.Open(getenv("RESULTS_DIR", "experiments/results"), getenv("RUN_ID", ""))
	if err != nil {
		log.Fatalf("gateway: opening evaluation log: %v", err)
	}
	if evalLog == nil {
		log.Printf("gateway: evaluation log DISABLED (RUN_ID unset) -- functional run, produces no measurement")
	} else {
		log.Printf("gateway: evaluation log -> %s/%s/raw/requests.jsonl, answer text -> raw/answers/",
			getenv("RESULTS_DIR", "experiments/results"), getenv("RUN_ID", ""))
	}

	handler := httpapi.NewHandler(store, rag, embedder, thresholds, band, pool)
	handler.Catalog = catalog.New(rdb)
	handler.Capacity = capacity
	handler.Eval = evalLog
	handler.RunID = getenv("RUN_ID", "")
	// ONE place fills the label and chooses the path: configFromEnv's result (item 6.0). Nothing else in this
	// file sets ConfigID, and config_wiring_test.go reads the file for it.
	handler.ConfigID = configID
	handler.ProductBaseline = productBaseline
	handler.WritesOff = writesOff
	// SIC and the limits are set HERE, beside the other fields and not inside `if configID == 5` below: the
	// time limits apply to every configuration, and sicFromEnv has already refused SIC outside 5.
	handler.SIC = sicOn
	handler.Limits = timeLimits
	handler.Mutation = mutation
	handler.SupportGate = supportGate
	// The scope arm: ONE field steers the second search and the shared write and labels every record's
	// scope_arm, so behaviour and label cannot come from two places. The metadata is nil with the arm off.
	handler.ScopeOn = scopeOn
	handler.DocMeta = docMeta
	// Invalidation is configuration 5 only (ADR-033, item 6.0): configurations 1 to 4 register no dependencies,
	// skip the hit-path tombstone check and the write-back epoch guard, and /invalidate answers 503 for them.
	// In configuration 5 all three are set, never one without the others: a gateway without a map registers
	// nothing, silently, and no purge can reach its entries (design.md failure mode 8; TestMainWiresDeps reads
	// this file for it); without an epoch source it never discards a stale write-back, and
	// writeback_discarded stays false, which reads as "no race happened"; and without the invalidator the route
	// answers 503 and an edit can never learn that its purge ran (item 4.4).
	if configID == 5 {
		handler.Deps = depMap
		handler.Epoch = epochFile
		handler.Invalidator = depMap
	}

	// Printed AFTER the assignment and read back from the handler, never from the parsed variable
	// (design.md F14): if the assignment above were ever forgotten, this line would still say what the
	// process runs, and the mismatch with the operator's SUPPORT_GATE would show. main() has no test, so
	// this ordering is a manual check in the plan.
	if handler.SupportGate == reuse.GateOff {
		log.Printf("gateway: support_gate=%s  -- the ABLATION ARM: Tier-2 serves on similarity and namespace only;\n"+
			"         support_lex and support_numeric_ok are not computed and log null", handler.SupportGate)
	} else {
		log.Printf("gateway: support_gate=%s  (default: a candidate that clears tau and the namespace is refused\n"+
			"         when the cached answer is not supported by this request's evidence)", handler.SupportGate)
	}
	// One line, read back from the handler and never from the parsed variables, for the same reason:
	// run_manifest.py compares it with the records' config_id, search_scope and cache_writes (interfaces.md
	// H v0.39), so a label that did not reach the handler shows up as a mismatch.
	log.Printf("gateway: config_id=%d search_scope=%s cache_writes=%s",
		handler.ConfigID, handler.SearchScopeName(), handler.CacheWritesName())
	// Also read back from the handler. run_manifest.py reads the sic arm from this line, and a stray
	// TIME_LIMITS=on shows here: a timeout then makes the run INCOMPLETE (interfaces.md H rule 13).
	log.Printf("gateway: sic=%s time_limits=%s", handler.SICName(), handler.TimeLimitsName())
	log.Printf("gateway: a measured run starts on a cache it wrote itself: empty t1:, t2: and lru: first\n" +
		"         (interfaces.md rule 11). Records carry support_gate so a log names its arm.")

	mux := http.NewServeMux()
	mux.HandleFunc("/ask", handler.Ask)
	// The edit path (item 4.4): loopback callers only, checked in the handler.
	mux.HandleFunc("/invalidate", handler.Invalidate)

	// Demo UI support (the demo UI contract). Neither endpoint is on a measured path, and
	// /stats is explicitly not the measurement channel -- that is the evaluation log.
	mux.HandleFunc("/products", handler.Products)
	mux.HandleFunc("/stats", handler.Stats)
	mux.HandleFunc("/products/", handler.ProductDetail)
	mux.HandleFunc("/demo/nearest", handler.NearestAnywhere) // demo UI only; read-only, never on /ask
	adminAPI, adminErr := adminHandler(os.Getenv("ADMIN_URL"))
	if adminErr != nil {
		log.Fatalf("gateway: %v", adminErr)
	}
	mux.Handle("/admin/api/", adminAPI)

	// The built UI is served BY THE GATEWAY, not by a dev server. That is deliberate: at demo
	// time there is no Node process competing for the memory envelope the thesis is about, and
	// the page is same-origin with /ask so there is no CORS layer to explain on stage. Node is a
	// BUILD-time dependency only (`make ui`).
	if uiDir := getenv("UI_DIR", ""); uiDir != "" {
		if _, err := os.Stat(filepath.Join(uiDir, "index.html")); err == nil {
			mux.Handle("/", spaHandler(uiDir))
			log.Printf("gateway: serving demo UI from %s", uiDir)
		} else {
			log.Printf("gateway: UI_DIR=%s has no index.html -- run `make ui` (API still served)", uiDir)
		}
	}

	// Graceful shutdown has two jobs. The evaluation log is buffered, and a hard exit would discard
	// whatever had not been written -- silently shortening the run's own record of itself. And a
	// request in flight must finish BEFORE the dependency map and the log close: its write-back puts
	// the entry in the tiers first and calls Deps.Register after, so an exit between the two leaves
	// an entry no purge can reach (invariant 1), and its record would be refused by a closed log
	// without being counted. coalesce.Do runs the generation in the handler's own goroutine, so
	// waiting for the handlers to return covers the write-back and the registration.
	srv := &http.Server{Addr: httpAddr, Handler: mux}
	stop := make(chan os.Signal, 1)
	signal.Notify(stop, os.Interrupt, syscall.SIGTERM)
	shutdownDone := make(chan struct{})
	var shutdownErr error // written before close(shutdownDone), read only after <-shutdownDone
	go func() {
		defer close(shutdownDone)
		<-stop
		// A second Ctrl-C now takes Go's default action and kills the process at once: the way out
		// when a generation hangs and the operator will not wait for shutdownGrace.
		signal.Stop(stop)
		log.Printf("gateway: shutting down: no new requests; waiting up to %s for in-flight ones "+
			"(Ctrl-C again to force)", shutdownGrace)
		shutdownCtx, cancel := context.WithTimeout(context.Background(), shutdownGrace)
		defer cancel()
		if err := srv.Shutdown(shutdownCtx); err != nil {
			shutdownErr = err
			log.Printf("gateway: WARNING requests still in flight after %s (%v). Their records are lost "+
				"uncounted, and a write-back cut between the tier write and Deps.Register leaves an entry "+
				"no purge can reach. Do not cite this run; flush the cache before the next one.",
				shutdownGrace, err)
		}
	}()

	log.Printf("gateway listening on %s (redis=%s rag=%s)", httpAddr, redisAddr, ragGRPCAddr)
	var end runEnd
	end.ServeErr = srv.ListenAndServe()
	if end.ServeErr != nil && end.ServeErr != http.ErrServerClosed {
		log.Printf("gateway: %v", end.ServeErr)
	} else {
		// ListenAndServe returns as soon as Shutdown STARTS, not when it ends. Wait here, or the map
		// and the log below close while a handler is still generating.
		<-shutdownDone
		end.ShutdownErr = shutdownErr
	}
	// Drain the dependency map before the evaluation log closes. Every handler has returned by now
	// (unless shutdownGrace ran out, which is logged above), so no write-back registers after Close.
	closeCtx, closeCancel := context.WithTimeout(context.Background(), 10*time.Second)
	if err := depMap.Close(closeCtx); err != nil {
		end.DepCloseErr = err
		log.Printf("gateway: closing the dependency map: %v", err)
	}
	closeCancel()
	end.DepDropped, end.DepRegisterErrors, end.DepPurgeErrors =
		depMap.Dropped(), depMap.RegisterErrors(), depMap.PurgeErrors()
	if d, e, p := end.DepDropped, end.DepRegisterErrors, end.DepPurgeErrors; d != 0 || e != 0 || p != 0 {
		log.Printf("gateway: the dependency map is INCOMPLETE: %d registration(s) dropped after close, "+
			"%d registration write(s) failed, %d purge call(s) failed. An entry without its dependency "+
			"record survives every purge (interfaces.md §E).", d, e, p)
	}
	// Not incompleteness: each of these was written to the tiers and then purged, because the dataset
	// epoch advanced between the write-back check and the registration (interfaces.md §E, the late rule).
	if n := depMap.LateDiscards(); n > 0 {
		log.Printf("gateway: %d write-back(s) discarded late: the dataset epoch advanced before the entry "+
			"was registered, so it was purged from both tiers. These are discarded write-backs, not "+
			"incompleteness.", n)
	}
	closeErr, verdict := finishRun(evalLog)
	end.CloseErr, end.Verdict = closeErr, verdict
	if closeErr != nil {
		log.Printf("gateway: closing evaluation log: %v", closeErr)
	}
	if verdict != nil {
		log.Fatalf("gateway: THIS RUN IS INCOMPLETE -- %v", verdict)
	}
	// The last line, and the only proof for rule 6 that nothing was lost (interfaces.md §I).
	if end.clean() {
		log.Printf("%s -- every request finished, the dependency map closed with nothing lost, "+
			"the evaluation log is complete", runEndedLine)
	} else {
		log.Printf("gateway: the run did not end cleanly (see the lines above), so rule 6 will not admit it")
	}
}
