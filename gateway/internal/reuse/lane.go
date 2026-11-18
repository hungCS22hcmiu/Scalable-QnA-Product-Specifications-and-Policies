package reuse

import (
	"math"
	"strings"
)

// Two-lane cache namespacing -- EXPERIMENT.
//
// The idea this file tests: a RAG answer's own grounding says what cache namespace it belongs
// in, and the right namespace is NOT the same for every question.
//
//   - A question grounded in PRODUCT chunks ("what is the battery life of X") is answerable only
//     for X. Its namespace is the product. This is the namespace scoping production semantic
//     caches already do per tenant.
//   - A question grounded in POLICY chunks ("how long do I have to return X") is answered from
//     the policy, but the answer can name the product it was written for. Its namespace is the
//     policy AND the product (ADR-024, 2026-11-10): "{policy_doc}@{product_id}". Sharing one
//     entry across every product the policy governs saved capacity, and cost wrong answers: a
//     POLICY entry written for one product was served to another, naming the first one's brand,
//     and the support gate passed it. Scoping by product stores one entry per product per
//     policy, and that is the price. With no product_id the namespace is the policy document.
//
//   - A question grounded in BOTH ("how long is the warranty on the EarBuds Pop 3, and what is
//     its battery life") belongs to neither namespace. data-card.md 2 pre-registers it as
//     stratum D and calls it impossible in dev-v0, because it needs the product<->policy join
//     key of the v1 corpus model requirement 1. It is LaneMixed here, and its namespace is the PAIR of both
//     documents -- neither alone is sufficient, as a measured false hit showed. See Namespace.
//
// Which lane a question is in is READ FROM THE GROUNDING, never predicted from the query text.
// That distinction is the point: a classifier's error would become a false-hit cause with no
// bucket in the evaluation's two-cause split, charged to the reuse rule -- the exact
// reason the bypass classifier was dropped. A prefix count cannot be wrong about what
// retrieval returned.
//
// Measured on dev-v0 2026-09-06, 10 spec + 10 policy questions: PolicyFraction was 0.00 for
// every spec question and 0.40-0.80 for every policy question. Separation was total. Small
// sample, one corpus, not citable.
//
// This package stays free of Redis, gRPC and HTTP (architecture.md 2), so everything here is a
// pure function over chunk IDs.

// Lane is which regime a question falls in, decided by its grounding.
type Lane string

const (
	LaneSpec   Lane = "SPEC"
	LanePolicy Lane = "POLICY"

	// LaneMixed is stratum D of data-card.md 2: a question whose grounding SPANS product and
	// policy ("how long is the warranty on the EarBuds Pop 3 and what is its battery life").
	//
	// It exists because a single-key namespace is unsound for such a question, not merely
	// imprecise. Forced into LanePolicy it takes the rank-1 policy doc as its namespace and
	// DROPS the product entirely -- so the same mixed question about a different product shares
	// a namespace and is served the wrong spec half. That is a false hit the two-lane rule
	// CREATES and the containment rule does not have, because containment scores the whole
	// grounding set and so covers both document kinds without any lane at all.
	//
	// Its namespace is therefore the PAIR (product, policy) rather than either alone. See
	// Namespace and DecideLane.
	//
	// ADR-024 (2026-11-10): the paragraph above describes the POLICY lane before ADR-024. With a
	// product_id, a POLICY namespace keeps the product ({policy_doc}@{product_id}), so the
	// cross-product case it names no longer arises for a request that carries one. It still holds
	// without a product_id. What is left of MIXED's effect is mostly lane separation.
	LaneMixed Lane = "MIXED"
)

// Chunk IDs are `{doc_id}#chunk-{ordinal}` (interfaces.md C) and doc_id carries the kind as a
// prefix.
//
// The prefix is REQUIRED by interfaces.md C as of v0.6, checked at corpus-freeze time
// by data-card.md 7's gate G4, and enforced at ingestion by rag/src/rag/ingest.py:record_kind().
// It was an unstated convention until then, which mattered: a corpus without it classifies every
// question into the spec lane SILENTLY, with the lane machinery reporting plausible values.
const (
	policyPrefix  = "policy-"
	productPrefix = "product-"
)

