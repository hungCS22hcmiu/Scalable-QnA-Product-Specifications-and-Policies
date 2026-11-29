import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { createPortal } from 'react-dom'
import { Check, Copy } from 'lucide-react'
import { fetchProduct } from '../api.js'
import Chat from '../components/Chat.jsx'
import ChunkBlock from '../components/ChunkBlock.jsx'
import Disclosure from '../components/Disclosure.jsx'
import { CategoryArt } from '../illustrations/index.jsx'
import { categoryLabel } from '../lib/categories.js'
import { useRailTop } from '../lib/rail.jsx'
import { Breadcrumb } from './Category.jsx'

// Return and warranty come from the doc-ID prefix (policy-return-..., policy-warranty-...).
const policyKind = (docId) => (docId.startsWith('policy-return') ? 'return' : docId.startsWith('policy-warranty') ? 'warranty' : 'other')

const WIDE = '(min-width: 1101px)'

function useWide() {
  const [wide, setWide] = useState(() => window.matchMedia(WIDE).matches)
  useEffect(() => {
    const mq = window.matchMedia(WIDE)
    const on = () => setWide(mq.matches)
    mq.addEventListener('change', on)
    return () => mq.removeEventListener('change', on)
  }, [])
  return wide
}

export default function Product() {
  const railTop = useRailTop()
  const wide = useWide()
  const { docId } = useParams()
  const [state, setState] = useState({ loading: true, data: null, error: null })
  const [hover, setHover] = useState(null)
  const [flash, setFlash] = useState(null)
  const [openSec, setOpenSec] = useState({ spec: false, policy: false })
  const [pending, setPending] = useState(null)
  const flashTimer = useRef(null)

  useEffect(() => {
    let alive = true
    setState({ loading: true, data: null, error: null })
    fetchProduct(docId)
      .then((data) => alive && setState({ loading: false, data, error: null }))
      .catch((e) => alive && setState({ loading: false, data: null, error: e }))
    return () => { alive = false }
  }, [docId])

  useEffect(() => () => clearTimeout(flashTimer.current), [])

  const known = useMemo(() => {
    const ids = new Set()
    const d = state.data
    if (d) {
      d.product.chunks.forEach((c) => ids.add(c.chunk_id))
      d.policies.forEach((p) => p.chunks.forEach((c) => ids.add(c.chunk_id)))
    }
    return ids
  }, [state.data])

  const sectionOf = useMemo(() => {
    const m = new Map()
    const d = state.data
    if (d) {
      d.product.chunks.forEach((c) => m.set(c.chunk_id, 'spec'))
      d.policies.forEach((p) => p.chunks.forEach((c) => m.set(c.chunk_id, 'policy')))
    }
    return m
  }, [state.data])

  // A chip click opens the section that holds the chunk, then (after it renders) scrolls to it.
  useEffect(() => {
    if (!pending) return
    document.getElementById(pending)?.scrollIntoView({
      block: 'center',
      behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth',
    })
    setPending(null)
  }, [pending])

  const onChip = useCallback((id, kind) => {
    if (kind === 'hover') setHover(id)
    else if (kind === 'leave') setHover(null)
    else {
      const sec = sectionOf.get(id)
      if (sec) setOpenSec((o) => ({ ...o, [sec]: true }))
      setPending(id)
      setFlash(id)
      clearTimeout(flashTimer.current)
      flashTimer.current = setTimeout(() => setFlash(null), 2500)
    }
  }, [sectionOf])

  if (state.loading) return <div className="skeleton skeleton--page" aria-busy="true" aria-label="Loading product" />
  if (state.error) {
    const missing = state.error.status === 404
    return (
      <div className="empty-page">
        <h1>{missing ? 'Product not found' : 'Product unavailable'}</h1>
        <p className="muted">{missing ? `Nothing in the store has the ID ${docId}.` : `The product could not be loaded: ${state.error.message}`}</p>
        <Link to="/" className="btn btn--primary">Back to all products</Link>
      </div>
    )
  }

  const { product, policies } = state.data
  const inRail = wide && railTop
  const highlighted = (id) => id === hover || id === flash
  const groups = [
    { key: 'return', title: 'Return policy', docs: policies.filter((p) => policyKind(p.doc_id) === 'return') },
    { key: 'warranty', title: 'Warranty policy', docs: policies.filter((p) => policyKind(p.doc_id) === 'warranty') },
    { key: 'other', title: 'Other policy', docs: policies.filter((p) => policyKind(p.doc_id) === 'other') },
  ].filter((g) => g.docs.length > 0)

  const card = (
    <header className="pdp-card">
      <div className="product-art"><CategoryArt category={product.category} /></div>
      <span className="eyebrow">{categoryLabel(product.category)}</span>
      <h1 title={product.title}>{product.title}</h1>
      <CopyId id={product.doc_id} />
    </header>
  )

  return (
    <div>
      <Breadcrumb items={[
        { label: 'Home', to: '/' },
        { label: categoryLabel(product.category), to: `/c/${product.category}` },
        { label: product.title.length > 60 ? `${product.title.slice(0, 57)}…` : product.title },
      ]} />

      {inRail ? createPortal(card, railTop) : card}

      <Chat key={product.doc_id} product={product} known={known} onChip={onChip} />

      <div className="knows">
        <Disclosure
          id="sec-spec"
          title="Product specifications"
          count={product.chunks.length}
          open={openSec.spec}
          onToggle={() => setOpenSec((o) => ({ ...o, spec: !o.spec }))}
        >
          {product.chunks.length === 0
            ? <p className="empty">No specification text is stored for this product.</p>
            : product.chunks.map((c) => <ChunkBlock key={c.chunk_id} chunk={c} highlighted={highlighted(c.chunk_id)} />)}
        </Disclosure>

        <Disclosure
          id="sec-policy"
          title="Policy documents"
          count={policies.length}
          open={openSec.policy}
          onToggle={() => setOpenSec((o) => ({ ...o, policy: !o.policy }))}
        >
          {groups.length === 0 && <p className="empty">No policy documents are stored for this category.</p>}
          {groups.map((g) => (
            <div key={g.key} className="policy-group">
              <h3 className="panel-title">{g.title}</h3>
              {g.docs.map((d) => (
                <div key={d.doc_id} className="policy-doc">
                  <h4>{d.title}</h4>
                  {d.chunks.map((c) => <ChunkBlock key={c.chunk_id} chunk={c} highlighted={highlighted(c.chunk_id)} />)}
                </div>
              ))}
            </div>
          ))}
        </Disclosure>
      </div>
    </div>
  )
}

function CopyId({ id }) {
  const [copied, setCopied] = useState(false)
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(id)
      setCopied(true)
      setTimeout(() => setCopied(false), 1500)
    } catch {
      // clipboard blocked: the ID is still on screen to select by hand
    }
  }
  return (
    <button type="button" className="copy-id" onClick={copy} aria-label={`Copy document ID ${id}`}>
      <code>{id}</code>
      {copied ? <Check size={14} aria-hidden="true" /> : <Copy size={14} aria-hidden="true" />}
      <span className="sr-only" role="status">{copied ? 'Copied' : ''}</span>
    </button>
  )
}
