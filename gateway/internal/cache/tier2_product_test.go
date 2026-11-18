package cache

import (
	"context"
	"math"
	"strings"
	"testing"

	"github.com/hung/thesis/gateway/internal/testredis"
)

// Item 6.0, done condition 7 (docs/work/2026-11-17-config-selection/): configuration 3' searches "the nearest
// entry of the same product_id". That needs product_id on every t2: record and in idx:cache as a TAG. Two silent
// failures are pinned here, both on the throwaway server of `make test-go` (DB 0, where the search module's index
// lives):
//
//   - the filter must be exact and escaped: a product id holds "-", which is query syntax, and an id that is a
//     prefix of another ("product-kettle-01" and "product-kettle-011") must not match it;
//   - an idx:cache made before this item has no product_id field, EnsureCacheIndex cannot add one ("already
//     exists"), and a 3' search would then return nothing with no error. CheckCacheIndex turns that into an error
//     the gateway stops on.

// unit returns the unit vector along direction i, and tilted(i, j, cos) a unit vector whose cosine with it is cos.
func unit(dim, i int) []float32 {
	v := make([]float32, dim)
	v[i] = 1
	return v
}

func tilted(dim, i, j int, cos float64) []float32 {
	v := make([]float32, dim)
	v[i] = float32(cos)
	v[j] = float32(math.Sqrt(1 - cos*cos))
	return v
}

func TestNearestTier2ForProductReturnsOnlyThatProduct(t *testing.T) {
	rdb := testredis.Client(t, 0)
	s := NewStore(rdb, 768)
	ctx := context.Background()
	dropCacheIndexAtEnd(t, rdb)

	write := func(id, productID string, vec []float32) {
		t.Helper()
		if err := s.PutTier2(ctx, Tier2Entry{
			EntryID: id, QueryText: "q " + id, Answer: "a", SourceChunkIDs: []string{"product-x#chunk-0"},
			T1Key: "t1:" + id, DatasetEpoch: 1, Namespace: "ns-" + id, Lane: "SPEC", ProductID: productID,
		}, vec); err != nil {
			t.Fatalf("PutTier2 %s: %v", id, err)
		}
	}
	// The headphones entry is an exact match for the query vector (similarity 1); the kettle ones are at 0.9.
	// So a search that ignored the product would return the headphones entry for a kettle query.
	write("hp1", "product-headphones-03", unit(768, 0))
	write("ke1", "product-kettle-01", tilted(768, 0, 1, 0.90))
	write("ke2", "product-kettle-01", tilted(768, 0, 2, 0.80))
	write("kl1", "product-kettle-011", tilted(768, 0, 3, 0.95)) // an id the kettle id is a prefix of
	write("none1", "", tilted(768, 0, 4, 0.99))                 // an entry that carries no product
	if err := s.EnsureCacheIndex(ctx); err != nil {
		t.Fatalf("EnsureCacheIndex: %v", err)
	}
	query := unit(768, 0)

	// The whole-cache search sees the headphones entry first: the contrast that makes the rest mean something.
	all, err := s.NearestTier2(ctx, query, 1)
	if err != nil || len(all) != 1 || all[0].Entry.EntryID != "hp1" {
		t.Fatalf("NearestTier2 = %+v, %v; want the headphones entry hp1 first", all, err)
	}
	if all[0].Entry.ProductID != "product-headphones-03" {
		t.Errorf("the candidate's ProductID = %q, want product-headphones-03: nearest() does not return the field", all[0].Entry.ProductID)
	}

	// A product id with "-": only that product's entries, nearest first, and none of the others, whatever their similarity.
	got, err := s.NearestTier2ForProduct(ctx, query, "product-kettle-01", 5)
	if err != nil {
		t.Fatalf("NearestTier2ForProduct: %v", err)
	}
	if len(got) != 2 || got[0].Entry.EntryID != "ke1" || got[1].Entry.EntryID != "ke2" {
		ids := []string{}
		for _, c := range got {
			ids = append(ids, c.Entry.EntryID+"/"+c.Entry.ProductID)
		}
		t.Fatalf("product-kettle-01 returned %v, want [ke1 ke2] only (not hp1, not kl1 of product-kettle-011, not the entry with no product)", ids)
	}
	if got[0].Entry.ProductID != "product-kettle-01" || math.Abs(got[0].Similarity-0.90) > 1e-4 {
		t.Errorf("first candidate: product %q similarity %.5f, want product-kettle-01 at 0.90", got[0].Entry.ProductID, got[0].Similarity)
	}

	// k = 1 is what the handler asks for: the nearest of the product, not the nearest overall.
	one, err := s.NearestTier2ForProduct(ctx, query, "product-kettle-01", 1)
	if err != nil || len(one) != 1 || one[0].Entry.EntryID != "ke1" {
		t.Errorf("k=1 for product-kettle-01 = %+v, %v; want ke1", one, err)
	}

	// The longer id is found under its own name and not under the shorter one.
	long, err := s.NearestTier2ForProduct(ctx, query, "product-kettle-011", 5)
	if err != nil || len(long) != 1 || long[0].Entry.EntryID != "kl1" {
		t.Errorf("product-kettle-011 returned %+v, %v; want only kl1", long, err)
	}

	// An unknown product has no candidate: not an error, and not the whole cache.
	if none, err := s.NearestTier2ForProduct(ctx, query, "product-unknown-99", 5); err != nil || len(none) != 0 {
		t.Errorf("an unknown product returned %+v, %v; want nothing", none, err)
	}

	// The empty id is UNMATCHABLE, never a wildcard, and never reaches Redis: a nil store would panic if it did.
	// The entry that carries no product is therefore never served by an empty product id either.
	var nilStore *Store
	if got, err := nilStore.NearestTier2ForProduct(nil, nil, "", 1); err != nil || got != nil {
		t.Errorf("an empty product id: got %v, %v; want nil, nil with no Redis call", got, err)
	}
	if got, err := s.NearestTier2ForProduct(ctx, query, "", 5); err != nil || got != nil {
		t.Errorf("an empty product id on a live store: got %v, %v; want nil, nil", got, err)
	}
}

