import { Link } from 'react-router-dom'
import { Trash2 } from 'lucide-react'
import Badge from '../components/Badge.jsx'
import { clearLog, useSessionLog } from '../lib/sessionLog.js'

const time = (iso) => new Date(iso).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' })

// Every question this browser asked, in any tab, on any product. Opened in its own tab from the product page.
// The list updates live when another tab adds an entry (lib/sessionLog.js listens to the storage event).
export default function Log() {
  const entries = useSessionLog()
  const rows = [...entries].reverse()

  return (
    <div className="log-page">
      <div className="panel-head">
        <h1>Session log</h1>
        <span className="muted" role="status">
          {rows.length} {rows.length === 1 ? 'question' : 'questions'} since the gateway started (all tabs)
        </span>
        <button type="button" className="btn btn--small" onClick={clearLog} disabled={rows.length === 0}>
          <Trash2 size={14} aria-hidden="true" /> Clear log
        </button>
      </div>

      {rows.length === 0 ? (
        <p className="empty">Nothing yet. Ask a question about a product and it shows up here, newest first.</p>
      ) : (
        <div className="panel table-wrap">
          <table className="log-table">
            <thead>
              <tr>
                <th scope="col">Time</th>
                <th scope="col">Product</th>
                <th scope="col">Question</th>
                <th scope="col">Outcome</th>
                <th scope="col" className="num">Gateway ms</th>
                <th scope="col" className="num">Browser ms</th>
                <th scope="col" className="num">Similarity</th>
                <th scope="col">Why</th>
                <th scope="col">Sources</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((e, i) => (
                <tr key={`${e.t}-${rows.length - i}`}>
                  <td className="nowrap">{time(e.t)}</td>
                  <td className="log-product"><Link to={`/p/${e.productId}`} title={e.productTitle}>{e.productTitle}</Link></td>
                  <td>{e.q}</td>
                  <td><Badge tone={e.tone}>{e.outcome}</Badge></td>
                  <td className="num">{e.gatewayMs ?? '—'}</td>
                  <td className="num">{e.browserMs ?? '—'}</td>
                  <td className="num">{e.similarity ?? '—'}</td>
                  <td>{e.why || '—'}</td>
                  <td className="log-sources">
                    {e.sources?.length
                      ? <ul className="log-src-list">{e.sources.map((s) => <li key={s}><code>{s}</code></li>)}</ul>
                      : '—'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
