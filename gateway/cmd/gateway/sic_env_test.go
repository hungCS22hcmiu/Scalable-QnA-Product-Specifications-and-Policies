package main

import (
	"strings"
	"testing"
)

// Item 7.0a, done condition 8 (docs/work/2026-12-03-semantic-coalescing/): SIC is an arm, off by default.
// Only "on", "off" and unset are accepted, and "on" stops the gateway at start unless CONFIG_ID is 5, cache
// writes are on and the scope arm is off. The refusal is what protects a sweep cell: the sweep runs
// configurations 1 to 4 and does not remove SIC from the shell's environment.

func TestSICFromEnv(t *testing.T) {
	for _, c := range []struct {
		name      string
		env       map[string]string
		id        int
		writesOff bool
		scopeOn   bool
		want      bool
		wantErr   []string // every string the error must contain; nil means no error
	}{
		{name: "unset means off", env: map[string]string{}, id: 5},
		{name: "unset in configuration 1 is fine", env: map[string]string{}, id: 1, writesOff: true},
		{name: "off", env: map[string]string{"SIC": "off"}, id: 5},
		{name: "off is fine in configuration 3", env: map[string]string{"SIC": "off"}, id: 3},
		{name: "on in configuration 5", env: map[string]string{"SIC": "on"}, id: 5, want: true},

		{name: "empty is an error", env: map[string]string{"SIC": ""}, id: 5, wantErr: []string{"SIC=\"\""}},
		{name: "ON is an error", env: map[string]string{"SIC": "ON"}, id: 5, wantErr: []string{"SIC=\"ON\""}},
		{name: "1 is an error", env: map[string]string{"SIC": "1"}, id: 5, wantErr: []string{"SIC=\"1\""}},
		{name: "true is an error", env: map[string]string{"SIC": "true"}, id: 5, wantErr: []string{"SIC=\"true\""}},
		{name: " on is an error", env: map[string]string{"SIC": " on"}, id: 5, wantErr: []string{"SIC=\" on\""}},

		{name: "on needs configuration 5: 4", env: map[string]string{"SIC": "on"}, id: 4, wantErr: []string{"SIC=on", "CONFIG_ID"}},
		{name: "on needs configuration 5: 3", env: map[string]string{"SIC": "on"}, id: 3, wantErr: []string{"SIC=on", "CONFIG_ID"}},
		{name: "on needs configuration 5: 0", env: map[string]string{"SIC": "on"}, id: 0, wantErr: []string{"SIC=on", "CONFIG_ID"}},
		{name: "on needs cache writes", env: map[string]string{"SIC": "on"}, id: 5, writesOff: true, wantErr: []string{"SIC=on", "CACHE_WRITES"}},
		{name: "on needs the scope arm off", env: map[string]string{"SIC": "on"}, id: 5, scopeOn: true, wantErr: []string{"SIC=on", "SCOPE_ARM"}},
	} {
		t.Run(c.name, func(t *testing.T) {
			got, err := sicFromEnv(lookupFrom(c.env), c.id, c.writesOff, c.scopeOn)
			if c.wantErr == nil {
				if err != nil {
					t.Fatalf("unexpected error: %v", err)
				}
				if got != c.want {
					t.Fatalf("on = %v, want %v", got, c.want)
				}
				return
			}
			if err == nil {
				t.Fatalf("no error; want one naming %q", c.wantErr)
			}
			if got {
				t.Errorf("on = true with an error")
			}
			for _, w := range c.wantErr {
				if !strings.Contains(err.Error(), w) {
					t.Errorf("the error should contain %q, got: %v", w, err)
				}
			}
		})
	}
}

// main() has no seam a test can run, so, as config_wiring_test.go does, this reads main.go as text with the
// comment lines dropped. Three things are silent if wrong: SIC or the limits parsed AFTER Redis is opened (a
// bad value would leave a run directory behind), the handler's fields set in two places or inside the
// configuration-5 block (the limits apply to every configuration), and a start line printed before the
// assignments (it would not show what the handler holds).
func TestMainParsesAndWiresSICAndTheLimits(t *testing.T) {
	src := mainWithoutComments(t)
	at := func(needle string) int {
		t.Helper()
		i := strings.Index(src, needle)
		if i < 0 {
			t.Fatalf("main.go (comments dropped) has no %q", needle)
		}
		return i
	}
	redis := at("redis.NewClient(")
	for _, parse := range []string{"sicFromEnv(os.LookupEnv", "limitsFromEnv(os.LookupEnv"} {
		if n := strings.Count(src, parse); n != 1 {
			t.Errorf("%q appears %d times in main.go, want 1", parse, n)
		}
		if at(parse) > redis {
			t.Errorf("%q comes after redis.NewClient: a bad value must stop the process before anything opens", parse)
		}
	}
	if at("sicFromEnv(") < at("writesFromEnv(") {
		t.Error("sicFromEnv must come after writesFromEnv: it reads writesOff")
	}

	block := blockAfter(t, src, "if configID == 5 {")
	for _, assign := range []string{"handler.SIC = sicOn", "handler.Limits = timeLimits"} {
		if n := strings.Count(src, assign); n != 1 {
			t.Errorf("%q appears %d times in main.go, want 1", assign, n)
		}
		if strings.Contains(block, assign) {
			t.Errorf("%q is inside the `if configID == 5` block: the time limits apply to every configuration", assign)
		}
	}

	line := at(`"gateway: sic=%s time_limits=%s"`)
	if line < at("handler.SIC = sicOn") || line < at("handler.Limits = timeLimits") {
		t.Error("the sic start line is printed before the handler's fields are set")
	}
	if !strings.Contains(src[line:line+200], "handler.SICName()") || !strings.Contains(src[line:line+200], "handler.TimeLimitsName()") {
		t.Error("the sic start line must read both values back from the handler, not from the parsed variables")
	}
}