// PolicyFraction is the share of a grounding set that is policy-grounded. It is the lane
// selector and nothing else: it is a property of ONE answer's provenance, never a comparison
// between two.
//
// That is why it survives a condition which defeats comparing two groundings: when the corpus
// holds fewer policy chunks than top_k, every policy question retrieves nearly the whole policy
// set, so containment between two policy questions saturates at ~1 and carries no information
// (measured on dev-v0: 4 policy chunks, top_k=5). A single set's COMPOSITION is unaffected by
// that -- spec questions still retrieve zero policy chunks.
func PolicyFraction(chunkIDs []string) float64 {
	if len(chunkIDs) == 0 {
		return 0
	}
	n := 0
	for _, id := range chunkIDs {
		if strings.HasPrefix(id, policyPrefix) {
			n++
		}
	}
	return float64(n) / float64(len(chunkIDs))
}

// The two pinned lane bands (ADR-016). The MIXED lane is an on/off arm, not a swept parameter:
// neither bound is tuned, and a run uses exactly one of the two bands below.
const (
	PinnedLo   = 0.20 // ADR-016: sigma_lo in both arms, and sigma_hi of the off arm
	PinnedHiOn = 0.60 // ADR-016: sigma_hi of the on arm
)

// LaneBand is the lane selector, widened from one sigma to two so LaneMixed has somewhere to
// live. ADR-016 pins two bands and treats the MIXED lane as an on/off arm: neither bound is swept.
//
//	policy_frac >= Hi           -> POLICY
//	Lo <= policy_frac < Hi      -> MIXED
//	policy_frac <  Lo           -> SPEC
//
// ⚠️ Lo == Hi COLLAPSES the band and reproduces the old single-sigma rule exactly: the MIXED
// interval is empty and every question lands in one of the two original lanes. That degenerate
// setting is the off arm, and it is the default -- see cmd/gateway/main.go. The mixed lane is a
// rule change and must not switch itself on.
type LaneBand struct {
	Lo float64
	Hi float64
}

// Pinned reports whether b is one of ADR-016's two bands, compared exactly. Exact comparison is
// safe: ParseFloat("0.20"), ParseFloat("0.2") and the literal 0.20 are the same float64, and a
// value such as 0.2000001 differs and is refused, which is the point.
func (b LaneBand) Pinned() bool {
	return b == LaneBand{Lo: PinnedLo, Hi: PinnedLo} || b == LaneBand{Lo: PinnedLo, Hi: PinnedHiOn}
}

// Arm is the record's mixed_lane value (interfaces.md H v0.16): "on" when the band is open
// (Hi > Lo), else "off". It does not check Pinned; start-up does that once. A zero LaneBand is
// closed, so it reads "off", which is what Classify does with it.
func (b LaneBand) Arm() string {
	if b.Hi > b.Lo {
		return "on"
	}
	return "off"
}

// Classify picks the lane. Inclusive at both bounds, matching Decide's inclusive theta -- a
// boundary case must behave the same way in every rule or a comparison between them measures the
// boundary convention instead of the rules.
//
// The band is consulted ONLY when the grounding actually holds both kinds of document. A
// grounding with no policy chunk cannot be mixed however Lo is set, and one with no product
// chunk likewise; deciding those structurally rather than numerically means a badly chosen Lo
// can never invent a mixed question out of a single-kind grounding.
func Classify(chunkIDs []string, band LaneBand) Lane {
	if len(chunkIDs) == 0 {
		return LaneSpec
	}
	frac := PolicyFraction(chunkIDs)
	switch {
	case frac == 0:
		return LaneSpec
	case frac == 1:
		return LanePolicy
	case frac >= band.Hi:
		return LanePolicy
	case frac >= band.Lo:
		return LaneMixed
	default:
		return LaneSpec
	}
}

// docID drops the `#chunk-{ordinal}` suffix. The namespace is the DOCUMENT, not the chunk:
// re-chunking a policy must not silently repartition the cache (interfaces.md C's re-chunking
// rule already makes that a new dataset version, but the namespace should not depend on ordinal
// even within one version).
func docID(chunkID string) string {
	if i := strings.IndexByte(chunkID, '#'); i >= 0 {
		return chunkID[:i]
	}
	return chunkID
}

