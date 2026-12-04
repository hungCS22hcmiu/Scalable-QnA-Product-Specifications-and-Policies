package cache

import (
	"context"
	"fmt"
	"testing"

	"github.com/hung/thesis/gateway/internal/testredis"
)

// Item 7.0a, done condition 6(b) (docs/work/2026-12-03-semantic-coalescing/design.md, unknown U1).
//
// A SIC follower looks in Tier 2 the moment its leader's PutTier2 has returned. If Redis did not make a new
// entry searchable at once, the follower would find nothing and run the LLM, and SIC would look useless with
// no error anywhere. The claim: right after PutTier2 returns, a search in the entry's namespace finds it.
// 200 times out of 200, on the throwaway Redis of `make test-go`.
func TestAnEntryIsSearchableTheMomentPutTier2Returns(t *testing.T) {
	rdb := testredis.Client(t, 0)
	s := NewStore(rdb, 768)
	ctx := context.Background()
	dropCacheIndexAtEnd(t, rdb)
	if err := s.EnsureCacheIndex(ctx); err != nil {
		t.Fatalf("EnsureCacheIndex: %v", err)
	}

	const rounds = 200
	found := 0
	for i := 0; i < rounds; i++ {
		id := fmt.Sprintf("visible-%03d", i)
		ns := "ns-" + id
		vec := unit(768, i%700)
		if err := s.PutTier2(ctx, Tier2Entry{
			EntryID: id, QueryText: "q " + id, Answer: "a", SourceChunkIDs: []string{"product-x#chunk-0"},
			T1Key: "t1:" + id, DatasetEpoch: 1, Namespace: ns, Lane: "SPEC", ProductID: "product-x",
		}, vec); err != nil {
			t.Fatalf("PutTier2 %s: %v", id, err)
		}
		got, err := s.NearestTier2InNamespace(ctx, vec, ns, 1)
		if err != nil {
			t.Fatalf("NearestTier2InNamespace %s: %v", id, err)
		}
		if len(got) == 1 && got[0].Entry.EntryID == id {
			found++
		}
	}
	if found != rounds {
		t.Fatalf("a search right after PutTier2 found the new entry %d times out of %d, want %d: "+
			"a SIC follower would miss the leader's answer (design.md U1)", found, rounds, rounds)
	}
}
