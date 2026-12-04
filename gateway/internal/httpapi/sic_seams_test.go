package httpapi

// Test scaffolding for item 7.0a, semantic in-flight coalescing
// (docs/work/2026-12-03-semantic-coalescing/design.md, section 3 "Verification").
//
// harness_test.go may gain behaviour for a new seam, but this task does not edit it: the seams are
// WRAPPERS built from the harness's own fields, in a new file, so every strict check of the harness
// still runs. The wrapped fakeRAG still enforces top_k == 0 and records every call, and the wrapped
// fakeStore is the same store.
//
// The file uses only names that exist before the task (no SIC, Similar, Limits or DoAt), so it
// compiles on today's code and the two fail-first tests can run there.
//
//   - sicRAG: a Retrieve that can hang or be edited (epoch, chunk IDs, texts), and an Answer whose
//     text and NoAnswer flag a test can change.
//   - setEpoch and embedNear: the epoch source, and questions that are similar to each other.
//   - hangingEmbedder: an embedding server that never answers.
//   - slowStore and panicStore: a PutTier2 that is held, and one that panics.

import (
	"context"
	"net/http"
	"net/http/httptest"
	"sync"
	"sync/atomic"
	"testing"

	"google.golang.org/grpc"

	"github.com/hung/thesis/gateway/internal/cache"
	"github.com/hung/thesis/gateway/internal/embed"
	"github.com/hung/thesis/gateway/internal/ragpb"
)

// --- the RAG service ---------------------------------------------------------------------------

// sicRAG wraps the harness's fakeRAG. answerCalls, holdAnswers, onAnswer and answerAtEpoch still work
// through the wrapped value.
type sicRAG struct {
	*fakeRAG

	smu          sync.Mutex
	retrieveHook func(ctx context.Context) error
	retrieveEdit func(req *ragpb.RetrieveRequest, resp *ragpb.RetrieveResponse)
	wantText     string // empty means the text the wrapped service sends
	wantNoAnswer bool
}

var _ ragpb.RagServiceServer = (*sicRAG)(nil)

// Retrieve runs the hook first (a test can make it hang on ctx), then the wrapped Retrieve, then lets
// the test edit the response.
func (r *sicRAG) Retrieve(ctx context.Context, req *ragpb.RetrieveRequest) (*ragpb.RetrieveResponse, error) {
	r.smu.Lock()
	hook, edit := r.retrieveHook, r.retrieveEdit
	r.smu.Unlock()
	if hook != nil {
		if err := hook(ctx); err != nil {
			return nil, err
		}
	}
	resp, err := r.fakeRAG.Retrieve(ctx, req)
	if err != nil {
		return nil, err
	}
	if edit != nil {
		edit(req, resp)
	}
	return resp, nil
}

// Answer reads the wanted text and NoAnswer when it STARTS, so a call that began before a test changed
// them keeps the old values. It puts them on the chunk it sends, by wrapping the stream's Send.
func (r *sicRAG) Answer(req *ragpb.AnswerRequest, stream grpc.ServerStreamingServer[ragpb.AnswerChunk]) error {
	r.smu.Lock()
	text, noAnswer := r.wantText, r.wantNoAnswer
	r.smu.Unlock()
	return r.fakeRAG.Answer(req, &editedStream{ServerStreamingServer: stream, text: text, noAnswer: noAnswer})
}

type editedStream struct {
	grpc.ServerStreamingServer[ragpb.AnswerChunk]
	text     string
	noAnswer bool
}

func (s *editedStream) Send(c *ragpb.AnswerChunk) error {
	if s.text != "" {
		c.Text = s.text
	}
	if s.noAnswer {
		c.NoAnswer = true
	}
	return s.ServerStreamingServer.Send(c)
}

func (r *sicRAG) setRetrieveHook(hook func(ctx context.Context) error) {
	r.smu.Lock()
	defer r.smu.Unlock()
	r.retrieveHook = hook
}

func (r *sicRAG) setRetrieveEdit(edit func(req *ragpb.RetrieveRequest, resp *ragpb.RetrieveResponse)) {
	r.smu.Lock()
	defer r.smu.Unlock()
	r.retrieveEdit = edit
}

func (r *sicRAG) setAnswerText(text string) {
	r.smu.Lock()
	defer r.smu.Unlock()
	r.wantText = text
}

func (r *sicRAG) setNoAnswer(v bool) {
	r.smu.Lock()
	defer r.smu.Unlock()
	r.wantNoAnswer = v
}

// useSICRAG builds a sicRAG around the harness's fakeRAG and installs it with useRAG. Call it between
// asks, never during one.
func (hs *harness) useSICRAG(t *testing.T) *sicRAG {
	t.Helper()
	r := &sicRAG{fakeRAG: hs.rag}
	hs.useRAG(t, r)
	return r
}

// --- the epoch and the vectors -----------------------------------------------------------------

// setEpoch sets the epoch a fakeEpoch reports, under its lock.
func setEpoch(src *fakeEpoch, v uint64) {
	src.mu.Lock()
	defer src.mu.Unlock()
	src.v = v
}

// embedNear gives each question toward(dir, <its own fresh direction>, 0.97), so any two of them have
// a cosine of about 0.94, above tau. dir must be a direction no other vector of the test uses.
func (hs *harness) embedNear(dir int, questions ...string) {
	hs.mu.Lock()
	defer hs.mu.Unlock()
	for _, q := range questions {
		hs.embedder.learn(q, toward(dir, hs.nextFresh, 0.97))
		hs.nextFresh++
	}
}

// hangingEmbedder replaces the handler's embedder with a server that answers only when its request's
// context ends or the test ends. The test's own end is what lets the harness's cleanup join every Ask.
func hangingEmbedder(t *testing.T, hs *harness) {
	t.Helper()
	done := make(chan struct{})
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		select {
		case <-r.Context().Done():
		case <-done:
		}
		http.Error(w, "hanging embedder: gave up", http.StatusInternalServerError)
	}))
	hs.h.Embed = embed.New(srv.URL, embed.Model)
	t.Cleanup(func() {
		close(done)
		srv.Close()
	})
}

// --- the cache ---------------------------------------------------------------------------------

// slowStore holds PutTier2 until release is called, or the test ends.
type slowStore struct {
	*fakeStore
	gate chan struct{}
	once sync.Once
	held atomic.Int32 // PutTier2 calls waiting right now
}

func newSlowStore(t *testing.T, fs *fakeStore) *slowStore {
	t.Helper()
	s := &slowStore{fakeStore: fs, gate: make(chan struct{})}
	t.Cleanup(s.release)
	return s
}

func (s *slowStore) release() { s.once.Do(func() { close(s.gate) }) }

func (s *slowStore) PutTier2(ctx context.Context, e cache.Tier2Entry, vec []float32) error {
	s.held.Add(1)
	<-s.gate
	s.held.Add(-1)
	return s.fakeStore.PutTier2(ctx, e, vec)
}

// panicStore panics in its first PutTier2 and behaves as the wrapped store afterwards.
type panicStore struct {
	*fakeStore
	once sync.Once
}

func (s *panicStore) PutTier2(ctx context.Context, e cache.Tier2Entry, vec []float32) error {
	first := false
	s.once.Do(func() { first = true })
	if first {
		panic("panicStore: PutTier2")
	}
	return s.fakeStore.PutTier2(ctx, e, vec)
}

var (
	_ cacheStore = (*slowStore)(nil)
	_ cacheStore = (*panicStore)(nil)
)
