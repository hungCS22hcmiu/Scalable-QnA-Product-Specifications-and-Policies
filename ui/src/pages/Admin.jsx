import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { AlertTriangle, CheckCircle2, RotateCcw, Search } from 'lucide-react'
import { adminEdit, adminRestore, adminRestoreAll, fetchAdminStatus, fetchProduct } from '../api.js'
import { CATEGORIES, categoryLabel } from '../lib/categories.js'
import { useProducts } from '../lib/products.jsx'
import { useStats } from '../lib/stats.jsx'

const NOT_RUNNING = 'Admin service not running — start the demo with make dev'

function messageOf(e) {
  return e?.message === 'admin_unavailable' ? NOT_RUNNING : e?.message || 'Something went wrong'
}

export default function Admin() {
  const { products } = useProducts()
  const { stats } = useStats()
  const [status, setStatus] = useState(null)
  const [statusError, setStatusError] = useState(null)
  const [query, setQuery] = useState('')
  const [picked, setPicked] = useState(null)
  const [catKey, setCatKey] = useState(null) // category-only mode: no product picked
  const [loadId, setLoadId] = useState(null)
  const [detail, setDetail] = useState(null)
  const [editing, setEditing] = useState(null) // chunk_id
  const [text, setText] = useState('')
  const [changeType, setChangeType] = useState('substantive')
  const [busy, setBusy] = useState(false)
  const [result, setResult] = useState(null)
  const [error, setError] = useState(null)

  const loadStatus = useCallback(async () => {
    try {
      setStatus(await fetchAdminStatus())
      setStatusError(null)
    } catch (e) {
      setStatus(null)
      setStatusError(messageOf(e))
    }
  }, [])

  const loadDetail = useCallback(async (docId) => {
    try {
      setDetail(await fetchProduct(docId))
    } catch (e) {
      setDetail(null)
      setError(`The product could not be loaded: ${e.message}`)
    }
  }, [])

  useEffect(() => { loadStatus() }, [loadStatus])

  const matches = useMemo(() => {
    const q = query.trim().toLowerCase()
    if (!q) return []
    const words = q.split(/\s+/)
    return products
      .filter((p) => p.doc_id.toLowerCase().includes(q) || words.every((w) => p.title.toLowerCase().includes(w)))
      .slice(0, 8)
  }, [query, products])

  const edited = useMemo(() => new Set(status?.edited ?? []), [status])
  const dirty = status ? !status.pristine || status.edited.length > 0 : false

  async function pick(p) {
    setPicked(p)
    setCatKey(null)
    setLoadId(p.doc_id)
    setQuery('')
    setEditing(null)
    setResult(null)
    setError(null)
    await loadDetail(p.doc_id)
  }

  // Category-only mode: no policies endpoint exists, so load the category's first product and use its policies.
  async function pickCategory(key) {
    setEditing(null)
    setResult(null)
    setError(null)
    if (!key) { setCatKey(null); setPicked(null); setDetail(null); setLoadId(null); return }
    const first = products.find((p) => p.category === key)
    if (!first) { setError(`No product has the category ${key}.`); return }
    setPicked(null)
    setCatKey(key)
    setLoadId(first.doc_id)
    await loadDetail(first.doc_id)
  }

  // An exact pasted ID selects that product at once.
  function onQuery(v) {
    setQuery(v)
    const id = v.trim().toLowerCase()
    const exact = id && products.find((p) => p.doc_id.toLowerCase() === id)
    if (exact) pick(exact)
  }

  function startEdit(chunk) {
    setEditing(chunk.chunk_id)
    setText(chunk.text)
    setChangeType('substantive')
    setError(null)
  }

  async function act(fn, done) {
    setBusy(true)
    setError(null)
    try {
      const r = await fn()
      setResult(done(r))
      setEditing(null)
      await loadStatus()
      if (loadId) await loadDetail(loadId)
    } catch (e) {
      setError(messageOf(e))
    } finally {
      setBusy(false)
    }
  }

  const isPolicyChunk = (id) => !!detail?.policies.some((d) => d.chunks.some((c) => c.chunk_id === id))
  const apply = (chunkId) =>
    act(() => adminEdit(chunkId, text, changeType), (r) => ({ kind: 'edit', purged: r.purged, epoch: r.epoch, chunkId, policy: isPolicyChunk(chunkId) }))
  const restore = (chunkId) =>
    act(() => adminRestore(chunkId), (r) => ({ kind: 'restore', purged: r.purged, epoch: r.epoch, chunkId, policy: isPolicyChunk(chunkId) }))
  const restoreAll = () =>
    act(() => adminRestoreAll(), (r) => ({ kind: 'restore-all', purged: r.purged, epoch: r.epoch, count: r.restored.length }))

  const category = picked?.category ?? catKey
  const catCount = category ? products.filter((p) => p.category === category).length : 0
  const catName = categoryLabel(category)
  const policyKind = (id) => (id.startsWith('policy-return') ? 'return' : id.startsWith('policy-warranty') ? 'warranty' : 'other')
  const policyGroups = detail
    ? [
        { key: 'return', title: 'Return policy' },
        { key: 'warranty', title: 'Warranty policy' },
        { key: 'other', title: 'Other policy' },
      ].map((g) => ({ ...g, docs: detail.policies.filter((d) => policyKind(d.doc_id) === g.key) })).filter((g) => g.docs.length)
    : []

  const chunkView = (c, isPolicy) => {
    const isEdited = edited.has(c.chunk_id)
    const isEditing = editing === c.chunk_id
    return (
      <div key={c.chunk_id} className={`chunk chunk--admin ${isEdited ? 'is-edited' : ''}`}>
        <div className="chunk-label">
          <span>#chunk-{c.ordinal}</span>
          <code>{c.chunk_id}</code>
          {isEdited && <span className="tag tag--edited">edited</span>}
        </div>
        {isEditing ? (
          <form className="edit-form" onSubmit={(e) => { e.preventDefault(); apply(c.chunk_id) }}>
            <label htmlFor={`t-${c.chunk_id}`} className="sr-only">New text for {c.chunk_id}</label>
            <textarea id={`t-${c.chunk_id}`} value={text} onChange={(e) => setText(e.target.value)} rows={6} />
            <fieldset className="radios">
              <legend>Kind of change</legend>
              <label><input type="radio" name="ct" checked={changeType === 'substantive'} onChange={() => setChangeType('substantive')} /> Substantive (the meaning changes)</label>
              <label><input type="radio" name="ct" checked={changeType === 'cosmetic'} onChange={() => setChangeType('cosmetic')} /> Cosmetic (wording only)</label>
            </fieldset>
            {isPolicy && (
              <p className="notice notice--warn" role="note">
                <AlertTriangle size={16} aria-hidden="true" />
                <span>This policy applies to every product in {catName} ({catCount} {catCount === 1 ? 'product' : 'products'}). Every cached answer built on this chunk will be purged, whatever product it was asked on.</span>
              </p>
            )}
            <div className="row">
              <button type="submit" className="btn btn--primary" disabled={busy || !text.trim() || text === c.text}>{busy ? 'Applying…' : 'Apply edit'}</button>
              <button type="button" className="btn btn--ghost" onClick={() => setEditing(null)} disabled={busy}>Cancel</button>
            </div>
          </form>
        ) : (
          <>
            <p className="chunk-text">{c.text}</p>
            <div className="row">
              <button type="button" className="btn btn--small" onClick={() => startEdit(c)} disabled={busy || !status}>Edit</button>
              {isEdited && (
                <button type="button" className="btn btn--small" onClick={() => restore(c.chunk_id)} disabled={busy}>
                  <RotateCcw size={14} aria-hidden="true" /> Restore
                </button>
              )}
            </div>
          </>
        )}
      </div>
    )
  }

  return (
    <div className="admin">
      <h1>Admin</h1>
      <p className="muted lead">Edit one stored chunk, watch the cached answers that depended on it get purged, then restore it exactly.</p>

      {dirty && (
        <div className="banner-danger" role="alert">
          <AlertTriangle size={18} aria-hidden="true" />
          <span><b>Corpus modified</b> — restore before any measured run.</span>
        </div>
      )}

      <section className="panel" aria-labelledby="status-h">
        <div className="panel-head">
          <h2 id="status-h">Status</h2>
        </div>
        {statusError ? (
          <p className="notice notice--error" role="alert">{statusError}</p>
        ) : !status ? (
          <p className="muted">Checking…</p>
        ) : (
          <div className="status-grid">
            <div>
              <span className="status-label">Corpus</span>
              <span className={`status-value ${dirty ? 'is-bad' : 'is-good'}`}>
                {dirty ? <AlertTriangle size={16} aria-hidden="true" /> : <CheckCircle2 size={16} aria-hidden="true" />}
                {status.edited.length > 0 ? `${status.edited.length} ${status.edited.length === 1 ? 'chunk' : 'chunks'} edited` : dirty ? 'Changed' : 'Unchanged'}
              </span>
            </div>
            <div>
              <span className="status-label">Epoch</span>
              <span className="status-value">{status.epoch}</span>
            </div>
            <div>
              <span className="status-label">This configuration invalidates</span>
              <span className="status-value">{stats?.config ? (stats.config.invalidation ? 'Yes' : 'No') : '…'}</span>
            </div>
            <div className="status-action">
              <button type="button" className="btn" onClick={restoreAll} disabled={busy || status.edited.length === 0}>
                <RotateCcw size={14} aria-hidden="true" /> Restore all
              </button>
            </div>
          </div>
        )}
        {stats?.config && !stats.config.invalidation && (
          <p className="notice">This configuration keeps no dependency map, so an edit does not purge cached answers. Start the full system to see a purge.</p>
        )}
      </section>

      <section className="panel" aria-labelledby="pick-h">
        <h2 id="pick-h">Choose a product or a category</h2>
        <div className="picker">
          <Search size={16} aria-hidden="true" className="search-icon" />
          <input
            type="search"
            value={query}
            onChange={(e) => onQuery(e.target.value)}
            placeholder="Product ID, e.g. product-cameras-b07xp44mtv"
            aria-label="Search products by ID or title"
          />
        </div>
        {query.trim() && (
          <ul className="picker-list">
            {matches.length === 0 && <li className="search-empty">No product ID or title matches.</li>}
            {matches.map((p) => (
              <li key={p.doc_id}>
                <button type="button" onClick={() => pick(p)}>
                  <span className="search-title">{p.title}</span>
                  <code className="search-id">{p.doc_id}</code>
                  <span className="search-cat">{categoryLabel(p.category)}</span>
                </button>
              </li>
            ))}
          </ul>
        )}
        <div className="cat-pick">
          <label htmlFor="cat-select">Or edit a category's policies without picking a product</label>
          <select id="cat-select" value={catKey ?? ''} onChange={(e) => pickCategory(e.target.value)}>
            <option value="">Choose a category…</option>
            {CATEGORIES.map((c) => <option key={c.key} value={c.key}>{c.label}</option>)}
          </select>
        </div>
        {catKey && <p className="picked">Editing the policies of <b>{catName}</b> ({catCount} {catCount === 1 ? 'product' : 'products'})</p>}
        {picked && <p className="picked">Editing around <b>{picked.title}</b> · <Link to={`/p/${picked.doc_id}`}>open product page</Link></p>}
      </section>

      {result && (
        <div className="notice notice--ok" role="status">
          <CheckCircle2 size={18} aria-hidden="true" />
          <span>
            {result.kind === 'restore-all' ? `Restored ${result.count} ${result.count === 1 ? 'chunk' : 'chunks'}. ` : result.kind === 'restore' ? 'Restored. ' : ''}
            <b>Purged {result.purged} cached {result.purged === 1 ? 'answer' : 'answers'}{result.policy && category ? ` across ${catName}` : ''}</b> · epoch {result.epoch}
            {picked && <> · <Link to={`/p/${picked.doc_id}`}>Ask about it on the product page</Link></>}
          </span>
        </div>
      )}
      {error && <p className="notice notice--error" role="alert">{error}</p>}

      {detail && picked && (
        <section className="panel" aria-labelledby="spec-sec-h">
          <h3 id="spec-sec-h" className="panel-title">Product specifications <span className="scope-note">affects only this product</span></h3>
          {detail.product.chunks.map((c) => chunkView(c, false))}
        </section>
      )}

      {detail && category && (
        <section className="panel" aria-labelledby="pol-sec-h">
          <h3 id="pol-sec-h" className="panel-title">Category policies <span className="scope-note scope-note--warn">affects all {catCount} {catCount === 1 ? 'product' : 'products'} in {catName}</span></h3>
          {policyGroups.length === 0 && <p className="empty">No policy documents are stored for this category.</p>}
          {policyGroups.map((g) => (
            <div key={g.key} className="policy-group">
              <h4 className="policy-group-h">{g.title}</h4>
              {g.docs.map((d) => (
                <div key={d.doc_id} className="policy-doc">
                  <h4>{d.title}</h4>
                  {d.chunks.map((c) => chunkView(c, true))}
                </div>
              ))}
            </div>
          ))}
        </section>
      )}
    </div>
  )
}
