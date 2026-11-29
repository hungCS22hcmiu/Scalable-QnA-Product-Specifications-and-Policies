import { createContext, useContext, useEffect, useState } from 'react'
import { fetchStats } from '../api.js'
import { syncBoot } from './sessionLog.js'

// ONE poll of the gateway's /stats, shared by the cache console and the configuration badge. It polls
// the GATEWAY (not a local count) because the demo drives the system from several tabs at once, and a
// per-tab counter would show each tab its own slice. One small GET a second is invisible next to a
// generation; streaming was out of scope.
const StatsContext = createContext({ stats: null, error: null })

export function StatsProvider({ children, intervalMs = 1000 }) {
  const [state, setState] = useState({ stats: null, error: null })

  useEffect(() => {
    let alive = true
    const tick = () =>
      fetchStats()
        .then((stats) => {
          // A new gateway run (new boot_id) starts a new session log, like the counters below.
          syncBoot(stats?.boot_id)
          if (alive) setState({ stats, error: null })
        })
        .catch((e) => alive && setState((s) => ({ ...s, error: e.message })))
    tick()
    const id = setInterval(tick, intervalMs)
    return () => {
      alive = false
      clearInterval(id)
    }
  }, [intervalMs])

  return <StatsContext.Provider value={state}>{children}</StatsContext.Provider>
}

export const useStats = () => useContext(StatsContext)
