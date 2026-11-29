package ragclient

import (
	"context"
	"testing"
)

// The vector the gateway embedded must reach the wire request unchanged (interfaces.md B v0.41,
// ADR-037). A vector dropped or altered here is silent: the service would embed again, or search
// with another question's vector, and every answer would still look right.

func testVector() []float32 {
	v := make([]float32, 768)
	for i := range v {
		v[i] = float32(i) / 1000
	}
	return v
}

func sameVector(t *testing.T, got, want []float32) {
	t.Helper()
	if len(got) != len(want) {
		t.Fatalf("query_embedding has %d values, want %d", len(got), len(want))
	}
	for i := range want {
		if got[i] != want[i] {
			t.Fatalf("query_embedding[%d] = %v, want %v", i, got[i], want[i])
		}
	}
}

func TestRetrieveWithVectorSendsTheVector(t *testing.T) {
	fake := &fakeRagServiceClient{}
	c := &Client{rpc: fake}
	vec := testVector()

	if _, err := c.RetrieveWithVector(context.Background(), "q", vec, 5, "product-laptops-02"); err != nil {
		t.Fatalf("RetrieveWithVector returned error: %v", err)
	}
	sameVector(t, fake.lastRetrieveReq.GetQueryEmbedding(), vec)
	if got := fake.lastRetrieveReq.GetProductId(); got != "product-laptops-02" {
		t.Fatalf("ProductId = %q, want product-laptops-02", got)
	}

	// nil is the text path: an empty field on the wire.
	if _, err := c.RetrieveWithVector(context.Background(), "q", nil, 5, ""); err != nil {
		t.Fatalf("RetrieveWithVector(nil) returned error: %v", err)
	}
	if n := len(fake.lastRetrieveReq.GetQueryEmbedding()); n != 0 {
		t.Fatalf("a nil vector sent %d values, want none", n)
	}
}

func TestRetrieveSendsNoVector(t *testing.T) {
	fake := &fakeRagServiceClient{}
	c := &Client{rpc: fake}

	if _, err := c.Retrieve(context.Background(), "q", 5, "product-laptops-02"); err != nil {
		t.Fatalf("Retrieve returned error: %v", err)
	}
	if n := len(fake.lastRetrieveReq.GetQueryEmbedding()); n != 0 {
		t.Fatalf("Retrieve sent %d vector values, want none", n)
	}
}

func TestAnswerWithVectorSendsTheVector(t *testing.T) {
	fake := &fakeAnswerClient{}
	c := &Client{rpc: fake}
	vec := testVector()

	if _, err := c.AnswerWithVector(context.Background(), "q", vec, 5, nil, "product-laptops-02"); err != nil {
		t.Fatalf("AnswerWithVector returned error: %v", err)
	}
	sameVector(t, fake.lastAnswerReq.GetQueryEmbedding(), vec)
	if got := fake.lastAnswerReq.GetProductId(); got != "product-laptops-02" {
		t.Fatalf("ProductId = %q, want product-laptops-02", got)
	}

	if _, err := c.AnswerWithVector(context.Background(), "q", nil, 5, []string{"a#chunk-0"}, ""); err != nil {
		t.Fatalf("AnswerWithVector(nil) returned error: %v", err)
	}
	if n := len(fake.lastAnswerReq.GetQueryEmbedding()); n != 0 {
		t.Fatalf("a nil vector sent %d values, want none", n)
	}
}

func TestAnswerSendsNoVector(t *testing.T) {
	fake := &fakeAnswerClient{}
	c := &Client{rpc: fake}

	if _, err := c.Answer(context.Background(), "q", 5, nil, "product-laptops-02"); err != nil {
		t.Fatalf("Answer returned error: %v", err)
	}
	if n := len(fake.lastAnswerReq.GetQueryEmbedding()); n != 0 {
		t.Fatalf("Answer sent %d vector values, want none", n)
	}
}
