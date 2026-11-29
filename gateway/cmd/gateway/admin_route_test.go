package main

import (
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
)

func TestAdminHandlerUnsetIs503JSON(t *testing.T) {
	h, err := adminHandler("")
	if err != nil {
		t.Fatal(err)
	}
	w := httptest.NewRecorder()
	h.ServeHTTP(w, httptest.NewRequest(http.MethodGet, "/admin/api/status", nil))
	if w.Code != http.StatusServiceUnavailable {
		t.Fatalf("status %d, want 503", w.Code)
	}
	if ct := w.Header().Get("Content-Type"); ct != "application/json" {
		t.Errorf("content-type %q, want application/json", ct)
	}
	if !strings.Contains(w.Body.String(), `"admin_unavailable"`) {
		t.Errorf("body %q lacks admin_unavailable", w.Body.String())
	}
}

func TestAdminHandlerProxiesAndRejectsBadURL(t *testing.T) {
	backend := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		_, _ = w.Write([]byte(r.URL.Path))
	}))
	defer backend.Close()
	h, err := adminHandler(backend.URL)
	if err != nil {
		t.Fatal(err)
	}
	w := httptest.NewRecorder()
	h.ServeHTTP(w, httptest.NewRequest(http.MethodGet, "/admin/api/status", nil))
	if w.Body.String() != "/admin/api/status" {
		t.Errorf("proxied path %q, want /admin/api/status", w.Body.String())
	}
	if _, err := adminHandler("not a url"); err == nil {
		t.Error("a value that is not a URL must be refused")
	}
}
