import { useState } from 'react'
import { Outlet, ScrollRestoration } from 'react-router-dom'
import { ProductsProvider } from '../lib/products.jsx'
import { RailTopContext } from '../lib/rail.jsx'
import { StatsProvider } from '../lib/stats.jsx'
import CacheConsole from './CacheConsole.jsx'
import TopBar from './TopBar.jsx'

// The frame every page sits in: top bar, the page, and the cache console (a right panel on wide screens,
// a bottom drawer on narrow ones). The console is on every page because the demo contract requires it.
export default function Shell() {
  const [railTop, setRailTop] = useState(null)
  return (
    <StatsProvider>
      <ProductsProvider>
        <a href="#main" className="skip-link" onClick={(e) => { e.preventDefault(); document.getElementById('main')?.focus() }}>
          Skip to content
        </a>
        <TopBar />
        <div className="shell">
          <RailTopContext.Provider value={railTop}>
            <main id="main" className="page" tabIndex={-1}>
              <Outlet />
            </main>
          </RailTopContext.Provider>
          <div className="rail">
            <div className="rail-top" ref={setRailTop} />
            <CacheConsole />
          </div>
        </div>
        <ScrollRestoration />
      </ProductsProvider>
    </StatsProvider>
  )
}
