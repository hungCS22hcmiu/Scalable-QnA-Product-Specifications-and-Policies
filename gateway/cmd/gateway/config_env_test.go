package main

import (
	"strconv"
	"strings"
	"testing"

	"github.com/hung/thesis/gateway/internal/reuse"
)

// Item 6.0, done condition 5 (docs/work/2026-11-17-config-selection/): the gateway stops at start on an unknown
// CONFIG_ID, on an unset one when RUN_ID is set, and on an arm setting the configuration cannot have. The three
// functions are pure, on gateFromEnv's pattern, so the rules are testable: a log.Fatalf in main() is not.
// configure below calls them in main's order and returns the first error, as main would stop on it. Every refusal
// names the variable and its value, because an operator who typed one wrong needs both.

type configured struct {
	id              int
	productBaseline bool
	gate            reuse.Gate
	writesOff       bool
	err             error
}

// configure runs the parse functions of main's start-up, in main's order, over env.
func configure(env map[string]string) configured {
	lookup := lookupFrom(env)
	if _, err := gateFromEnv(lookup); err != nil {
		return configured{err: err}
	}
	band, err := bandFromEnv(lookup)
	if err != nil {
		return configured{err: err}
	}
	scopeOn, _, err := scopeFromEnv(lookup)
	if err != nil {
		return configured{err: err}
	}
	id, productBaseline, err := configFromEnv(lookup)
	if err != nil {
		return configured{err: err}
	}
	gate, err := checkConfigArms(id, lookup, band, scopeOn)
	if err != nil {
		return configured{err: err}
	}
	writesOff, err := writesFromEnv(lookup, id)
	if err != nil {
		return configured{err: err}
	}
	return configured{id: id, productBaseline: productBaseline, gate: gate, writesOff: writesOff}
}

func TestConfigRefusals(t *testing.T) {
	// Each refusal must name every (variable, value) pair in `names`, quoted as %q, so an operator sees what to fix.
	for _, c := range []struct {
		name  string
		env   map[string]string
		names [][2]string
	}{
		{"CONFIG_ID 0", map[string]string{"CONFIG_ID": "0"}, [][2]string{{"CONFIG_ID", "0"}}},
		{"CONFIG_ID 6", map[string]string{"CONFIG_ID": "6"}, [][2]string{{"CONFIG_ID", "6"}}},
		{"CONFIG_ID 3P", map[string]string{"CONFIG_ID": "3P"}, [][2]string{{"CONFIG_ID", "3P"}}},
		{"CONFIG_ID 3 with a prime", map[string]string{"CONFIG_ID": "3'"}, [][2]string{{"CONFIG_ID", "3'"}}},
		{"CONFIG_ID with a leading space", map[string]string{"CONFIG_ID": " 3"}, [][2]string{{"CONFIG_ID", " 3"}}},
		{"CONFIG_ID set but empty", map[string]string{"CONFIG_ID": ""}, [][2]string{{"CONFIG_ID", ""}}},
		{"CONFIG_ID unset with RUN_ID set", map[string]string{"RUN_ID": "run-1"}, [][2]string{{"RUN_ID", "run-1"}}},

		{"3 with SUPPORT_GATE on", map[string]string{"CONFIG_ID": "3", "SUPPORT_GATE": "on"},
			[][2]string{{"SUPPORT_GATE", "on"}}},
		{"3p with SUPPORT_GATE on", map[string]string{"CONFIG_ID": "3p", "SUPPORT_GATE": "on"},
			[][2]string{{"SUPPORT_GATE", "on"}}},
		{"2 with the MIXED band open", map[string]string{"CONFIG_ID": "2", "LANE_SIGMA_HI": "0.60"},
			[][2]string{{"LANE_SIGMA_HI", "0.60"}}},
		{"1 with the scope arm on", map[string]string{"CONFIG_ID": "1", "SCOPE_ARM": "on", "REUSE_TAU_P": "0.8"},
			[][2]string{{"SCOPE_ARM", "on"}}},
		{"4 with the gate off and MIXED on (I12)", map[string]string{"CONFIG_ID": "4", "SUPPORT_GATE": "off", "LANE_SIGMA_HI": "0.60"},
			[][2]string{{"SUPPORT_GATE", "off"}, {"LANE_SIGMA_HI", "0.60"}}},
		{"5 with the gate off and MIXED on (I12)", map[string]string{"CONFIG_ID": "5", "SUPPORT_GATE": "off", "LANE_SIGMA_HI": "0.60"},
			[][2]string{{"SUPPORT_GATE", "off"}, {"LANE_SIGMA_HI", "0.60"}}},
		{"1 with CACHE_WRITES on", map[string]string{"CONFIG_ID": "1", "CACHE_WRITES": "on"},
			[][2]string{{"CACHE_WRITES", "on"}}},
		{"CACHE_WRITES in capitals", map[string]string{"CONFIG_ID": "4", "CACHE_WRITES": "OFF"},
			[][2]string{{"CACHE_WRITES", "OFF"}}},
		{"CACHE_WRITES set but empty", map[string]string{"CONFIG_ID": "4", "CACHE_WRITES": ""},
			[][2]string{{"CACHE_WRITES", ""}}},
	} {
		t.Run(c.name, func(t *testing.T) {
			got := configure(c.env)
			if got.err == nil {
				t.Fatalf("accepted: id %d, product baseline %v, gate %v, writes off %v; want a refusal", got.id, got.productBaseline, got.gate, got.writesOff)
			}
			msg := got.err.Error()
			for _, n := range c.names {
				if want := n[0] + "=" + strconv.Quote(n[1]); !strings.Contains(msg, want) {
					t.Errorf("the error %q does not contain %s: an operator needs the variable and the value", msg, want)
				}
			}
		})
	}
}

