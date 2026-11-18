package main

import (
	"os"
	"strings"
	"testing"
)

// Item 6.0, done conditions 4 and 6, main's side (docs/work/2026-11-17-config-selection/). main() has no seam a
// test can run (it opens Redis, dials the RAG service and listens), so, as TestMainWiresDeps does, this reads
// main.go as text with the comment lines dropped. Three failures are silent:
//
//   - the label is filled from somewhere else than the parse that chose the path, so a run labelled 3 serves 4's
//     rule (one assignment of ConfigID, fed by configFromEnv);
//   - the dependency map, the epoch source or the invalidator is set for a configuration that must not have it,
//     so (3, on) is purged like (5, on) and its staleness disappears (all three sit in one `if configID == 5`);
//   - the start line says something other than what the handler holds (it is printed after the assignments and
//     reads the handler back).

func mainWithoutComments(t *testing.T) string {
	t.Helper()
	raw, err := os.ReadFile("main.go")
	if err != nil {
		t.Fatal(err)
	}
	var code []string
	for _, line := range strings.Split(string(raw), "\n") {
		if strings.HasPrefix(strings.TrimSpace(line), "//") {
			continue
		}
		code = append(code, line)
	}
	return strings.Join(code, "\n")
}

// blockAfter returns the text of the {...} block that opens at the first "{" after needle, braces matched.
func blockAfter(t *testing.T, src, needle string) string {
	t.Helper()
	start := strings.Index(src, needle)
	if start < 0 {
		t.Fatalf("main.go (comments dropped) has no %q", needle)
	}
	open := strings.Index(src[start:], "{")
	if open < 0 {
		t.Fatalf("no block after %q", needle)
	}
	open += start
	depth := 0
	for i := open; i < len(src); i++ {
		switch src[i] {
		case '{':
			depth++
		case '}':
			depth--
			if depth == 0 {
				return src[open : i+1]
			}
		}
	}
	t.Fatalf("the block after %q is not closed", needle)
	return ""
}

func TestMainSetsInvalidationForConfigurationFiveOnly(t *testing.T) {
	src := mainWithoutComments(t)
	if n := strings.Count(src, "if configID == 5 {"); n != 1 {
		t.Fatalf("main.go has %d `if configID == 5 {` blocks, want exactly 1", n)
	}
	block := blockAfter(t, src, "if configID == 5 {")
	for _, assign := range []string{"handler.Deps = depMap", "handler.Epoch = epochFile", "handler.Invalidator = depMap"} {
		if !strings.Contains(block, assign) {
			t.Errorf("%q is not inside the `if configID == 5` block", assign)
		}
		if n := strings.Count(src, assign); n != 1 {
			t.Errorf("%q appears %d times in main.go, want 1: nothing outside the configuration-5 block may set it", assign, n)
		}
	}
	// The block holds those three and nothing else: a fourth line is a decision this test should be told about.
	for _, line := range strings.Split(block[1:len(block)-1], "\n") {
		if l := strings.TrimSpace(line); l != "" && !strings.HasPrefix(l, "handler.Deps =") &&
			!strings.HasPrefix(l, "handler.Epoch =") && !strings.HasPrefix(l, "handler.Invalidator =") {
			t.Errorf("the `if configID == 5` block holds an unexpected line %q", l)
		}
	}
}

func TestMainFillsTheLabelFromTheParseOnly(t *testing.T) {
	src := mainWithoutComments(t)
	if strings.Contains(src, `getenvInt("CONFIG_ID"`) {
		t.Error(`main.go still reads CONFIG_ID with getenvInt("CONFIG_ID": an unset or mistyped value would label the run 0 or panic`)
	}
	if n := strings.Count(src, "handler.ConfigID = "); n != 1 {
		t.Errorf("handler.ConfigID is assigned %d times, want 1", n)
	}
	if !strings.Contains(src, "handler.ConfigID = configID\n") {
		t.Error("handler.ConfigID is not assigned from configID, the first result of configFromEnv")
	}
	if strings.Count(src, "ConfigID:") != 0 || strings.Count(src, "ConfigID =") != 1 {
		t.Error("something other than `handler.ConfigID = configID` fills a ConfigID")
	}
	for _, f := range []struct{ field, from string }{
		{"handler.ProductBaseline = ", "handler.ProductBaseline = productBaseline"},
		{"handler.WritesOff = ", "handler.WritesOff = writesOff"},
		{"handler.SupportGate = ", "handler.SupportGate = supportGate"}, // a `==` in the start-up log does not match
	} {
		if n := strings.Count(src, f.field); n != 1 || !strings.Contains(src, f.from) {
			t.Errorf("want exactly one `%s`, fed by the parse; found %d", f.from, n)
		}
	}

	index := func(needle string) int {
		t.Helper()
		i := strings.Index(src, needle)
		if i < 0 {
			t.Fatalf("main.go (comments dropped) has no %q", needle)
		}
		return i
	}
	// The parses run before anything with a side effect: Redis, the RAG connection and the evaluation log.
	configParse := index("configFromEnv(os.LookupEnv)")
	arms := index("checkConfigArms(configID, os.LookupEnv, band, scopeOn)")
	writes := index("writesFromEnv(os.LookupEnv, configID)")
	for _, side := range []string{"redis.NewClient(", "ragclient.New(", "telemetry.Open("} {
		at := index(side)
		if !(configParse < at && arms < at && writes < at) {
			t.Errorf("a configuration parse comes after %s: a bad CONFIG_ID would burn a run directory or a connection first", side)
		}
	}
	// The index field is checked right after the index is made.
	if !(index("store.EnsureCacheIndex(") < index("store.CheckCacheIndex(")) {
		t.Error("store.CheckCacheIndex( does not come after store.EnsureCacheIndex(")
	}
}

func TestMainPrintsTheStartLineAfterTheAssignments(t *testing.T) {
	src := mainWithoutComments(t)
	const line = `"gateway: config_id=%d search_scope=%s cache_writes=%s"`
	at := strings.Index(src, line)
	if at < 0 {
		t.Fatalf("main.go prints no start line %s", line)
	}
	for _, assign := range []string{"handler.ConfigID = configID", "handler.ProductBaseline = productBaseline",
		"handler.WritesOff = writesOff", "handler.SupportGate = supportGate"} {
		if i := strings.Index(src, assign); i < 0 || i > at {
			t.Errorf("the start line is printed before %q: it would report the parse, not the handler", assign)
		}
	}
	// It reads the values back from the handler, so a label that never reached it shows.
	tail := src[at:]
	if end := strings.Index(tail, ")\n"); end > 0 {
		tail = tail[:end]
	}
	for _, want := range []string{"handler.ConfigID", "handler.SearchScopeName()", "handler.CacheWritesName()"} {
		if !strings.Contains(tail, want) {
			t.Errorf("the start line does not read %s back from the handler", want)
		}
	}
}
