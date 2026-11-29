import { useStats } from '../lib/stats.jsx'

const NAMES = { 1: 'No cache', 2: 'Exact match only', 3: 'Similarity only', 4: 'Source rule', 5: 'Full system' }

// Which configuration the gateway is running, read from /stats. Config 3 with the product scope is 3′.
// Support and MIXED only mean something for the rule configurations (4 and 5).
export default function ConfigBadge() {
  const { stats } = useStats()
  const c = stats?.config
  if (!c) return <span className="config-badge config-badge--idle">Configuration …</span>

  const id = `${c.config_id}${c.config_id === 3 && c.search_scope === 'product' ? '′' : ''}`
  const parts = [`Config ${id}`]
  if (c.config_id >= 4 || c.config_id === 0) {
    parts.push(`support ${c.support_gate === 'on' ? 'on' : 'off'}`)
    parts.push(`MIXED ${c.mixed_lane === 'on' ? 'on' : 'off'}`)
  }
  if (c.cache_writes === 'off') parts.push('writes off')

  const name = NAMES[c.config_id] ?? 'Custom'
  return (
    <span className="config-badge" title={`${name}. Search scope: ${c.search_scope}. Cache writes: ${c.cache_writes}.`}>
      <span className="config-dot" aria-hidden="true" />
      {parts.join(' · ')}
    </span>
  )
}
