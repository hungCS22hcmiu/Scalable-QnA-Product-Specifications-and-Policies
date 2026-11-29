package ragclient_test

// The live half of item 7.0 (docs/work/2026-11-29-embed-once/design.md section 3): a vector from the
// gateway's own embed.Client, sent to Retrieve, returns the same chunks as the text path, and the service
// really uses it.
//
// Why live: the unit tests only show the vector reaches the wire. Whether the service then searches with it,
// and whether the gateway's float32 vector ranks exactly as the service's own embedding does, is only
// visible against the real model and Redis. The embedding comes from embed.New, the code the gateway runs,
// because the check is worth nothing with a vector made some other way.
//
// Skipped unless RAG_SEAM_ADDR is set (so `make verify` never needs the live stack); once it is set,
// anything unreachable is a FAILURE. `make seam-vector-check` also fails on a skip, a cached result or no
// test run. Read-only on Redis, like TestSeam: HGet is the only command issued.

import (
	"context"
	"errors"
	"fmt"
	"math"
	"os"
	"slices"
	"testing"

	"github.com/hung/thesis/gateway/internal/embed"
	"github.com/hung/thesis/gateway/internal/ragclient"
	"github.com/redis/go-redis/v9"
)

// scoreTolerance is design.md done condition 4: the same float32 bytes should reach Redis from both paths,
// so scores should be equal; 1e-6 is the stated slack, not a tuned value.
const scoreTolerance = 1e-6

func TestSeamVector(t *testing.T) {
	addr := os.Getenv("RAG_SEAM_ADDR")
	if addr == "" {
		t.Skip("set RAG_SEAM_ADDR to a running rag.server -- run `make seam-vector-check`")
	}

	redisURL := os.Getenv("REDIS_URL")
	if redisURL == "" {
		redisURL = defaultRedis
	}
	opt, err := redis.ParseURL(redisURL)
	if err != nil {
		t.Fatalf("REDIS_URL %q: %v", redisURL, err)
	}
	if opt.DB != 0 {
		t.Fatalf("REDIS_URL selects DB %d; the corpus index lives in DB 0", opt.DB)
	}
	rdb := redis.NewClient(opt)
	t.Cleanup(func() { _ = rdb.Close() })
	if err := rdb.Ping(context.Background()).Err(); err != nil {
		t.Fatalf("redis unreachable at %s: %v", redisURL, err)
	}

	rag, err := ragclient.New(addr)
	if err != nil {
		t.Fatalf("ragclient.New(%s): %v", addr, err)
	}
	t.Cleanup(func() { _ = rag.Close() })

	oracle := func(id string) (string, error) {
		txt, err := rdb.HGet(context.Background(), corpusKeyPrefix+id, "text").Result()
		if errors.Is(err, redis.Nil) {
			return "", fmt.Errorf("oracle: no text at %s%s", corpusKeyPrefix, id)
		}
		if err != nil {
			return "", fmt.Errorf("oracle: %s%s: %w", corpusKeyPrefix, id, err)
		}
		return txt, nil
	}
	if _, err := oracle(spliceChunk); err != nil {
		t.Fatalf("pin absent: %v -- this check is pinned to seam_live_test.go's corpus; was the corpus switched?", err)
	}

	ollama := os.Getenv("OLLAMA_BASE_URL")
	if ollama == "" {
		ollama = "http://localhost:11434"
	}
	embedder := embed.New(ollama, embed.Model)

	vectorOf := func(t *testing.T, query string) []float32 {
		t.Helper()
		ctx, cancel := context.WithTimeout(context.Background(), seamDeadline)
		defer cancel()
		v, err := embedder.Query(ctx, query)
		if err != nil {
			t.Fatalf("embed.Query(%q): %v", query, err)
		}
		if len(v) != embed.Dim {
			t.Fatalf("embed.Query(%q) returned %d values, want %d", query, len(v), embed.Dim)
		}
		return v
	}
	byText := func(t *testing.T, query, productID string) *ragclient.RetrieveResult {
		t.Helper()
		ctx, cancel := context.WithTimeout(context.Background(), seamDeadline)
		defer cancel()
		r, err := rag.Retrieve(ctx, query, 0, productID)
		if err != nil {
			t.Fatalf("Retrieve(%q, %q): %v", query, productID, err)
		}
		return r
	}
	byVector := func(t *testing.T, query string, vec []float32, productID string) *ragclient.RetrieveResult {
		t.Helper()
		ctx, cancel := context.WithTimeout(context.Background(), seamDeadline)
		defer cancel()
		r, err := rag.RetrieveWithVector(ctx, query, vec, 0, productID)
		if err != nil {
			t.Fatalf("RetrieveWithVector(%q, %q): %v", query, productID, err)
		}
		return r
	}

	for _, c := range []struct{ name, query, productID string }{
		{"power", powerQuery, ""},
		{"power-scoped", powerQuery, spliceDoc},
		{"policy", policyQuery, ""},
		{"policy-scoped", policyQuery, spliceDoc},
	} {
		c := c
		t.Run(c.name, func(t *testing.T) {
			text := byText(t, c.query, c.productID)
			vec := byVector(t, c.query, vectorOf(t, c.query), c.productID)
			for what, r := range map[string]*ragclient.RetrieveResult{"text path": text, "vector path": vec} {
				if err := checkAligned(r.ChunkIDs, r.Texts, oracle); err != nil {
					t.Fatalf("%s: %v", what, err)
				}
			}
			if !slices.Equal(text.ChunkIDs, vec.ChunkIDs) {
				t.Fatalf("chunk_ids differ: text %v, vector %v", text.ChunkIDs, vec.ChunkIDs)
			}
			if !slices.Equal(text.Texts, vec.Texts) {
				t.Fatalf("texts differ for the same chunk_ids %v", text.ChunkIDs)
			}
			if len(text.Scores) != len(vec.Scores) {
				t.Fatalf("%d scores by text, %d by vector", len(text.Scores), len(vec.Scores))
			}
			worst := 0.0
			for i := range text.Scores {
				worst = math.Max(worst, math.Abs(float64(text.Scores[i])-float64(vec.Scores[i])))
			}
			if worst > scoreTolerance {
				t.Fatalf("largest score difference %g exceeds %g: %v vs %v", worst, scoreTolerance, text.Scores, vec.Scores)
			}
			t.Logf("%s: %d chunks %v, largest score difference %g", c.name, len(vec.ChunkIDs), vec.ChunkIDs, worst)
		})
	}

	// The power question's text with the policy question's vector must return the policy question's chunks:
	// proof that the service searches with the vector, not with the text. The first assertion keeps it from
	// passing by accident when both questions retrieve the same chunks.
	t.Run("crossed", func(t *testing.T) {
		power := byText(t, powerQuery, "")
		policy := byText(t, policyQuery, "")
		if slices.Equal(power.ChunkIDs, policy.ChunkIDs) {
			t.Fatalf("the two questions retrieve the same chunks %v, so this check cannot tell text from vector", power.ChunkIDs)
		}
		crossed := byVector(t, powerQuery, vectorOf(t, policyQuery), "")
		if !slices.Equal(crossed.ChunkIDs, policy.ChunkIDs) {
			t.Fatalf("power text with the policy vector returned %v, want the policy question's %v (power's own: %v)",
				crossed.ChunkIDs, policy.ChunkIDs, power.ChunkIDs)
		}
		t.Logf("crossed: the policy vector decided the result %v", crossed.ChunkIDs)
	})
}