// Namespace derives the cache partition from the grounding, plus request metadata in the spec
// and policy lanes.
//
//	POLICY -> "{policy_doc}@{productID}", the policy document the VOTE picks and the request's
//	          product (ADR-024, ADR-028). With no productID: the policy doc_id alone, and never
//	          a fallback to a product chunk.
//	SPEC   -> productID from the request; falls back to the highest-ranked product chunk.
//	MIXED  -> "{product}|{policy}", both components required; the policy part is the vote too.
//
// The vote (policyDocByVote, ADR-028 amends ADR-024's rank-1 rule): the policy document with the MOST
// retrieved chunks, and on a tie the one whose first chunk ranks higher. It is the same function on
// the read and the write path, so a request and the entry it would reuse derive the namespace alike.
//
// A POLICY namespace never equals a MIXED one, for the same chunks and the same product: the
// separators differ ("@" and "|") and the order is reversed (the policy first, then the product).
// DecideNamespace has no lane check, so equal strings would let the two lanes meet with no error.
//
// ⚠️ MIXED returned "" and deferred to containment until 2026-09-06. That was WRONG and the run
// that showed it is recorded in the run log. Containment cannot decide
// this lane, for a structural reason no threshold reaches: a mixed grounding is roughly four
// product chunks to one policy chunk, so the single chunk carrying the entire difference between
// "how long do I have to return it" and "how long is the warranty" is 1/5 of the denominator.
// Measured, same product, same cached entry:
//
//	paraphrase of the return question   -> overlap 0.80   reuse is CORRECT
//	the warranty question               -> overlap 0.80   reuse is a FALSE HIT
//
// Identical scores, opposite correct answers, and at top-5 the overlap granularity is 0.2 -- so
// no theta separates them. The composite key does: the two differ precisely in their rank-1
// policy doc.
//
// The objection this reverses is real but is the lesser harm. A composite key over-specifies: a
// stray policy chunk moves an entry to a namespace no paraphrase reaches, and rank-1 policy
// drifts across paraphrases the way rank-1 product does, with no request-metadata equivalent to
// pin it. Both cost false MISSES. Containment in this lane cost false HITS, which is the side
// the delta budget is spent on (proposal 10).
//
// Rank matters, and set membership does not. On dev-v0 both "return my headphones" and "return
// my sofa" retrieve BOTH category return policies, so the sets are indistinguishable -- but the
// retriever ranks the right one first in each case, so rank-1 separates them. Using the set here
// would inherit exactly the saturation PolicyFraction avoids.
//
// productID wins over rank-1 in the spec lane because rank-1 is unstable across paraphrases when
// a catalog holds near-duplicate variants: measured on dev-v0, "specifications of the EarBuds
// Pop 3" ranked product-headphones-04 (the *Pro* variant) first while "key features of the
// EarBuds Pop 3" ranked product-headphones-03. Two paraphrases of one question, two namespaces,
// and one of them the wrong product. Request metadata does not drift like that -- which is the
// honest half of the product_id objection the Tier-1 collision invariant rejected wholesale.
//
// Returns "" when the grounding offers no chunk of the needed kind -- and in MIXED, when EITHER
// component is missing, because half a composite key would silently widen to "any policy" or "any
// product". Callers must treat an empty namespace as UNMATCHABLE rather than as a wildcard; see
// MatchNamespace.
func Namespace(lane Lane, chunkIDs []string, productID string) string {
	switch lane {
	case LaneSpec:
		return specComponent(chunkIDs, productID)
	case LanePolicy:
		policy := policyDocByVote(chunkIDs)
		if policy == "" || productID == "" {
			return policy
		}
		return policy + policyProductSeparator + productID
	case LaneMixed:
		product := specComponent(chunkIDs, productID)
		policy := policyDocByVote(chunkIDs)
		if product == "" || policy == "" {
			return ""
		}
		return product + mixedSeparator + policy
	default:
		return ""
	}
}

// mixedSeparator cannot appear in a doc_id (interfaces.md C's slug alphabet), so the composite is
// unambiguous and, incidentally, can never equal a SPEC namespace -- the lanes cannot collide
// through the namespace even before DecideLane's explicit lane check. Since ADR-024 a MIXED
// namespace never equals a POLICY one either: that one uses policyProductSeparator and puts the
// policy first.
const mixedSeparator = "|"

// policyProductSeparator joins the policy document and the product in a POLICY namespace (ADR-024).
// It cannot appear in a doc_id (a slug that starts with "policy-" or "product-", interfaces.md C),
// and it differs from mixedSeparator, so a POLICY and a MIXED namespace never meet even for the
// same pair. escapeTag (cache/tier2.go) escapes it in the Redis query.
const policyProductSeparator = "@"

func specComponent(chunkIDs []string, productID string) string {
	if productID != "" {
		return productID
	}
	return firstDocIDWithPrefix(chunkIDs, productPrefix)
}

