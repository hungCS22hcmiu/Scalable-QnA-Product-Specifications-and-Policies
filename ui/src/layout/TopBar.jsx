import { useEffect, useMemo, useRef, useState } from 'react'
import { Link, NavLink, useLocation, useNavigate } from 'react-router-dom'
import { ChevronDown, ExternalLink, ScrollText, Search, Settings2 } from 'lucide-react'
import Logo from '../brand/Logo.jsx'
import ConfigBadge from '../components/ConfigBadge.jsx'
import { CATEGORIES, categoryLabel } from '../lib/categories.js'
import { useProducts } from '../lib/products.jsx'

export default function TopBar() {
  return (
    <header className="topbar">
      <div className="topbar-inner">
        <Link to="/" className="topbar-logo" aria-label="QnA Product Platform, home">
          <Logo />
        </Link>
        <CategoryMenu />
        <SearchBox />
        <div className="topbar-right">
          <ConfigBadge />
          <a href="#/log" target="_blank" rel="noopener" className="topbar-admin">
            <ScrollText size={16} aria-hidden="true" />
            Session log
            <ExternalLink size={12} aria-hidden="true" />
            <span className="sr-only">(opens in a new tab)</span>
          </a>
          <NavLink to="/admin" className="topbar-admin">
            <Settings2 size={16} aria-hidden="true" />
            Admin
          </NavLink>
        </div>
      </div>
    </header>
  )
}

function useDismiss(open, setOpen, ref) {
  useEffect(() => {
    if (!open) return undefined
    const onDown = (e) => ref.current && !ref.current.contains(e.target) && setOpen(false)
    const onKey = (e) => e.key === 'Escape' && setOpen(false)
    document.addEventListener('mousedown', onDown)
    document.addEventListener('keydown', onKey)
    return () => {
      document.removeEventListener('mousedown', onDown)
      document.removeEventListener('keydown', onKey)
    }
  }, [open, setOpen, ref])
}

function CategoryMenu() {
  const [open, setOpen] = useState(false)
  const ref = useRef(null)
  const { pathname } = useLocation()
  useDismiss(open, setOpen, ref)
  useEffect(() => setOpen(false), [pathname])

  return (
    <div className="menu" ref={ref}>
      <button type="button" className="menu-button" aria-expanded={open} aria-haspopup="true" onClick={() => setOpen((o) => !o)}>
        Categories
        <ChevronDown size={16} aria-hidden="true" />
      </button>
      {open && (
        <ul className="menu-list">
          {CATEGORIES.map((c) => (
            <li key={c.key}>
              <Link to={`/c/${c.key}`}>{c.label}</Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

// Client-side search over product titles: a plain filter over the list the app already holds.
function SearchBox() {
  const { products } = useProducts()
  const [q, setQ] = useState('')
  const [open, setOpen] = useState(false)
  const [active, setActive] = useState(0)
  const ref = useRef(null)
  const navigate = useNavigate()
  const { pathname } = useLocation()
  useDismiss(open, setOpen, ref)
  useEffect(() => {
    setOpen(false)
    setQ('')
  }, [pathname])

  const results = useMemo(() => {
    const words = q.toLowerCase().split(/\s+/).filter(Boolean)
    if (!words.length) return []
    return products.filter((p) => words.every((w) => p.title.toLowerCase().includes(w))).slice(0, 8)
  }, [q, products])

  const go = (p) => {
    setOpen(false)
    navigate(`/p/${p.doc_id}`)
  }

  const onKeyDown = (e) => {
    if (e.key === 'ArrowDown') {
      e.preventDefault()
      setActive((a) => Math.min(a + 1, results.length - 1))
    } else if (e.key === 'ArrowUp') {
      e.preventDefault()
      setActive((a) => Math.max(a - 1, 0))
    } else if (e.key === 'Enter' && results[active]) {
      e.preventDefault()
      go(results[active])
    }
  }

  return (
    <div className="search" ref={ref} role="search">
      <Search size={16} aria-hidden="true" className="search-icon" />
      <input
        type="search"
        value={q}
        placeholder="Search products"
        aria-label="Search products by title"
        aria-expanded={open && results.length > 0}
        aria-controls="search-results"
        onChange={(e) => {
          setQ(e.target.value)
          setActive(0)
          setOpen(true)
        }}
        onFocus={() => setOpen(true)}
        onKeyDown={onKeyDown}
      />
      {open && q.trim() && (
        <ul id="search-results" className="search-results">
          {results.length === 0 && <li className="search-empty">No product title matches “{q.trim()}”.</li>}
          {results.map((p, i) => (
            <li key={p.doc_id}>
              <Link to={`/p/${p.doc_id}`} className={i === active ? 'is-active' : ''} onMouseEnter={() => setActive(i)}>
                <span className="search-title">{p.title}</span>
                <span className="search-cat">{categoryLabel(p.category)}</span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
