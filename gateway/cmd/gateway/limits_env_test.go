package main

import (
	"strings"
	"testing"
	"time"

	"github.com/hung/thesis/gateway/internal/httpapi"
	"github.com/hung/thesis/gateway/internal/telemetry"
)

// Item 7.0a, done condition 10, the start side (docs/work/2026-12-03-semantic-coalescing/): the first three
// time limits are on when RUN_ID is unset (the demo) and off in a measured run unless TIME_LIMITS=on; the SIC
// wait does not depend on the switch. A run that met a limit is refused (interfaces.md H rule 13).

func TestLimitsFromEnv(t *testing.T) {
	on := httpapi.DefaultLimits
	off := httpapi.Limits{SICWait: httpapi.DefaultLimits.SICWait} // embed, retrieve and answer unlimited
	for _, c := range []struct {
		name    string
		env     map[string]string
		want    httpapi.Limits
		wantErr bool
	}{
		{name: "the demo (no RUN_ID) has the limits", env: map[string]string{}, want: on},
		{name: "an empty RUN_ID is the demo too", env: map[string]string{"RUN_ID": ""}, want: on},
		{name: "a measured run does not", env: map[string]string{"RUN_ID": "r1"}, want: off},
		{name: "on with a RUN_ID", env: map[string]string{"RUN_ID": "r1", "TIME_LIMITS": "on"}, want: on},
		{name: "off without a RUN_ID", env: map[string]string{"TIME_LIMITS": "off"}, want: off},
		{name: "off with a RUN_ID", env: map[string]string{"RUN_ID": "r1", "TIME_LIMITS": "off"}, want: off},
		{name: "empty is an error", env: map[string]string{"TIME_LIMITS": ""}, wantErr: true},
		{name: "ON is an error", env: map[string]string{"TIME_LIMITS": "ON"}, wantErr: true},
		{name: "1 is an error", env: map[string]string{"RUN_ID": "r1", "TIME_LIMITS": "1"}, wantErr: true},
	} {
		t.Run(c.name, func(t *testing.T) {
			got, err := limitsFromEnv(lookupFrom(c.env))
			if c.wantErr {
				if err == nil || !strings.Contains(err.Error(), "TIME_LIMITS=") {
					t.Fatalf("want an error naming TIME_LIMITS, got %v", err)
				}
				return
			}
			if err != nil {
				t.Fatalf("unexpected error: %v", err)
			}
			if got != c.want {
				t.Fatalf("limits = %+v, want %+v", got, c.want)
			}
		})
	}
	if on.Embed != 5*time.Second || on.Retrieve != 15*time.Second || on.Answer != 30*time.Second || on.SICWait != 20*time.Second {
		t.Errorf("the real values are %+v, want 5 s, 15 s, 30 s and 20 s", on)
	}
}

func TestIncompleteNamesTimeLimits(t *testing.T) {
	err := incomplete(runCounts{TimeLimits: 1})
	if err == nil {
		t.Fatal("a run with a request that ran into a time limit was called complete")
	}
	for _, want := range []string{"1 request(s) ran into a time limit", "rule 13"} {
		if !strings.Contains(err.Error(), want) {
			t.Errorf("the verdict should say %q, got: %v", want, err)
		}
	}
}

func TestFinishRunCountsTimeLimits(t *testing.T) {
	l, err := telemetry.Open(t.TempDir(), "run-rule13")
	if err != nil {
		t.Fatal(err)
	}
	l.Log(telemetry.Record{RequestID: "r1", Cache: "MISS", Timeouts: []string{"embed"}})
	closeErr, verdict := finishRun(l)
	if closeErr != nil {
		t.Fatalf("closing the log: %v", closeErr)
	}
	if verdict == nil || !strings.Contains(verdict.Error(), "time limit") {
		t.Fatalf("finishRun called a run with a timed-out request admissible: %v", verdict)
	}

	// The control: a run whose SIC wait ran out (marked in sic_outcome only) is complete.
	ok, err := telemetry.Open(t.TempDir(), "run-rule13-ok")
	if err != nil {
		t.Fatal(err)
	}
	ok.Log(telemetry.Record{RequestID: "r1", Cache: "MISS", SICOutcome: "timeout"})
	if closeErr, verdict := finishRun(ok); closeErr != nil || verdict != nil {
		t.Errorf("a run with only a SIC wait that ran out was refused: close=%v verdict=%v", closeErr, verdict)
	}
}
