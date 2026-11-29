package httpapi

import (
	"encoding/json"
	"net/http"
	"strings"
)

// NearestAnywhere serves POST /demo/nearest for the demo UI. Demo-only and read-only: it is never on the
// /ask path, it writes nothing (no LRU touch, no hit count), and no measured run calls it.
//
// Why it exists. On a MISS whose namespace holds no candidate (a cold cache, or the same-product trap), /ask
// reports no similarity, because the served search runs only inside the question's namespace. The demo
// still wants to show the number that matters: how close the nearest cached question ANYWHERE in the cache
// is, i.e. what similarity alone (configuration 3) would have reused. This answers that, after the fact.
//
// The entry the MISS itself just wrote (same question, same product) is skipped, and so is an entry the
// dependency map has already invalidated. nearest is null when nothing else is cached.
func (h *Handler) NearestAnywhere(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodPost {
		w.Header().Set("Allow", http.MethodPost)
		writeJSONStatus(w, http.StatusMethodNotAllowed, map[string]string{"error": "method_not_allowed"})
		return
	}
	var req struct {
		Question  string `json:"question"`
		ProductID string `json:"product_id"`
	}
	if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, 8192)).Decode(&req); err != nil {
		writeJSONStatus(w, http.StatusBadRequest, map[string]string{"error": "bad_request", "reason": err.Error()})
		return
	}
	question := strings.TrimSpace(req.Question)
	if question == "" {
		writeJSONStatus(w, http.StatusBadRequest, map[string]string{"error": "bad_request", "reason": "question is empty"})
		return
	}
	if h.Embed == nil || h.Cache == nil {
		writeJSONStatus(w, http.StatusServiceUnavailable, map[string]string{"error": "unavailable"})
		return
	}

	vec, err := h.Embed.Query(r.Context(), question)
	if err != nil {
		writeJSONStatus(w, http.StatusBadGateway, map[string]string{"error": "embed_failed", "reason": err.Error()})
		return
	}
	cands, err := h.Cache.NearestTier2(r.Context(), vec, nearestAnywhereK)
	if err != nil {
		writeJSONStatus(w, http.StatusBadGateway, map[string]string{"error": "search_failed", "reason": err.Error()})
		return
	}

	resp := nearestResponse{Tau: h.Thresholds.Tau}
	for _, c := range cands {
		if strings.TrimSpace(c.Entry.QueryText) == question && c.Entry.ProductID == req.ProductID {
			continue // the entry this MISS just wrote
		}
		if h.Deps != nil && h.Deps.Invalidated(c.Entry.EntryID) {
			continue // purged, about to leave Redis
		}
		resp.Nearest = &nearestEntry{
			Question:   c.Entry.QueryText,
			ProductID:  c.Entry.ProductID,
			Namespace:  c.Entry.Namespace,
			Similarity: c.Similarity,
		}
		break
	}
	writeJSON(w, resp)
}

// nearestAnywhereK leaves room to skip the MISS's own entry and an invalidated one or two.
const nearestAnywhereK = 5

type nearestResponse struct {
	Nearest *nearestEntry `json:"nearest"`
	Tau     float64       `json:"tau"`
}

type nearestEntry struct {
	Question   string  `json:"question"`
	ProductID  string  `json:"product_id"`
	Namespace  string  `json:"namespace"`
	Similarity float64 `json:"similarity"`
}