func TestConfigAcceptances(t *testing.T) {
	for _, c := range []struct {
		name            string
		env             map[string]string
		id              int
		productBaseline bool
		gate            reuse.Gate
		writesOff       bool
	}{
		// Each of the six values, in a measured run (RUN_ID set). 1 to 3 run with the gate off, 4 and 5 as parsed.
		{"1", map[string]string{"CONFIG_ID": "1", "RUN_ID": "r"}, 1, false, reuse.GateOff, true},
		{"2", map[string]string{"CONFIG_ID": "2", "RUN_ID": "r"}, 2, false, reuse.GateOff, false},
		{"3", map[string]string{"CONFIG_ID": "3", "RUN_ID": "r"}, 3, false, reuse.GateOff, false},
		{"3p", map[string]string{"CONFIG_ID": "3p", "RUN_ID": "r"}, 3, true, reuse.GateOff, false},
		{"4", map[string]string{"CONFIG_ID": "4", "RUN_ID": "r"}, 4, false, reuse.GateOn, false},
		{"5", map[string]string{"CONFIG_ID": "5", "RUN_ID": "r"}, 5, false, reuse.GateOn, false},

		// Unset is the full system, but only in a functional run.
		{"unset, no RUN_ID", map[string]string{}, 5, false, reuse.GateOn, false},
		{"unset, RUN_ID empty (a functional run: the log is off)", map[string]string{"RUN_ID": ""}, 5, false, reuse.GateOn, false},

		// The arms 1 to 3 may state explicitly, and the arms of 4 and 5.
		{"3 with SUPPORT_GATE off", map[string]string{"CONFIG_ID": "3", "SUPPORT_GATE": "off"}, 3, false, reuse.GateOff, false},
		{"3 with the closed band stated", map[string]string{"CONFIG_ID": "3", "LANE_SIGMA": "0.20", "LANE_SIGMA_HI": "0.20"}, 3, false, reuse.GateOff, false},
		{"4 gate off, MIXED off", map[string]string{"CONFIG_ID": "4", "SUPPORT_GATE": "off"}, 4, false, reuse.GateOff, false},
		{"4 gate on, MIXED on", map[string]string{"CONFIG_ID": "4", "LANE_SIGMA_HI": "0.60"}, 4, false, reuse.GateOn, false},
		{"5 gate off, MIXED off", map[string]string{"CONFIG_ID": "5", "SUPPORT_GATE": "off"}, 5, false, reuse.GateOff, false},
		{"5 gate on, MIXED on", map[string]string{"CONFIG_ID": "5", "SUPPORT_GATE": "on", "LANE_SIGMA_HI": "0.60"}, 5, false, reuse.GateOn, false},

		// CACHE_WRITES.
		{"1 with writes stated off", map[string]string{"CONFIG_ID": "1", "CACHE_WRITES": "off"}, 1, false, reuse.GateOff, true},
		{"3 with writes off (the static arm)", map[string]string{"CONFIG_ID": "3", "CACHE_WRITES": "off"}, 3, false, reuse.GateOff, true},
		{"5 with writes stated on", map[string]string{"CONFIG_ID": "5", "CACHE_WRITES": "on"}, 5, false, reuse.GateOn, false},
		{"5 with writes off", map[string]string{"CONFIG_ID": "5", "CACHE_WRITES": "off"}, 5, false, reuse.GateOn, true},
	} {
		t.Run(c.name, func(t *testing.T) {
			got := configure(c.env)
			if got.err != nil {
				t.Fatalf("refused: %v", got.err)
			}
			if got.id != c.id || got.productBaseline != c.productBaseline || got.gate != c.gate || got.writesOff != c.writesOff {
				t.Errorf("got id %d, product baseline %v, gate %v, writes off %v; want %d, %v, %v, %v",
					got.id, got.productBaseline, got.gate, got.writesOff, c.id, c.productBaseline, c.gate, c.writesOff)
			}
		})
	}
}

// On an error the three functions return their safe values, so a caller that ignored the error would still run
// the gate, label no run, and write to the cache: none of them can start a mislabelled run by accident.
func TestConfigErrorsReturnSafeValues(t *testing.T) {
	if id, baseline, err := configFromEnv(lookupFrom(map[string]string{"CONFIG_ID": "9"})); err == nil || id != 0 || baseline {
		t.Errorf("configFromEnv on a bad value = %d, %v, %v; want 0, false and an error", id, baseline, err)
	}
	band := reuse.LaneBand{Lo: reuse.PinnedLo, Hi: reuse.PinnedLo}
	if gate, err := checkConfigArms(3, lookupFrom(map[string]string{"SUPPORT_GATE": "on"}), band, false); err == nil || gate != reuse.GateOn {
		t.Errorf("checkConfigArms on a refusal = %v, %v; want GateOn and an error", gate, err)
	}
	if off, err := writesFromEnv(lookupFrom(map[string]string{"CACHE_WRITES": "x"}), 3); err == nil || off {
		t.Errorf("writesFromEnv on a bad value = %v, %v; want false and an error", off, err)
	}
}
