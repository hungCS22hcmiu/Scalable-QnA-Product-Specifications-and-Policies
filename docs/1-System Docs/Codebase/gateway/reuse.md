# `gateway/internal/reuse/` — the reuse decision (C1)

**Describes:** commit `4c1affe` (14 Nov 2026); `lane.go` re-checked at `7c36acb` (18 Nov 2026) for item 6.0. **Files:** `lane.go` (466 lines), `rule.go` (115), `cause.go`
(129), `gate.go` (50), `support.go` (184), `support_numeric.go` (492), `scope.go` (138), `doc.go`, and 11 test files
(86 tests).
**The ideas** (lanes, namespaces, the support gate, worked examples, every trap) are in
[`Tier 2.md`](../../Tier%202.md) §4–§12a. This doc explains the code.

## 1. Purpose

Given a question's fresh retrieval and one cached candidate, it decides: **serve the cached answer, or not, and
why not**. The served rule is `sim ≥ τ ∧ namespace(q) = namespace(e) ∧ support(answer(e), text(retrieve(q)))`
(ADR-019). A candidate found by the scope arm's shared search (off by default, ADR-030) is held to τ_P instead of
τ. It serves **C1**.

## 2. Boundaries

- **No I/O at all:** no Redis, no gRPC, no HTTP, only the standard library. So C1 can be tested, and refuted, in
  isolation (`docs/architecture.md` §2).
- **It never reads the query text as a signal.** Every input is chunk IDs, a similarity, the cached answer, and
  the fresh evidence text. The lane is **read from the grounding, never predicted**: a classifier's error would
  become a false-hit cause with no place in the evaluation.
- **No learned model.** Set operations and token counts only.

## 3. Files

### `lane.go` — lane, namespace and the namespace rule

**Chunk IDs** are `{doc_id}#chunk-{n}`, and `doc_id` starts with `product-` or `policy-` (`interfaces.md` §C,
checked by gate G4). Without that prefix, every question would fall into the SPEC lane with no error.

**`PolicyFraction(chunkIDs)`**: the share of retrieved chunks that are policy chunks.

**`LaneBand{Lo, Hi}`** and the two pinned bands (ADR-016): **off** = [0.20, 0.20) and **on** = [0.20, 0.60).
`Pinned()` checks that a band is one of them, exactly; `Arm()` gives the record's `mixed_lane` value.

**`Classify(chunkIDs, band)`** picks the lane: no chunks or fraction 0 → **SPEC**; fraction 1 → **POLICY**;
fraction ≥ `Hi` → POLICY; ≥ `Lo` → **MIXED**; otherwise SPEC. With the off band, MIXED is never chosen.

**`Namespace(lane, chunkIDs, productID)`**, the cache partition:
- **SPEC:** the request's `product_id` if it has one, else the first product document in rank order. Request
  metadata wins because rank 1 is unstable across paraphrases when a catalogue has near-duplicate products.
- **POLICY:** `{policy_doc}@{product_id}` (ADR-024), where `policy_doc` comes from **`policyDocByVote`** (ADR-028):
  the policy document with the **most** retrieved chunks, a tie going to the document whose first chunk ranks
  better. With one chunk per document it is exactly the old rank-1 rule. Without a `product_id` (never through
  `/ask` since ADR-025) the document alone. The separator `@` (`policyProductSeparator`) cannot appear in a
  `doc_id`, and differs from MIXED's `|`, so a POLICY and a MIXED namespace never meet.
- **MIXED:** `product|policy`, the pair, the policy half by the same vote. Either half missing gives `""`, because
  half a key would widen to "any product" or "any policy".

The namespace is the **document**, never the chunk, so re-chunking a document does not re-partition the cache.

**`MatchNamespace(queryNS, entryNS)`**: equal and not empty. An empty namespace on either side **never matches**.

**`DecideNamespace(similarity, lane, queryNS, entryNS)`**: `similarity ≥ τ` and namespace match. It has **no
containment term** (ADR-019).

