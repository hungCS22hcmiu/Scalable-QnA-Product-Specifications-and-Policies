package catalog

import "testing"

func TestGroupDocsOrdersChunksAndDocs(t *testing.T) {
	rows := []map[string]string{
		{"doc_id": "policy-return-b", "title": "B", "category": "phones", "kind": "policy", "chunk_id": "policy-return-b#chunk-1", "ordinal": "1", "text": "b1"},
		{"doc_id": "policy-return-a", "title": "A", "category": "phones", "kind": "policy", "chunk_id": "policy-return-a#chunk-0", "ordinal": "0", "text": "a0"},
		{"doc_id": "policy-return-b", "title": "B", "category": "phones", "kind": "policy", "chunk_id": "policy-return-b#chunk-0", "ordinal": "0", "text": "b0"},
		{"doc_id": "", "chunk_id": "skipped"},
	}
	docs := groupDocs(rows)
	if len(docs) != 2 || docs[0].DocID != "policy-return-a" || docs[1].DocID != "policy-return-b" {
		t.Fatalf("docs not grouped and sorted by doc ID: %+v", docs)
	}
	b := docs[1]
	if len(b.Chunks) != 2 || b.Chunks[0].Ordinal != 0 || b.Chunks[1].Ordinal != 1 || b.Chunks[0].Text != "b0" {
		t.Fatalf("chunks not sorted by ordinal: %+v", b.Chunks)
	}
	if b.Title != "B" || b.Category != "phones" || b.Kind != "policy" {
		t.Fatalf("metadata lost: %+v", b)
	}
}

func TestGroupDocsEmpty(t *testing.T) {
	if got := groupDocs(nil); got == nil || len(got) != 0 {
		t.Fatalf("want empty non-nil slice, got %#v", got)
	}
}

func TestEscapeTag(t *testing.T) {
	cases := map[string]string{
		"product-phones-03": `product\-phones\-03`,
		"policy_return":     "policy_return",
		"a|b":               `a\|b`,
		"policy-return-x#1": `policy\-return\-x\#1`,
	}
	for in, want := range cases {
		if got := escapeTag(in); got != want {
			t.Errorf("escapeTag(%q) = %q, want %q", in, got, want)
		}
	}
}
