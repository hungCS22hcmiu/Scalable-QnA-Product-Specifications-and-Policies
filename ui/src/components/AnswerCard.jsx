import { AlertTriangle, RotateCw } from 'lucide-react'
import { outcomeOf, similarityOf, whyLine } from '../lib/why.js'
import { LogoMark } from '../brand/Logo.jsx'
import Badge from './Badge.jsx'

const clock = (iso) => (iso ? new Date(iso).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : '')

function UserBubble({ turn }) {
  return (
    <div className="msg msg--user">
      <p className="bubble bubble--user">{turn.q}</p>
      {turn.at && <time className="msg-time" dateTime={turn.at}>{clock(turn.at)}</time>}
    </div>
  )
}

function BotRow({ className = '', children, ...rest }) {
  return (
    <div className="msg msg--bot">
      <span className="avatar" aria-hidden="true"><LogoMark size={20} /></span>
      <div className={`bubble bubble--bot ${className}`} {...rest}>{children}</div>
    </div>
  )
}

const fmt = (v) => (v === null || v === undefined ? '—' : Number(v).toFixed(4))

// One question and its answer. `onChip(id, 'hover'|'leave'|'click')` lets the page highlight the chunk a
// "Grounded in" chip points at; `known` is the set of chunk IDs the page shows.
export default function AnswerCard({ turn, productId, known, onChip, onRetry }) {
  if (turn.pending) {
    return (
      <article className="turn" aria-busy="true">
        <UserBubble turn={turn} />
        <BotRow className="bubble--pending" role="status" aria-label="Looking for an answer">
          <span className="typing" aria-hidden="true"><i /><i /><i /></span>
        </BotRow>
      </article>
    )
  }

  if (turn.error) {
    return (
      <article className="turn">
        <UserBubble turn={turn} />
        <BotRow className="answer--error" role="alert">
          <p><b>The request failed.</b> {turn.error}</p>
          <button type="button" className="btn btn--small" onClick={() => onRetry(turn)}>
            <RotateCw size={14} aria-hidden="true" /> Retry
          </button>
        </BotRow>
      </article>
    )
  }

  const out = outcomeOf(turn)

  if (turn.status === 503) {
    return (
      <article className="turn">
        <UserBubble turn={turn} />
        <BotRow className="answer--busy">
          <div className="answer-meta">
            <Badge tone="shed">{out.label}</Badge>
            <span className="answer-ms"><b>{turn.wallMs}</b> ms browser</span>
          </div>
          <p>Busy — refused instead of queued. The model was already working on another question, so the gateway said no rather than make this one wait.</p>
          <button type="button" className="btn btn--small" onClick={() => onRetry(turn)}>
            <RotateCw size={14} aria-hidden="true" /> Retry
          </button>
        </BotRow>
      </article>
    )
  }

  const b = turn.body ?? {}
  const sources = b.sources ?? []
  const why = whyLine(b, turn.near, productId)
  const sim = similarityOf(b, turn.near)
  const foreign = (id) => id.startsWith('product-') && !id.startsWith(`${productId}#`)

  return (
    <article className="turn">
      <UserBubble turn={turn} />
      <BotRow>
        <p className="answer-text">{b.answer}</p>

        <div className="answer-meta">
          <Badge tone={out.tone}>{out.label}</Badge>
          <span className="answer-ms"><b>{b.latency_ms ?? '—'}</b> ms gateway</span>
          <span className="answer-ms answer-ms--dim"><b>{turn.wallMs}</b> ms browser</span>
          {sim && (
            <span
              className={`answer-sim answer-sim--${sim.kind}`}
              title={
                sim.kind === 'match'
                  ? 'Cosine similarity to the cached question this request was judged against'
                  : sim.kind === 'nearest'
                    ? 'Cosine similarity to the nearest cached question anywhere in the cache (what similarity alone would use)'
                    : 'The cache held no other question'
              }
            >
              {sim.kind === 'empty' ? 'cache empty' : <>{sim.kind === 'nearest' ? 'nearest' : 'similarity'} <b>{sim.value.toFixed(2)}</b></>}
            </span>
          )}
        </div>

        {why && <p className="why"><span>Why</span> {why}</p>}

        {sources.length > 0 && (
          <div className="grounded">
            <span className="grounded-label">Grounded in</span>
            <ul className="chips">
              {sources.map((id) => {
                const onPage = known.has(id)
                const other = foreign(id)
                const label = `${id.split('#')[1] ? `#${id.split('#')[1]}` : id} · ${id.split('#')[0]}`
                return (
                  <li key={id}>
                    {onPage ? (
                      <button
                        type="button"
                        className="chip"
                        onMouseEnter={() => onChip(id, 'hover')}
                        onMouseLeave={() => onChip(id, 'leave')}
                        onFocus={() => onChip(id, 'hover')}
                        onBlur={() => onChip(id, 'leave')}
                        onClick={() => onChip(id, 'click')}
                        title={`Show ${id} in the sections below`}
                      >
                        {label}
                      </button>
                    ) : (
                      <span className={`chip chip--static ${other ? 'chip--other' : ''}`} title={other ? 'A chunk of a different product' : id}>
                        {other && <AlertTriangle size={12} aria-label="from another product" />}
                        {label}
                      </span>
                    )}
                  </li>
                )
              })}
            </ul>
          </div>
        )}

        <details className="details">
          <summary>Details</summary>
          <dl>
            <div><dt>Similarity</dt><dd>{fmt(b.similarity)}</dd></div>
            <div><dt>Overlap</dt><dd>{fmt(b.source_overlap)}</dd></div>
            <div><dt>Lane</dt><dd>{b.lane || '—'}</dd></div>
            <div><dt>Namespace</dt><dd className="mono">{b.namespace || '—'}</dd></div>
            <div><dt>Rule</dt><dd>{b.reuse_rule || '—'}</dd></div>
          </dl>
        </details>
      </BotRow>
    </article>
  )
}