// policyDocByVote returns the policy document that most of the retrieved chunks belong to, or "" when
// no chunk is a policy chunk. A tie goes to the document whose FIRST chunk ranks higher (comes earlier
// in chunkIDs), so with one chunk per document it is exactly the old rank-1 rule. The result does not
// depend on map order: the two keys it compares, the count and the first rank, are never both equal for
// two documents.
func policyDocByVote(chunkIDs []string) string {
	type tally struct{ count, firstRank int }
	votes := make(map[string]*tally)
	for rank, id := range chunkIDs {
		if !strings.HasPrefix(id, policyPrefix) {
			continue
		}
		doc := docID(id)
		if v, ok := votes[doc]; ok {
			v.count++
		} else {
			votes[doc] = &tally{count: 1, firstRank: rank}
		}
	}
	best, bestTally := "", (*tally)(nil)
	for doc, v := range votes {
		if bestTally == nil || v.count > bestTally.count ||
			(v.count == bestTally.count && v.firstRank < bestTally.firstRank) {
			best, bestTally = doc, v
		}
	}
	return best
}

func firstDocIDWithPrefix(chunkIDs []string, prefix string) string {
	for _, id := range chunkIDs {
		if strings.HasPrefix(id, prefix) {
			return docID(id)
		}
	}
	return ""
}

// MatchNamespace is the lane rule's gate. An empty namespace on EITHER side never matches: an
// answer whose grounding could not be partitioned must not become reusable by everything, which
// is what treating "" as a wildcard would do.
func MatchNamespace(queryNS, entryNS string) bool {
	return queryNS != "" && queryNS == entryNS
}

// NamespaceDecision is the two-lane rule's verdict. It is a separate type from Decision, not a
// field added to it, so that a run can carry BOTH verdicts for the same request and neither can
// be mistaken for the other in the log.
type NamespaceDecision struct {
	Reuse   bool
	Lane    Lane
	QueryNS string
	EntryNS string
	Match   bool

	// Tau is the similarity threshold this decision applied: Thresholds.Tau for a product candidate and
	// Thresholds.TauP for a shared one. Judge compares the similarity with THIS value, so the threshold a
	// candidate is held to is decided once, in DecideLane, and cannot differ between the two functions
	// (done condition 13). It is +Inf when a shared candidate has no TauP: nothing passes.
	Tau float64

	// Rule names which TERM judged the candidate, so a run can tell a namespace hit from a
	// containment hit without re-deriving it from Lane. It is set on a refusal as well as a hit,
	// so its presence is not a hit. Without this the mixed lane's hits and
	// the pure lanes' hits are indistinguishable in the log, and the fallback's contribution to
	// the false-hit rate cannot be attributed -- which would put it outside
	// the evaluation's two-cause split -- the same defect that got the bypass
	// classifier dropped.
	Rule string

	// EntryLane and LaneMatch are read only on the MIXED path. On the pure lanes they stay zero,
	// because the namespace term never computes them.
	EntryLane Lane
	LaneMatch bool

	// Overlap is the containment COUNTERFACTUAL for the judged candidate. DecideLane does not
	// compute it: the cascade copies it from Thresholds.Decide's result, so it duplicates
	// Decision.Overlap and is zero unless that candidate cleared tau (entered_band). Nothing
	// serialises it; the response and the record read Decision.Overlap.
	//
	// It must be captured at DECISION time, because it cannot be reconstructed later against
	// cache state that no longer exists (interfaces.md §H).
	Overlap float64
}

const (
	RuleNamespace = "namespace"
	RuleComposite = "composite"

	// RuleSimilarity is the rule of configurations 3 and 3' (ADR-019, ADR-033, ADR-036): similarity
	// alone, no namespace and no support gate. It is the interfaces.md H reuse_rule value for them.
	RuleSimilarity = "similarity"
)

// DecideSimilarity is the rule of configurations 3 and 3': reuse exactly when similarity >= Tau.
// There is no lane and no namespace term, so Match is true (the term is absent, not failed) and
// Thresholds.Judge goes on to the similarity check, where only NONE or SIMILARITY can come out.
//
// Written in the positive form so that a NaN similarity refuses, as in Judge. The decision is pure:
// the candidate's scope (the whole cache for 3, one product for 3') was fixed by the search, not here.
func (t Thresholds) DecideSimilarity(similarity float64) NamespaceDecision {
	return NamespaceDecision{
		Reuse: similarity >= t.Tau,
		Match: true,
		Tau:   t.Tau,
		Rule:  RuleSimilarity,
	}
}

