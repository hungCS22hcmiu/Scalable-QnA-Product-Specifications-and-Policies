// Package catalog is a read-only view of the ingested corpus, and it exists for ONE reason:
// the demo UI needs a product list to render (the demo UI contract).
//
// ⚠️ Nothing here is on a measured path. It is never called by POST /ask, it holds no cache, and
// it makes no reuse decision. If that ever stops being true, this package is in the wrong place:
// the corpus index belongs to the Python service (rag/src/rag/store.py owns its schema), and this
// is a deliberate read across that boundary, justified only by being demo-only and read-only.
//
// It is NOT in cache/ on purpose. cache/ owns the answer cache -- idx:cache, t1:, t2: -- and
// mixing a corpus reader into it would make "which index does this touch?" a question you have to
// read the function body to answer (docs/architecture.md §2).
package catalog

import (
	"context"
	"errors"
	"sort"
	"strconv"
	"strings"

	"github.com/redis/go-redis/v9"
)

// corpusIndex and the kind tag mirror rag/src/rag/store.py's build_schema(). They are duplicated
// rather than shared because the two services have no common config; if the Python schema changes
// its index name or drops the `kind` tag, this returns an empty list rather than an error, so the
// UI shows an empty catalogue and the cause is not obvious. Nothing checks this at start-up: main.go
// only builds the catalog, so an empty product list is the only sign.
const (
	corpusIndex = "idx:corpus"
	kindProduct = "product"
	kindPolicy  = "policy"
)

// maxProducts bounds the scan. The frozen corpus is ~150 documents (data-card.md §1) and each may
// yield several chunks, so this is generous headroom rather than a paging strategy -- a demo UI
// listing more than this would be unusable anyway.
const maxProducts = 2000

// ErrNotFound is returned by Document for a doc_id that is not in the corpus.
var ErrNotFound = errors.New("catalog: document not found")

// Catalog reads product documents out of the corpus index.
type Catalog struct {
	rdb *redis.Client
}

func New(rdb *redis.Client) *Catalog {
	return &Catalog{rdb: rdb}
}

// Product is one corpus document, not one chunk. The distinction matters: a document is chunked
// into several vectors and each carries the same doc_id, so the search below returns one row per
// CHUNK and this collapses them.
type Product struct {
	DocID    string `json:"doc_id"`
	Title    string `json:"title"`
	Category string `json:"category"`
}

// Products lists every product document in the corpus, sorted by category then title so the UI
// renders in a stable order across reloads.
func (c *Catalog) Products(ctx context.Context) ([]Product, error) {
	res, err := c.rdb.FTSearchWithArgs(ctx, corpusIndex, "@kind:{"+kindProduct+"}",
		&redis.FTSearchOptions{
			DialectVersion: 2,
			LimitOffset:    0,
			Limit:          maxProducts,
			// Deliberately NOT returning `text` or `vector`: text is the full chunk body and the
			// vector is a multi-kilobyte blob, neither of which a product list renders.
			Return: []redis.FTSearchReturn{
				{FieldName: "doc_id"},
				{FieldName: "title"},
				{FieldName: "category"},
			},
		}).Result()
	if err != nil {
		return nil, err
	}

	seen := make(map[string]Product, len(res.Docs))
	for _, d := range res.Docs {
		docID := d.Fields["doc_id"]
		if docID == "" {
			continue
		}
		// First chunk wins. Every chunk of a document carries identical doc_id/title/category
		// metadata (rag/src/rag/ingest.py), so this is a de-duplication rather than a choice.
		if _, ok := seen[docID]; !ok {
			seen[docID] = Product{
				DocID:    docID,
				Title:    d.Fields["title"],
				Category: d.Fields["category"],
			}
		}
	}

	out := make([]Product, 0, len(seen))
	for _, p := range seen {
		out = append(out, p)
	}
	sort.Slice(out, func(i, j int) bool {
		if out[i].Category != out[j].Category {
			return out[i].Category < out[j].Category
		}
		return out[i].Title < out[j].Title
	})
	return out, nil
}

