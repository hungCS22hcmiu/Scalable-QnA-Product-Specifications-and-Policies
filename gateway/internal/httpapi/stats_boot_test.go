package httpapi

import (
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"testing"
)

// /stats carries a boot_id that is set once per process: the demo UI's session log empties itself when
// it changes. Two calls in one process must agree, and it must never be empty, or the UI would either
// clear the log on every poll or never.
func TestStatsBootIDIsStableWithinOneProcess(t *testing.T) {
	h := &Handler{}
	read := func() string {
		w := httptest.NewRecorder()
		h.Stats(w, httptest.NewRequest(http.MethodGet, "/stats", nil))
		var body struct {
			BootID *string `json:"boot_id"`
		}
		if err := json.Unmarshal(w.Body.Bytes(), &body); err != nil {
			t.Fatalf("decoding /stats: %v", err)
		}
		if body.BootID == nil || *body.BootID == "" {
			t.Fatalf("/stats has no boot_id: %s", w.Body)
		}
		return *body.BootID
	}
	if a, b := read(), read(); a != b {
		t.Fatalf("boot_id changed within one process: %q then %q", a, b)
	}
}
