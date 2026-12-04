package httpapi

// The four time limits of item 7.0a (docs/work/2026-12-03-semantic-coalescing/design.md, condition 10).
// A call that never answers must not hold a request, or the only permit, for minutes.

import (
	"context"
	"errors"
	"time"

	"github.com/hung/thesis/gateway/internal/ragclient"
)

// Limits are the time limits of one request. Zero means no limit, so the zero value is today's path.
type Limits struct {
	Embed    time.Duration // gateway -> Ollama: the question's embedding
	Retrieve time.Duration // gateway -> RAG service: the retrieval
	Answer   time.Duration // gateway -> RAG service: one generation (Ollama's own request is closed when it ends)
	SICWait  time.Duration // a SIC follower: all its waits together
}

// DefaultLimits are the values ADR-040 records. The first three are on in the demo (RUN_ID unset) and off in a
// measured run unless TIME_LIMITS=on (cmd/gateway); the SIC wait does not depend on that switch.
var DefaultLimits = Limits{
	Embed:    5 * time.Second,
	Retrieve: 15 * time.Second,
	Answer:   30 * time.Second,
	SICWait:  20 * time.Second,
}

// withLimit is context.WithTimeout that does nothing for a zero limit.
func withLimit(ctx context.Context, d time.Duration) (context.Context, context.CancelFunc) {
	if d <= 0 {
		return ctx, func() {}
	}
	return context.WithTimeout(ctx, d)
}

// limitRanOut reports whether err is the limit's own doing: a limit was set, the request's own context
// (parent) is still alive, and either the limited context passed its DEADLINE or the call failed with a gRPC
// deadline status (the server can report it a moment before the client's own timer). "Has ended" is not
// enough: the callers cancel the limited context before they ask, so an ordinary failure would read as a
// time limit. A client that left is never a time limit: it is filed as ABANDONED, and the request's context
// says so.
func limitRanOut(parent, limited context.Context, d time.Duration, err error) bool {
	if err == nil || d <= 0 || parent.Err() != nil {
		return false
	}
	return errors.Is(limited.Err(), context.DeadlineExceeded) || ragclient.IsDeadline(err)
}

// errAnswerLimit is the error of a generation whose time limit ran out. It deliberately wraps NO context
// error, so Ask files it as a failed generation (502) for the leader and for every request that shared its
// run, never as a client that left.
var errAnswerLimit = errors.New("generation: the answer time limit ran out")

// TimeLimitsName is "on" when the embedding, retrieval and answer limits are set and "off" when none is, for
// cmd/gateway's start line, read back from the handler. A run with the limits on shows it there.
func (h *Handler) TimeLimitsName() string {
	if h.Limits.Embed > 0 || h.Limits.Retrieve > 0 || h.Limits.Answer > 0 {
		return "on"
	}
	return "off"
}
