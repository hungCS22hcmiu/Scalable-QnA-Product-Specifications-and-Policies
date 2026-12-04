package ragclient

import (
	"context"
	"errors"
	"io"

	"google.golang.org/grpc/codes"
	"google.golang.org/grpc/status"

	"github.com/hung/thesis/gateway/internal/ragpb"
)

// IsDeadline reports whether err is a gRPC DEADLINE_EXCEEDED status. The gateway sets a time limit on a call
// with a context; the server can report that deadline a moment before the client's own timer fires, so the
// caller cannot rely on its context alone to tell a limit that ran out from some other failure.
func IsDeadline(err error) bool {
	return status.Code(err) == codes.DeadlineExceeded
}

// AnswerResult is the terminal AnswerChunk's payload, accumulated from the stream.
type AnswerResult struct {
	Text           string
	SourceChunkIDs []string
	ModelUsed      string
	DatasetEpoch   uint64

	// NoAnswer is true when the model wrote the NO_ANSWER sentinel and Text is the service's fixed
	// fallback sentence (item 6.0a, interfaces.md B v0.37). The caller serves the text and never caches it.
	NoAnswer bool
}

// Answer calls the full miss path: retrieve + generate. Loops Recv() until io.EOF, keeping
// the chunk with Done == true as the result -- defensive against the interface allowing
// multiple chunks, even though this week's server sends exactly one (stream=false path only,
// SSE dropped by the scope reduction).
// retrievedChunkIDs, when non-empty, tells the service to ground generation on exactly these
// chunks instead of retrieving again (interfaces.md B v0.7). The caller has already
// retrieved for this query, so passing them turns a banded miss's two retrievals into one, and the
// one it removes is the one that re-embeds the query.
//
// Pass nil to let the service retrieve for itself; that path is unchanged.
//
// productID is optional (interfaces.md B v0.8): scopes the service's OWN fallback
// retrieval (used when retrievedChunkIDs is empty) the same way Retrieve's does. Has no effect
// when retrievedChunkIDs is non-empty, since the service does not search in that case at all.
//
// Answer sends no vector: the fallback retrieval embeds the query itself, as before v0.41.
func (c *Client) Answer(ctx context.Context, query string, topK uint32, retrievedChunkIDs []string, productID string) (*AnswerResult, error) {
	return c.AnswerWithVector(ctx, query, nil, topK, retrievedChunkIDs, productID)
}

// AnswerWithVector is Answer with the query's embedding attached (interfaces.md B v0.41, ADR-037).
// The service uses vec only for its fallback retrieval, when retrievedChunkIDs is empty; with ids
// it searches nothing and ignores vec. A nil or empty vec is the text path.
func (c *Client) AnswerWithVector(ctx context.Context, query string, vec []float32, topK uint32, retrievedChunkIDs []string, productID string) (*AnswerResult, error) {
	stream, err := c.rpc.Answer(ctx, &ragpb.AnswerRequest{
		Query:             query,
		TopK:              topK,
		RetrievedChunkIds: retrievedChunkIDs,
		ProductId:         productID,
		QueryEmbedding:    vec,
	})
	if err != nil {
		return nil, err
	}

	var result *AnswerResult
	for {
		chunk, err := stream.Recv()
		if err == io.EOF {
			break
		}
		if err != nil {
			return nil, err
		}
		if chunk.GetDone() {
			result = &AnswerResult{
				Text:           chunk.GetText(),
				SourceChunkIDs: chunk.GetSourceChunkIds(),
				ModelUsed:      chunk.GetModelUsed(),
				DatasetEpoch:   chunk.GetDatasetEpoch(),
				NoAnswer:       chunk.GetNoAnswer(),
			}
		}
	}
	if result == nil {
		return nil, errors.New("ragclient: Answer stream ended without a terminal chunk")
	}
	return result, nil
}