func TestPutTier2StoresProductID(t *testing.T) {
	rdb := testredis.Client(t, 0)
	s := NewStore(rdb, 768)
	ctx := context.Background()
	if err := s.PutTier2(ctx, Tier2Entry{
		EntryID: "p1", QueryText: "q", Answer: "a", SourceChunkIDs: []string{"product-x#chunk-0"},
		T1Key: "t1:p1", DatasetEpoch: 1, Namespace: "ns", Lane: "SPEC", ProductID: "product-kettle-01",
	}, unit(768, 0)); err != nil {
		t.Fatal(err)
	}
	if got := rdb.HGet(ctx, "t2:p1", "product_id").Val(); got != "product-kettle-01" {
		t.Errorf("the t2:p1 hash holds product_id %q, want product-kettle-01", got)
	}
}

// createCacheIndexWithoutProductID makes idx:cache as it was before item 6.0: every field but product_id.
func createCacheIndexWithoutProductID(t *testing.T, s *Store) {
	t.Helper()
	if err := s.rdb.Do(context.Background(), "FT.CREATE", CacheIndexName, "ON", "HASH", "PREFIX", "1", tier2KeyPrefix, "SCHEMA",
		vectorFieldName, "VECTOR", "FLAT", "6", "TYPE", "FLOAT32", "DIM", "768", "DISTANCE_METRIC", "COSINE",
		"query_text", "TEXT", "t1_key", "TAG", "dataset_epoch", "NUMERIC", "namespace", "TAG", "lane", "TAG").Err(); err != nil {
		t.Fatalf("raw FT.CREATE of the old schema: %v", err)
	}
}

func TestCheckCacheIndexPassesOnTheNewIndexAndFailsOnAnOldOne(t *testing.T) {
	rdb := testredis.Client(t, 0)
	s := NewStore(rdb, 768)
	ctx := context.Background()
	dropCacheIndexAtEnd(t, rdb)

	// An index made before item 6.0.
	createCacheIndexWithoutProductID(t, s)
	err := s.CheckCacheIndex(ctx)
	if err == nil {
		t.Fatal("CheckCacheIndex passed on an idx:cache with no product_id field: a 3' search would return nothing, with no error")
	}
	for _, want := range []string{"product_id", "redis-cli FT.DROPINDEX idx:cache", "without DD"} {
		if !strings.Contains(err.Error(), want) {
			t.Errorf("the error %q does not contain %q: it must name the field and the fix", err, want)
		}
	}

	// EnsureCacheIndex does not repair it: "already exists" is not an error, and it adds no field. This is why
	// the gateway checks, and what the first half of the test would otherwise hide.
	if err := s.EnsureCacheIndex(ctx); err != nil {
		t.Fatalf("EnsureCacheIndex on an existing old index: %v", err)
	}
	if err := s.CheckCacheIndex(ctx); err == nil {
		t.Fatal("after EnsureCacheIndex the old index passed CheckCacheIndex: EnsureCacheIndex must not be what makes it pass")
	}

	// Dropped (no DD) and created by the new code, it passes.
	if err := rdb.FTDropIndex(ctx, CacheIndexName).Err(); err != nil {
		t.Fatalf("FT.DROPINDEX: %v", err)
	}
	if err := s.EnsureCacheIndex(ctx); err != nil {
		t.Fatalf("EnsureCacheIndex on a fresh server: %v", err)
	}
	if err := s.CheckCacheIndex(ctx); err != nil {
		t.Errorf("CheckCacheIndex on the index EnsureCacheIndex made: %v", err)
	}

	// No index at all is an error too, not a pass.
	if err := rdb.FTDropIndex(ctx, CacheIndexName).Err(); err != nil {
		t.Fatalf("FT.DROPINDEX: %v", err)
	}
	if err := s.CheckCacheIndex(ctx); err == nil {
		t.Error("CheckCacheIndex passed with no idx:cache at all")
	}
}
