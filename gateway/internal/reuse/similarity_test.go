package reuse

import (
	"math"
	"testing"
)

// DecideSimilarity is the rule of configurations 3 and 3' (item 6.0): similarity >= tau and nothing else.
// These pin the properties whose drift would leave a baseline looking like it still worked: the boundary is
// inclusive as in every other rule, NaN refuses, and the decision carries no namespace or lane.

func TestDecideSimilarityReusesAtTau(t *testing.T) {
	th := Thresholds{Tau: 0.85}
	d := th.DecideSimilarity(0.85)
	if !d.Reuse {
		t.Fatalf("similarity == tau: Reuse = false, want true (inclusive, as DecideNamespace)")
	}
	if above := th.DecideSimilarity(0.95); !above.Reuse {
		t.Fatalf("similarity above tau: Reuse = false, want true")
	}
}

func TestDecideSimilarityRefusesJustBelowTau(t *testing.T) {
	th := Thresholds{Tau: 0.85}
	if d := th.DecideSimilarity(math.Nextafter(0.85, 0)); d.Reuse {
		t.Fatalf("similarity just below tau: Reuse = true, want false")
	}
	if d := th.DecideSimilarity(0.5); d.Reuse {
		t.Fatalf("similarity far below tau: Reuse = true, want false")
	}
}

func TestDecideSimilarityRefusesNaN(t *testing.T) {
	th := Thresholds{Tau: 0.85}
	if d := th.DecideSimilarity(math.NaN()); d.Reuse {
		t.Fatalf("NaN similarity: Reuse = true, want false (the positive form must refuse it)")
	}
}

func TestDecideSimilarityCarriesNoNamespaceTerm(t *testing.T) {
	th := Thresholds{Tau: 0.85}
	d := th.DecideSimilarity(0.9)
	if !d.Match {
		t.Errorf("Match = false, want true: the namespace term is absent, not failed")
	}
	if RuleSimilarity != "similarity" {
		t.Errorf("RuleSimilarity = %q, want %q (interfaces.md H's reuse_rule value)", RuleSimilarity, "similarity")
	}
	if d.Rule != RuleSimilarity {
		t.Errorf("Rule = %q, want %q", d.Rule, RuleSimilarity)
	}
	if d.Tau != 0.85 {
		t.Errorf("Tau = %v, want 0.85", d.Tau)
	}
	if d.Lane != "" || d.QueryNS != "" || d.EntryNS != "" {
		t.Errorf("lane %q, query ns %q, entry ns %q: want all empty", d.Lane, d.QueryNS, d.EntryNS)
	}
}

// Judge with GateOff on a similarity decision can only say NONE or SIMILARITY: it is how configurations 3
// and 3' get their refusal cause (cascade.go trySimilarity).
func TestJudgeOnSimilarityDecisionGivesNoneOrSimilarityOnly(t *testing.T) {
	th := Thresholds{Tau: 0.85}
	for _, tc := range []struct {
		sim  float64
		want string
	}{
		{0.95, CauseNone},
		{0.85, CauseNone},
		{0.60, CauseSimilarity},
		{math.NaN(), CauseSimilarity},
	} {
		d := th.DecideSimilarity(tc.sim)
		j := th.Judge(GateOff, d, tc.sim, "an answer", nil, nil)
		if j.Cause != tc.want {
			t.Errorf("similarity %v: cause %q, want %q", tc.sim, j.Cause, tc.want)
		}
		if j.Support != nil {
			t.Errorf("similarity %v: Support non-nil, want nil (the gate did not run)", tc.sim)
		}
		if j.Served() != d.Reuse {
			t.Errorf("similarity %v: Served = %v but Reuse = %v: Judge and DecideSimilarity disagree", tc.sim, j.Served(), d.Reuse)
		}
	}
}
