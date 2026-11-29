package httpapi

import (
	"context"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"testing"

	"github.com/hung/thesis/gateway/internal/deps"
	"github.com/hung/thesis/gateway/internal/reuse"
)

// Demo-only endpoints: GET /products/{doc_id} and the `config` object of GET /stats. No Redis here.

func TestProductDetailMethodAndNilCatalog(t *testing.T) {
	h := &Handler{}

	w := httptest.NewRecorder()
	h.ProductDetail(w, httptest.NewRequest(http.MethodPost, "/products/x", nil))
	if w.Code != http.StatusMethodNotAllowed {
		t.Fatalf("POST: status %d, want 405", w.Code)
	}

	w = httptest.NewRecorder()
	h.ProductDetail(w, httptest.NewRequest(http.MethodGet, "/products/x", nil))
	if w.Code != http.StatusServiceUnavailable {
		t.Fatalf("nil catalog: status %d, want 503", w.Code)
	}
	var body map[string]string
	if err := json.Unmarshal(w.Body.Bytes(), &body); err != nil || body["error"] != "catalog_unavailable" {
		t.Fatalf("nil catalog: body %q, want JSON catalog_unavailable", w.Body.String())
	}
}

type noopInvalidator struct{}

func (noopInvalidator) InvalidateWait(context.Context, deps.Event) (deps.PurgeResult, error) {
	return deps.PurgeResult{}, nil
}

func TestStatsConfigLabelsMatchRecordHelpers(t *testing.T) {
	cases := []struct {
		name    string
		h       *Handler
		scope   string
		writes  string
		invalid bool
	}{
		{"config 1", &Handler{ConfigID: 1}, "none", "off", false},
		{"config 2", &Handler{ConfigID: 2}, "none", "on", false},
		{"config 3", &Handler{ConfigID: 3}, "cache", "on", false},
		{"config 3 prime", &Handler{ConfigID: 3, ProductBaseline: true}, "product", "on", false},
		{"config 5", &Handler{ConfigID: 5, Invalidator: noopInvalidator{}, SupportGate: reuse.GateOn,
			LaneBand: reuse.LaneBand{Lo: reuse.PinnedLo, Hi: reuse.PinnedHiOn}}, "namespace", "on", true},
	}
	for _, c := range cases {
		t.Run(c.name, func(t *testing.T) {
			w := httptest.NewRecorder()
			c.h.Stats(w, httptest.NewRequest(http.MethodGet, "/stats", nil))
			var got struct {
				Config configInfo `json:"config"`
			}
			if err := json.Unmarshal(w.Body.Bytes(), &got); err != nil {
				t.Fatal(err)
			}
			cfg := got.Config
			if cfg.ConfigID != c.h.ConfigID || cfg.SearchScope != c.scope || cfg.CacheWrites != c.writes || cfg.Invalidation != c.invalid {
				t.Errorf("config = %+v, want scope %s writes %s invalidation %v", cfg, c.scope, c.writes, c.invalid)
			}
			if cfg.SearchScope != c.h.SearchScopeName() || cfg.CacheWrites != c.h.CacheWritesName() ||
				cfg.SupportGate != c.h.SupportGate.String() || cfg.MixedLane != c.h.LaneBand.Arm() {
				t.Errorf("config labels differ from the record's helpers: %+v", cfg)
			}
		})
	}
}
