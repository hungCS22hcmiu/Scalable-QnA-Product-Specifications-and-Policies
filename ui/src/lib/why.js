// The one-line "Why", built in the browser from fields /ask already returns, plus, for a MISS whose
// namespace held no candidate, the demo-only nearest-anywhere lookup (`near`, from /demo/nearest). The cause
// is fixed by what is on the wire: the overlap travels only with a candidate that reached the similarity
// band, so `MISS` with a similarity but no overlap means the nearest cached question was not similar enough.

const two = (v) => Number(v).toFixed(2)

// Where a cached entry lives, in words: its namespace is "{policy doc}@{product}" (POLICY lane), the product
// id (SPEC lane), or "{product}|{policy doc}" (MIXED lane).
export function placeOf(namespace) {
  if (!namespace) return 'another part of the cache'
  if (namespace.includes('|')) return `a product-and-policy question (${namespace.split('|')[1]})`
  if (namespace.startsWith('policy-')) return `the policy "${namespace.split('@')[0]}"`
  if (namespace.startsWith('product-')) return 'the product specifications'
  return namespace
}

// The similarity a card shows, for TIER2_HIT and every MISS. `kind` says what it is measured against.
export function similarityOf(body, near) {
  if (!body || body.cache === 'TIER1_HIT') return null
  if (typeof body.similarity === 'number') return { value: body.similarity, kind: 'match' }
  if (body.cache === 'MISS' && near?.nearest) return { value: near.nearest.similarity, kind: 'nearest' }
  if (body.cache === 'MISS' && near && !near.nearest) return { value: null, kind: 'empty' }
  return null
}

export function whyLine(body, near, productId) {
  if (!body) return ''
  const sim = typeof body.similarity === 'number' ? two(body.similarity) : null
  switch (body.cache) {
    case 'TIER1_HIT':
      return 'Exact repeat of an earlier question about this product'
    case 'TIER2_HIT':
      return `Similar question (${sim ?? '—'}), same document, and today's evidence supports the answer`
    case 'MISS':
      if (sim === null) return missWithoutCandidate(body, near, productId)
      if (body.source_overlap === null || body.source_overlap === undefined) {
        return `Nearest cached question in this document was not similar enough (${sim})`
      }
      return `Similar enough (${sim}), but today's evidence did not support the cached answer`
    default:
      return ''
  }
}

// A MISS whose own namespace held no candidate. With the nearest-anywhere lookup it can say what similarity
// alone would have done; without it (the lookup failed), it says only what /ask knows.
function missWithoutCandidate(body, near, productId) {
  if (!near) return 'No cached answer for this product and document yet, so the model wrote one'
  const n = near.nearest
  if (!n) return 'Nothing was cached yet, so the model wrote the answer'
  const s = two(n.similarity)
  const tau = two(near.tau)
  const where = n.product_id && productId && n.product_id !== productId ? 'another product' : placeOf(n.namespace)
  if (n.similarity >= near.tau) {
    return `The nearest cached question is ${s} similar (above τ ${tau}), but it is grounded in ${where}, not this question's document. Similarity alone would have reused it; the namespace refused`
  }
  return `The nearest cached question is only ${s} similar (τ ${tau}), in ${where}, so the model wrote a new answer`
}

// Outcome names for badges. `tone` picks the colour class.
export function outcomeOf(turn) {
  if (turn.status === 503) return { key: 'shed', label: 'Busy', tone: 'shed' }
  switch (turn.body?.cache) {
    case 'TIER1_HIT':
      return { key: 'tier1', label: 'Tier 1 hit', tone: 't1' }
    case 'TIER2_HIT':
      return { key: 'tier2', label: 'Tier 2 hit', tone: 't2' }
    case 'MISS':
      return { key: 'miss', label: 'Generated', tone: 'miss' }
    default:
      return { key: 'other', label: turn.body?.cache || 'No answer', tone: 'miss' }
  }
}
