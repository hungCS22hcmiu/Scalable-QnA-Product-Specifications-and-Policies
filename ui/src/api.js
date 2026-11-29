// One place for every call to the gateway. Same-origin in both dev (Vite proxy) and production
// (the gateway serves the bundle), so no base URL and no CORS.

export async function fetchProducts() {
  const res = await fetch('/products')
  if (!res.ok) throw new Error(`/products returned ${res.status}`)
  return res.json()
}

// One product with its chunks, and the policy documents of its category (the product page).
export async function fetchProduct(docId) {
  const res = await fetch(`/products/${encodeURIComponent(docId)}`)
  if (res.status === 404) throw new ApiError('Product not found', 404)
  if (!res.ok) throw new ApiError(`/products/${docId} returned ${res.status}`, res.status)
  return res.json()
}

export class ApiError extends Error {
  constructor(message, status) {
    super(message)
    this.status = status
  }
}

// The admin calls go through the gateway to the admin service (demo runs only). When that service is not
// running the gateway answers 503 admin_unavailable, and the page says so instead of showing a raw error.
async function adminCall(path, body) {
  let res
  try {
    res = await fetch(`/admin/api/${path}`, body === undefined ? undefined : {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    })
  } catch {
    throw new ApiError('admin_unavailable', 0)
  }
  let data = null
  try {
    data = await res.json()
  } catch {
    // an empty or non-JSON body: fall through to the status
  }
  if (res.status === 503 && data?.error === 'admin_unavailable') throw new ApiError('admin_unavailable', 503)
  if (!res.ok) throw new ApiError(data?.error || `admin ${path} returned ${res.status}`, res.status)
  return data
}

export const fetchAdminStatus = () => adminCall('status')
export const adminEdit = (chunkId, text, changeType) =>
  adminCall('edit', { chunk_id: chunkId, text, change_type: changeType })
export const adminRestore = (chunkId) => adminCall('restore', { chunk_id: chunkId })
export const adminRestoreAll = () => adminCall('restore-all', {})

export async function fetchStats() {
  const res = await fetch('/stats')
  if (!res.ok) throw new Error(`/stats returned ${res.status}`)
  return res.json()
}

// ask returns { ok, status, body, wallMs }.
//
// A 503 is NOT an error here, and separating `ok` from `status` is the whole point.
// interfaces.md A's shed is designed behaviour: under enough concurrent tabs the gateway refuses
// work rather than queueing it without bound behind the one generation slot (ADR-003), and a UI that rendered that as a failure would show the opposite of
// what happened.
//
// wallMs is measured in the BROWSER and is kept deliberately separate from the gateway's own
// latency_ms. With several tabs open the two diverge -- the gap is queueing plus browser
// scheduling -- and showing both is more honest than picking one.
// fetchNearest asks the gateway's demo-only POST /demo/nearest for the nearest cached question ANYWHERE in the
// cache (what similarity alone would reuse). Called after a MISS that came back with no similarity: its
// namespace held no candidate, so /ask had no number to report. Returns { nearest: {...}|null, tau }.
export async function fetchNearest(question, productId) {
  const res = await fetch('/demo/nearest', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ question, product_id: productId }),
  })
  if (!res.ok) throw new Error(`/demo/nearest returned ${res.status}`)
  return res.json()
}

export async function ask(question, productId) {
  const started = performance.now()
  const res = await fetch('/ask', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(productId ? { question, product_id: productId } : { question }),
  })
  const wallMs = Math.round(performance.now() - started)
  let body = null
  try {
    body = await res.json()
  } catch {
    // A shed with an empty body, or a gateway restart mid-request. Leave body null; the caller
    // renders the status instead.
  }
  return { ok: res.ok, status: res.status, body, wallMs }
}
