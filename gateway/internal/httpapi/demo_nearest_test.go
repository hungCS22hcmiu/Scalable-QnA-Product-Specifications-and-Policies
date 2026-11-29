package httpapi

import (
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
)

// POST /demo/nearest (demo only): the nearest cached question anywhere, skipping the asker's own entry.

func callNearest(t *testing.T, hs *harness, method, body string) (int, nearestResponse) {
	t.Helper()
	w := httptest.NewRecorder()
	hs.h.NearestAnywhere(w, httptest.NewRequest(method, "/demo/nearest", strings.NewReader(body)))
	var resp nearestResponse
	if w.Code == http.StatusOK {
		if err := json.Unmarshal(w.Body.Bytes(), &resp); err != nil {
			t.Fatalf("decoding: %v (%s)", err, w.Body)
		}
	}
	return w.Code, resp
}

func TestNearestAnywhereRefusesBadRequests(t *testing.T) {
	hs := newHarness(t, 1, 0)
	if code, _ := callNearest(t, hs, http.MethodGet, ""); code != http.StatusMethodNotAllowed {
		t.Errorf("GET: status %d, want 405", code)
	}
	if code, _ := callNearest(t, hs, http.MethodPost, `{"question":"  "}`); code != http.StatusBadRequest {
		t.Errorf("empty question: status %d, want 400", code)
	}
}

func TestNearestAnywhereFindsTheClosestOtherEntry(t *testing.T) {
	hs := newHarness(t, 1, 0)
	const asked = "Which material is the Aurora kettle body?"
	other := hs.seedHit(kettle, "What is the Aurora kettle's body made of?", 1)
	// The asker's own entry (what its MISS just wrote): identical vector, so similarity 1.0. It would be the
	// nearest by far, and must be skipped.
	q := toward(1, 2, hitCos)
	own := hitFixture(kettle, asked)
	own.ProductID = kettle.id
	hs.store.seedTier2(own, float32s(q))
	hs.embedder.learn(asked, q)

	code, resp := callNearest(t, hs, http.MethodPost, `{"question":"`+asked+`","product_id":"`+kettle.id+`"}`)
	if code != http.StatusOK {
		t.Fatalf("status %d", code)
	}
	if resp.Nearest == nil {
		t.Fatal("nearest is null, want the other kettle entry")
	}
	if resp.Nearest.Question != other.QueryText {
		t.Errorf("nearest question %q, want %q (the asker's own entry must be skipped)", resp.Nearest.Question, other.QueryText)
	}
	if resp.Nearest.Similarity < hitCos-0.001 || resp.Nearest.Similarity > hitCos+0.001 {
		t.Errorf("similarity %.4f, want about %.4f", resp.Nearest.Similarity, hitCos)
	}
	if resp.Tau != hs.h.Thresholds.Tau {
		t.Errorf("tau %.2f, want the handler's %.2f", resp.Tau, hs.h.Thresholds.Tau)
	}
}

func TestNearestAnywhereIsNullOnAnEmptyCache(t *testing.T) {
	hs := newHarness(t, 1, 0)
	const asked = "Is the Aurora kettle dishwasher safe?"
	hs.embedder.learn(asked, toward(1, 2, hitCos))
	code, resp := callNearest(t, hs, http.MethodPost, `{"question":"`+asked+`","product_id":"`+kettle.id+`"}`)
	if code != http.StatusOK || resp.Nearest != nil {
		t.Fatalf("status %d, nearest %+v; want 200 and null", code, resp.Nearest)
	}
}