// DecideNamespace applies similarity >= tau AND namespace equality.
//
// There is deliberately no containment term. On the cases measured 2026-09-06 namespace equality
// and containment disagreed four times and namespace equality was right every time -- notably on
// two cases containment cannot get right at all: same-policy-different-product (containment
// refuses a safe reuse, costing capacity) and same-product-different-policy (containment reuses
// and is wrong). Containment is still computed, as the counterfactual baseline, on every request
// whose candidate cleared tau; see Thresholds.Decide and the cascade's log line.
func (t Thresholds) DecideNamespace(similarity float64, lane Lane, queryNS, entryNS string) NamespaceDecision {
	return t.decideNamespace(similarity, t.Tau, lane, queryNS, entryNS)
}

// decideNamespace is DecideNamespace with the threshold as a parameter, so a shared candidate can be held
// to TauP by the same expression.
func (t Thresholds) decideNamespace(similarity, tau float64, lane Lane, queryNS, entryNS string) NamespaceDecision {
	match := MatchNamespace(queryNS, entryNS)
	return NamespaceDecision{
		Reuse:   similarity >= tau && match,
		Lane:    lane,
		QueryNS: queryNS,
		EntryNS: entryNS,
		Match:   match,
		Tau:     tau,
		Rule:    RuleNamespace,
	}
}

// LaneInput is everything the two-lane rule reads about one (query, candidate) pair. A struct
// rather than five positional arguments because two of them are Lane and two are string --
// adjacent same-typed parameters a caller can silently transpose, which here would mean comparing
// a namespace against itself and reporting a plausible verdict.
//
// It carries no chunk lists. The rule reads only the DERIVED namespace and lane, never the
// grounding they came from: the derivation happens once per request in Classify and Namespace,
// and re-deriving it per candidate would be the same work repeated across the fan-out.
type LaneInput struct {
	Similarity float64

	QueryLane Lane
	QueryNS   string

	EntryLane Lane
	EntryNS   string

	// Shared marks a candidate found in the shared namespace (item 6.0a, ADR-030). It is held to TauP
	// instead of Tau. Only a POLICY request has one; on any other lane the candidate can never pass.
	Shared bool
}

// DecideLane is the two-lane rule including its stratum-D fallback. It is the entry point the
// cascade calls; DecideNamespace remains the pure-lane term it delegates to.
//
//	SPEC | POLICY -> similarity >= tau AND namespace equality                  (unchanged)
//	MIXED         -> similarity >= tau AND entry is ALSO mixed AND COMPOSITE namespace equality
//
// The MIXED arm is the same shape as the pure lanes; only the key is a pair. Containment was
// tried here first and measurably failed -- see Namespace's comment for the two requests that
// scored an identical 0.80 and needed opposite verdicts.
//
// The lane-equality term is kept even though a composite namespace can never equal a SPEC or
// POLICY one by construction. It costs one comparison and it makes the disjointness an ENFORCED
// invariant rather than an emergent property of a string format: a later change to mixedSeparator
// or to how a component is derived would otherwise silently reopen cross-lane reuse, and nothing
// would fail. It also earns its keep directly -- in the 2026-09-06 run it was what refused a
// spec-only entry at similarity 0.9244 that the containment rule accepted.
//
// The three lanes therefore partition the cache into three non-interacting regions, which is what
// makes their false-hit rates separately attributable to the evaluation's two causes.
//
// A shared candidate (in.Shared) is held to TauP, and a product candidate to Tau. Fail closed: a shared
// candidate on a lane other than POLICY, or with no TauP, gets an infinite threshold, so a mistake in
// the wiring refuses instead of serving.
func (t Thresholds) DecideLane(in LaneInput) NamespaceDecision {
	tau := t.Tau
	if in.Shared {
		tau = t.TauP
		if in.QueryLane != LanePolicy || !(tau > 0) {
			tau = math.Inf(1)
		}
	}
	if in.QueryLane != LaneMixed {
		d := t.decideNamespace(in.Similarity, tau, in.QueryLane, in.QueryNS, in.EntryNS)
		d.EntryLane = in.EntryLane
		return d
	}

	laneMatch := in.EntryLane == LaneMixed
	match := MatchNamespace(in.QueryNS, in.EntryNS)
	return NamespaceDecision{
		Reuse:     in.Similarity >= tau && laneMatch && match,
		Lane:      in.QueryLane,
		QueryNS:   in.QueryNS,
		EntryNS:   in.EntryNS,
		Match:     match,
		Tau:       tau,
		Rule:      RuleComposite,
		EntryLane: in.EntryLane,
		LaneMatch: laneMatch,
	}
}