**`DecideSimilarity(similarity)`** (item 6.0) is the rule of **configurations 3 and 3′**: reuse exactly when
`similarity ≥ τ`, with `Rule` = `RuleSimilarity` (`"similarity"`, the record's `reuse_rule`). There is no lane and no
namespace term, so `Match` is true (the term is absent, not failed), and `Judge` with the gate off can give only
`NONE` or `SIMILARITY`. Written in the positive form, so a NaN similarity refuses. Which entries it sees (the whole
cache, or one product) was fixed by the search, not here. Tests: `similarity_test.go` (five).

**`DecideLane(in LaneInput)`** is what the cascade calls. It first picks the threshold: τ for a product candidate,
τ_P for a shared one (`in.Shared`). **It fails closed:** a shared candidate on a lane other than POLICY, or with no
τ_P, gets an infinite threshold, so a wiring mistake refuses instead of serving. Pure lanes then delegate to
`decideNamespace`. MIXED also requires the **entry to be MIXED**, a check that cannot fail today (a pair key never
equals a single key) but turns that into an enforced rule. `LaneInput` is a struct, so two `Lane` and two `string`
arguments cannot be swapped by mistake.

**`NamespaceDecision`** records the verdict, the threshold it applied (`Tau`), and **which term judged it**
(`Rule`), so the log can tell the lanes' hits apart. It also carries the containment counterfactual (`Overlap`),
copied from `Decide`. `Judge` compares the similarity with **this** `Tau`, so the two functions cannot use different
thresholds.

### `rule.go` — containment, kept as a counterfactual

**`Overlap(retrieved, entrySources)`** = `|retrieved ∩ entrySources| / |entrySources|`, **asymmetric
containment**, not Jaccard: "is what grounded the cached answer still what grounds this question?" Both sides
are de-duplicated. An entry with no sources scores 0. With `top_k = 5` it takes only six values (0, 0.2, …, 1).

**`Jaccard(a, b)`** is the symmetric version, kept for comparison.

**`Thresholds{Tau, Theta, TauP}`** are the rule's values, set from `REUSE_TAU`, `REUSE_THETA` and `REUSE_TAU_P`
(demo values; τ is swept; θ only feeds the counterfactual; τ_P is used only by the scope arm). **`Decide(similarity, retrieved, entrySources)`** applies `overlap ≥ θ ∧ similarity ≥ τ`. **It never
decides what is served** (ADR-019): the cascade runs it for every candidate that clears τ and reports the result: `source_overlap` in
the evaluation record, and `overlap_decision` in the `/ask` response (not in the record). Under product-scoped
retrieval, overlap is about 1 for any two questions about one product.

### `scope.go` — the scope arm's pure part (ADR-030; off, ADR-031)

Where may an answer be **served**? Everything here reads the answer and vectors, never the question text.
- **`Scope`**: `product` (the entry lives in `{policy_doc}@{product_id}` under the raw question vector; the only form
  with the arm off) or `shared` (it lives in the policy document's namespace under the projected vector).
- **`DocMeta`**: a document's category; for a product also its title vector and its **bound words** (words of its
  title and specs that name it and no other product, found in no policy document of its category and in at most
  10 % of products).
- **`ScopeTokens(text)`**: the tokenizer shared with Python: ASCII letters and digits, lower-cased, tokens of two
  characters or more. `contracts/scope/cases.json` pins it for both languages, because a difference would be silent.
- **`CanShare(product, policy, hasPolicy)`**: the category guard, used by both the write and the read side: the
  policy document has metadata, the product has a title vector, and both have the same non-empty category.
- **`DecideScope(lane, answer, …)`**: `shared` only for a POLICY answer that passes `CanShare` and holds **no** bound
  word of its product; `product` otherwise.
- **`Project(v, t)`**: `v′ = normalise(v − (v·t̂) t̂)`, the question vector with its product-title direction removed,
  so two products' versions of one policy question come closer. `nil` when there is nothing left
  (`|v′| ≤ 1e-6 |v|`, `nearZero`) or the vectors do not fit; the request then takes product scope only.
- **`SharedNamespace(policyDoc)`**: the policy document alone.

### `cause.go` — one reason per judged candidate

**The causes:** `NONE` (served), `NAMESPACE` (an alarm: the scoped search should make it impossible),
`SIMILARITY`, `SUPPORT`, `NOT_SCORED` (the server sent chunk IDs without text; refused, and kept apart so a stale
server is not blamed on the gate). `CONTAINMENT` is in the list but **never returned**; it must be absent from a
log, not counted as 0.

**`Judge(g, d, similarity, answer, texts, retrievedChunkIDs)`** gives the cause, in this fixed order:
1. namespace term fails → `NAMESPACE`;
2. `!(similarity ≥ d.Tau)` → `SIMILARITY`, with the threshold `DecideLane` chose (written this way so NaN refuses);
3. gate off → `NONE`, without running the gate or reading `texts`;
4. gate cannot score → `NOT_SCORED`;
5. either arm refuses → `SUPPORT`;
6. otherwise `NONE`.

The gate-off line comes **after** the first two, so a wrong namespace or a NaN is refused on both arms. `g` is the
first parameter so no caller can leave it out.

**`Judgement.Served()`** is the **only** serve rule: `Cause == NONE`. It must never be written as "no arm refused",
because an unscored result does not refuse.

**`CheckSupport`** runs **both** arms and returns them separately (`SupportResult`); neither short-circuits.
`Scored()` and `Refuses()` combine them.

### `gate.go` — the support gate switch

**`Gate`** is `GateOn` (the default) or `GateOff` (the ablation arm, ADR-010). **`ParseGate`** accepts exactly
`"on"` or `"off"`; anything else is an error, and `cmd/gateway` then refuses to start.

### `support.go` — the lexical arm

**`SupportLexical(answer, texts, retrievedChunkIDs)`**:
`S_lex = |content-tokens(answer) ∩ tokens(evidence)| / |content-tokens(answer)|`, refused when below
**`TauSupportLexical = 0.6`** (pinned from GroundedCache, never swept).
- Tokens: lower-case, split on anything that is not `[a-z0-9]`, as sets. Content tokens also drop the 33 Lucene
  English stopwords (`supportStopwords`) and tokens shorter than 3 characters. No stemming.
- **The evidence is the fresh retrieval's text**, never the cached entry's sources, and **the query is never
  read**.
- `SupportVerdict` keeps `Scored`, `Score` and `ContentTokenCount`. Its resolution is 1 / token count, so a
  two-token answer is refused as soon as one token is missing.
- **`Refuses()`** is the one sanctioned way to turn a verdict into a refusal: "scored and below 0.6". `!Refuses()`
  is **not** "may reuse", because it is also true when unscored.

These rules are frozen values (`docs/decisions.md`, "Support-gate lexical score definition"): any edit after the
first `v1` run needs an ADR.

### `support_numeric.go` — the numeric arm

**`SupportNumeric(answer, texts, retrievedChunkIDs)`** checks that **every number in the answer is in one evidence
chunk with the same value, and the same unit** if a listed unit follows it. It has no threshold.
- **`readNumbers`** is the one reader, used for the answer and for each chunk (`numScanner` does the work). It
  reads ASCII numbers with `,ddd` groups and a `.d` part, compares them in a clean form (`canonNumber`), reads a
  unit only from a **closed list** (`numUnits`, `numUnitAlias`, currency symbols before a number), reads number
  words only before a listed unit, and treats letter-digit tokens (`IPX7`, `3rd`) as **codes** that must appear
  whole.
- **Anything it cannot read refuses** (`1,5`, `5.3.1`, `.5`, non-ASCII digits): it fails closed.
- **Chunks are read alone**, never joined (`factsOf`, `numSupported`).
- `NumericVerdict` has `Refuses()` and `Admits()`; `Admits()` is not `!Refuses()`.

The full grammar is a frozen value (`docs/decisions.md`, "Support-gate numeric arm definition"), with its accepted
gaps.

## 4. Callers and callees

- **Called by** `httpapi`'s cascade (`cascade.go`): `Classify` and `Namespace` once per request, `DecideLane`,
  `Decide` (the counterfactual) and `Judge` for each judged candidate; with the scope arm on, also `CanShare`,
  `Project` and `SharedNamespace` for the shared search. And by the write-back (`handler.go`), which classifies the
  **answer's own** sources to give the new entry its lane and namespace, and, with the arm on, calls `DecideScope`.
- **Configured by** `cmd/gateway/main.go`: `Thresholds` from `REUSE_TAU`, `REUSE_THETA` and `REUSE_TAU_P`, the band
  from `LANE_SIGMA` / `LANE_SIGMA_HI` (only the two pinned bands start), the gate from `SUPPORT_GATE`, the arm from
  `SCOPE_ARM`.
- **Calls** nothing.

## 5. Tests that pin it

86 tests in 11 files. Some that guard against a plausible wrong number:

| Test | Guarantees |
| :--- | :--- |
| `TestJudgeServedIsCauseNoneOnly` | serving means `Cause == NONE`, nothing else |
| `TestJudgeAgreesWithDecideLane`, `TestJudgeAgreesWithDecideLaneGateOff` | `Judge` and `DecideLane` agree on every input, both arms |
| `TestJudgeBothArmsAgreeBeforeTheGate`, `TestCheckSupportRunsBothArms` | both arms run; the gate switch changes only what comes after τ |
| `TestDecideNamespaceNeedsBothSimilarityAndMatch`, `TestMixedNamespaceIsThePairAndNeedsBothHalves` | the namespace rule and the MIXED pair |
| `TestDecideRequiresBothConditions` | the containment counterfactual's two terms |
| `TestSupportStopwordsArePinned`, `TestContentTokensRules` | the lexical arm's frozen list and token rules |
| `TestNumericReaderGolden`, `TestNumericReaderRules`, `TestNumericUnitListPinned`, `TestNumericNumberWordsPinned` | the numeric arm's frozen grammar |
| `TestSupportLexicalStaleServerIsNotScored`, `TestNumericStaleServerAndEmptyRetrieval` | a server without texts is unscored, never refused |
| `TestPolicyNamespaceNamesTheProduct`, `TestPolicyAndMixedNamespacesNeverMeet` (`lane_policy_product_test.go`) | ADR-024's POLICY namespace, and that it never equals a MIXED one |
| `TestVoteTwoToOneBeatsRankOne`, `TestVoteTieGoesToTheBetterRank`, `TestVoteIsStableAcrossManyCalls` (`vote_test.go`) | ADR-028's vote, its tie rule, and that map order cannot change it |
| `TestSharedCandidateIsHeldToTauPAndProductCandidateToTau`, `TestSharedCandidateFailsClosedWithoutTauPOrOutsideThePolicyLane` (`scope_tau_test.go`) | the two thresholds, and the fail-closed rule |
| `scope_contract_test.go` | `ScopeTokens`, `DecideScope` and `Project` match `contracts/scope/cases.json`, which the Python side reads too |

## 6. Silent failures to watch

- **Swapping containment's denominator, or "simplifying" it to Jaccard**, changes every overlap value and still
  returns a plausible number in [0, 1].
- **Passing the cached entry's sources as `retrievedChunkIDs`** to a support arm would score the old answer against
  its own old evidence, and always admit.
- **An edit to the stopword list, the token rules or the unit list** silently rescales every logged support value.
  They are frozen; a change needs an ADR.
- **A namespace computed from the query's grounding at write-back** would partition entries wrongly; the write-back
  uses the answer's own sources.
- **The Go and Python tokenizers drifting apart** (scope arm): a bound word would never be found, and an answer that
  names its product would be shared with every product. The shared contract cases catch it.

## 7. Commit

`4c1affe`.
