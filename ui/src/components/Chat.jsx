import { useEffect, useRef, useState } from 'react'
import { ExternalLink, Send } from 'lucide-react'
import { ask, fetchNearest } from '../api.js'
import { categoryItem } from '../lib/categories.js'
import { addLogEntry } from '../lib/sessionLog.js'
import { outcomeOf, similarityOf, whyLine } from '../lib/why.js'
import AnswerCard from './AnswerCard.jsx'

let nextId = 1

// The longest question in the v2 workload is 178 characters (p99 142), so 500 never cuts a real
// question. UI-only: the gateway still accepts any body up to 8192 bytes (interfaces.md §A).
const MAX_QUESTION = 500

// "Ask about this product". The asked product stays on screen on the page around it: it is the ASKED
// product, and the sources under each answer are the ANSWERED one. The demo's sharpest moment is when the
// two disagree, and the "Grounded in" chips show it.
export default function Chat({ product, known, onChip }) {
  const [question, setQuestion] = useState('')
  const [turns, setTurns] = useState([])
  const [busy, setBusy] = useState(false)
  const item = categoryItem(product.category)

  const starters = [
    `What are the main specifications of this ${item}?`,
    'Can I return it if I opened it?',
    'How long is the warranty?',
  ]

  const listRef = useRef(null)
  const stick = useRef(true) // true while the reader is near the bottom

  const onScroll = () => {
    const el = listRef.current
    if (el) stick.current = el.scrollHeight - el.scrollTop - el.clientHeight < 80
  }

  // Follow new messages only when the reader is already at the bottom; never yank the view up from history.
  useEffect(() => {
    const el = listRef.current
    if (!el || !stick.current) return
    el.scrollTo({ top: el.scrollHeight, behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' })
  }, [turns])

  async function run(q, id, at) {
    setBusy(true)
    let turn
    try {
      const r = await ask(q, product.doc_id)
      turn = { id, q, at, ...r }
      // A MISS whose namespace held no candidate reports no similarity. Ask, separately and after the answer
      // (so wallMs is untouched), how close the nearest cached question anywhere is.
      if (r.ok && r.body?.cache === 'MISS' && typeof r.body.similarity !== 'number') {
        try {
          turn.near = await fetchNearest(q, product.doc_id)
        } catch {
          // the card then says only what /ask knows
        }
      }
    } catch (err) {
      turn = { id, q, at, ok: false, status: 0, error: String(err.message || err) }
    }
    setTurns((t) => t.map((x) => (x.id === id ? turn : x)))
    setBusy(false)
    if (!turn.error) {
      const out = outcomeOf(turn)
      const b = turn.body ?? {}
      addLogEntry({
        t: new Date().toISOString(),
        productId: product.doc_id,
        productTitle: product.title,
        q,
        outcome: out.label,
        tone: out.tone,
        gatewayMs: b.latency_ms ?? null,
        browserMs: turn.wallMs ?? null,
        similarity: (() => {
          const s = similarityOf(b, turn.near)
          return s && typeof s.value === 'number' ? `${s.value.toFixed(2)}${s.kind === 'nearest' ? ' (nearest)' : ''}` : null
        })(),
        why: turn.status === 503 ? 'Busy: refused instead of queued' : whyLine(b, turn.near, product.doc_id),
        sources: b.sources ?? [],
      })
    }
  }

  function submit(text) {
    const q = text.trim()
    if (!q || busy) return
    setQuestion('')
    const id = nextId++
    const at = new Date().toISOString()
    stick.current = true
    setTurns((t) => [...t, { id, q, at, pending: true }])
    run(q, id, at)
  }

  function retry(turn) {
    if (busy) return
    setTurns((t) => t.map((x) => (x.id === turn.id ? { id: turn.id, q: turn.q, at: turn.at, pending: true } : x)))
    run(turn.q, turn.id, turn.at)
  }

  return (
    <section className="panel chat" aria-labelledby="chat-h">
      <div className="chat-head">
        <h2 id="chat-h">Ask about this product</h2>
        <a className="btn btn--ghost btn--small" href="#/log" target="_blank" rel="noopener">
          <ExternalLink size={14} aria-hidden="true" /> Open session log
          <span className="sr-only"> (new tab)</span>
        </a>
      </div>

      <div className="turns" aria-live="polite" ref={listRef} onScroll={onScroll}>
        {turns.length === 0 && (
          <div className="chat-empty">
            <p>Ask a question and check the answer against what the store knows, in the sections below. Try one of these:</p>
            <ul className="chips chips--starter">
              {starters.map((s) => (
                <li key={s}>
                  <button type="button" className="chip chip--starter" onClick={() => submit(s)} disabled={busy}>{s}</button>
                </li>
              ))}
            </ul>
          </div>
        )}
        {turns.map((t) => (
          <AnswerCard key={t.id} turn={t} productId={product.doc_id} known={known} onChip={onChip} onRetry={retry} />
        ))}
      </div>

      <form className="composer" onSubmit={(e) => { e.preventDefault(); submit(question) }}>
        <label htmlFor="question" className="sr-only">Your question about this product</label>
        <input
          id="question"
          value={question}
          onChange={(e) => setQuestion(e.target.value.slice(0, MAX_QUESTION))}
          maxLength={MAX_QUESTION}
          placeholder="Ask about this product…"
          autoComplete="off"
          aria-describedby="question-count"
        />
        <button type="submit" className="send" disabled={busy || !question.trim()} aria-label={busy ? 'Asking' : 'Ask'}>
          <Send size={16} aria-hidden="true" />
        </button>
      </form>
      <p
        id="question-count"
        className={`composer-count ${question.length >= MAX_QUESTION * 0.9 ? 'composer-count--near' : ''}`}
        aria-live="polite"
      >
        {question.length > 0 ? `${question.length} / ${MAX_QUESTION}` : `Up to ${MAX_QUESTION} characters`}
      </p>
    </section>
  )
}
