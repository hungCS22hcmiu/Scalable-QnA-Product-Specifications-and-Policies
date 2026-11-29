import { useState } from 'react'
import { ChevronUp, Gauge } from 'lucide-react'
import { useStats } from '../lib/stats.jsx'

// The cache console is REQUIRED by the demo contract (docs/1-System Docs/Codebase/ui.md section 3), on every
// page: running totals, hit rate and generations avoided. "Generations avoided" is the load-conversion
// ratio as one live number, which is why it is the big figure here.
//
// Wide screens: a right-hand panel. Narrow screens: a bottom drawer, collapsed to one summary line.
export default function CacheConsole() {
  const { stats, error } = useStats()
  const [open, setOpen] = useState(false)

  const avoided = stats?.generations_avoided
  const rate = stats ? `${(stats.hit_rate * 100).toFixed(1)}%` : '—'

  return (
    <aside className={`console ${open ? 'is-open' : ''}`} aria-label="Cache console">
      <button
        type="button"
        className="console-toggle"
        aria-expanded={open}
        aria-controls="console-body"
        onClick={() => setOpen((o) => !o)}
      >
        <Gauge size={16} aria-hidden="true" />
        <span className="console-toggle-title">Cache console</span>
        <span className="console-toggle-sum">
          {stats ? `${avoided} avoided · ${rate} hit rate` : error ? 'unavailable' : '…'}
        </span>
        <ChevronUp size={16} aria-hidden="true" className="console-chevron" />
      </button>

      <div id="console-body" className="console-body">
        <div className="console-head">
          <h2>Cache console</h2>
          <span className="console-scope">all tabs</span>
        </div>

        {error && !stats && <p className="console-error" role="status">Counters unavailable: {error}</p>}

        {stats && (
          <>
            <div className="console-big">
              <div>
                <span className="console-value">{stats.generations_avoided}</span>
                <span className="console-label">answers served without running the model</span>
              </div>
              <div>
                <span className="console-value">{rate}</span>
                <span className="console-label">hit rate</span>
              </div>
            </div>

            <dl className="console-grid">
              <Row label="Requests" value={stats.requests} />
              <Row label="Model runs" value={stats.generations_run} />
              <Row label="Tier 1 hits" value={stats.tier1_hits} tone="t1" />
              <Row label="Tier 2 hits" value={stats.tier2_hits} tone="t2" />
              <Row label="Generated" value={stats.misses} tone="miss" />
              <Row label="Coalesced" value={stats.coalesced} lit={stats.coalesced > 0} />
              <Row label="Busy (503)" value={stats.shed} tone="shed" lit={stats.shed > 0} />
            </dl>

            <p className="console-note">
              <b>Coalesced</b>: the same question arrived while it was still being answered, and shared that answer.{' '}
              <b>Busy</b>: the gateway refused the request instead of queueing it behind the model.
            </p>
          </>
        )}
      </div>
    </aside>
  )
}

function Row({ label, value, tone, lit }) {
  return (
    <div className={`console-row ${lit ? 'is-lit' : ''}`}>
      <dt>
        {tone && <span className={`dot dot--${tone}`} aria-hidden="true" />}
        {label}
      </dt>
      <dd>{value}</dd>
    </div>
  )
}