// Chunk is one stored piece of a document, as the product page shows it.
type Chunk struct {
	ChunkID string `json:"chunk_id"`
	Ordinal int    `json:"ordinal"`
	Text    string `json:"text"`
}

// Doc is one corpus document with its chunks in order. It backs the product page, where a tester
// reads what the store knows and checks an answer by eye. Kind is "product" or "policy".
type Doc struct {
	DocID    string  `json:"doc_id"`
	Title    string  `json:"title"`
	Category string  `json:"category"`
	Kind     string  `json:"kind"`
	Chunks   []Chunk `json:"chunks"`
}

var docFields = []redis.FTSearchReturn{
	{FieldName: "doc_id"},
	{FieldName: "title"},
	{FieldName: "category"},
	{FieldName: "kind"},
	{FieldName: "chunk_id"},
	{FieldName: "ordinal"},
	{FieldName: "text"},
}

// Document returns one document with all its chunks. An unknown doc_id gives ErrNotFound.
func (c *Catalog) Document(ctx context.Context, docID string) (Doc, error) {
	rows, err := c.rows(ctx, "@doc_id:{"+escapeTag(docID)+"}")
	if err != nil {
		return Doc{}, err
	}
	docs := groupDocs(rows)
	if len(docs) == 0 {
		return Doc{}, ErrNotFound
	}
	return docs[0], nil
}

// Policies returns every policy document of a category, sorted by doc ID.
func (c *Catalog) Policies(ctx context.Context, category string) ([]Doc, error) {
	rows, err := c.rows(ctx, "@kind:{"+kindPolicy+"} @category:{"+escapeTag(category)+"}")
	if err != nil {
		return nil, err
	}
	return groupDocs(rows), nil
}

func (c *Catalog) rows(ctx context.Context, query string) ([]map[string]string, error) {
	res, err := c.rdb.FTSearchWithArgs(ctx, corpusIndex, query, &redis.FTSearchOptions{
		DialectVersion: 2,
		LimitOffset:    0,
		Limit:          maxProducts,
		Return:         docFields,
	}).Result()
	if err != nil {
		return nil, err
	}
	rows := make([]map[string]string, 0, len(res.Docs))
	for _, d := range res.Docs {
		rows = append(rows, d.Fields)
	}
	return rows, nil
}

// groupDocs turns one-row-per-chunk search rows into documents: chunks sorted by ordinal, documents
// sorted by doc ID. Pure, so it is tested without Redis. Rows without a doc_id are skipped.
func groupDocs(rows []map[string]string) []Doc {
	byID := map[string]*Doc{}
	for _, r := range rows {
		id := r["doc_id"]
		if id == "" {
			continue
		}
		d, ok := byID[id]
		if !ok {
			d = &Doc{DocID: id, Title: r["title"], Category: r["category"], Kind: r["kind"], Chunks: []Chunk{}}
			byID[id] = d
		}
		n, _ := strconv.Atoi(r["ordinal"])
		d.Chunks = append(d.Chunks, Chunk{ChunkID: r["chunk_id"], Ordinal: n, Text: r["text"]})
	}
	out := make([]Doc, 0, len(byID))
	for _, d := range byID {
		sort.SliceStable(d.Chunks, func(i, j int) bool { return d.Chunks[i].Ordinal < d.Chunks[j].Ordinal })
		out = append(out, *d)
	}
	sort.Slice(out, func(i, j int) bool { return out[i].DocID < out[j].DocID })
	return out
}

// escapeTag escapes a TAG value for a RediSearch query: "-" and "|" are query syntax, so an
// unescaped doc ID matches nothing. A private copy of cache's helper, because catalog must not
// import cache.
func escapeTag(v string) string {
	var b strings.Builder
	b.Grow(len(v) * 2)
	for _, r := range v {
		if !(r >= 'a' && r <= 'z' || r >= 'A' && r <= 'Z' || r >= '0' && r <= '9' || r == '_') {
			b.WriteByte('\\')
		}
		b.WriteRune(r)
	}
	return b.String()
}
