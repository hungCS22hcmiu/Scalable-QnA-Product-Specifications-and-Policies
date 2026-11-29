package main

import (
	"encoding/json"
	"fmt"
	"net/http"
	"net/http/httputil"
	"net/url"
)

// adminHandler serves /admin/api/ for the demo UI's admin page (demo runs only).
//
// With ADMIN_URL set it forwards to the admin service (rag/src/rag/admin.py). Unset, it answers 503
// JSON, so the single-page-app fallback never answers an API call with HTML. A measured run sets no
// ADMIN_URL (the Makefile starts no admin process when RUN_ID is set), so this is a closed door there.
func adminHandler(adminURL string) (http.Handler, error) {
	if adminURL == "" {
		return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			w.Header().Set("Content-Type", "application/json")
			w.WriteHeader(http.StatusServiceUnavailable)
			_ = json.NewEncoder(w).Encode(map[string]string{"error": "admin_unavailable"})
		}), nil
	}
	target, err := url.Parse(adminURL)
	if err != nil || target.Scheme == "" || target.Host == "" {
		return nil, fmt.Errorf("ADMIN_URL=%q is not a URL like http://127.0.0.1:8091", adminURL)
	}
	proxy := httputil.NewSingleHostReverseProxy(target)
	proxy.ErrorHandler = func(w http.ResponseWriter, r *http.Request, _ error) {
		w.Header().Set("Content-Type", "application/json")
		w.WriteHeader(http.StatusServiceUnavailable)
		_ = json.NewEncoder(w).Encode(map[string]string{"error": "admin_unavailable"})
	}
	return proxy, nil
}
