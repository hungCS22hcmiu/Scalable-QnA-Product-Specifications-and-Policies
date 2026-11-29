import { useMemo, useRef, useState } from 'react'
import { ArrowDown } from 'lucide-react'
import CategoryTile from '../components/CategoryTile.jsx'
import ProductCard from '../components/ProductCard.jsx'
import { CATEGORIES } from '../lib/categories.js'
import { useProducts } from '../lib/products.jsx'

export default function Home() {
  const { products, loading, error } = useProducts()
  const [filter, setFilter] = useState('all')
  const allRef = useRef(null)

  const counts = useMemo(() => {
    const c = {}
    products.forEach((p) => { c[p.category] = (c[p.category] ?? 0) + 1 })
    return c
  }, [products])

  // Featured: the first two products of each category, so the strip shows every kind of product.
  const featured = useMemo(() => {
    const seen = {}
    return products.filter((p) => (seen[p.category] = (seen[p.category] ?? 0) + 1) <= 2)
  }, [products])

  const shown = filter === 'all' ? products : products.filter((p) => p.category === filter)
  const browse = () => allRef.current?.scrollIntoView({ behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' })

  return (
    <div className="home">
      <section className="hero">
        <div>
          <h1>Ask a product anything.</h1>
          <p className="hero-sub">
            Every answer comes from the store's own specifications and policies, and shows which pieces it was
            built from, so you can check it yourself.
          </p>
          <button type="button" className="btn btn--primary btn--large" onClick={browse}>
            Browse products <ArrowDown size={18} aria-hidden="true" />
          </button>
        </div>
      </section>

      {error && <p className="notice notice--error" role="alert">The product list could not be loaded: {error}</p>}

      {featured.length > 0 && (
        <section aria-labelledby="featured-h" className="section">
          <h2 id="featured-h">Featured</h2>
          <div className="strip" role="group" aria-label="Featured products">
            <div className="strip-track">
              {featured.map((p) => <ProductCard key={p.doc_id} product={p} />)}
              {featured.map((p) => (
                <div key={`dup-${p.doc_id}`} aria-hidden="true" className="strip-dup">
                  <ProductCard product={p} decorative />
                </div>
              ))}
            </div>
          </div>
        </section>
      )}

      <section aria-labelledby="cats-h" className="section">
        <h2 id="cats-h">Shop by category</h2>
        <div className="grid grid--tiles">
          {CATEGORIES.map((c) => <CategoryTile key={c.key} category={c.key} label={c.label} count={counts[c.key] ?? 0} />)}
        </div>
      </section>

      <section aria-labelledby="all-h" className="section" ref={allRef}>
        <h2 id="all-h">All products</h2>
        <div className="filters" role="group" aria-label="Filter by category">
          <button type="button" className={`filter ${filter === 'all' ? 'is-on' : ''}`} aria-pressed={filter === 'all'} onClick={() => setFilter('all')}>
            All <span>{products.length}</span>
          </button>
          {CATEGORIES.map((c) => (
            <button key={c.key} type="button" className={`filter ${filter === c.key ? 'is-on' : ''}`} aria-pressed={filter === c.key} onClick={() => setFilter(c.key)}>
              {c.label} <span>{counts[c.key] ?? 0}</span>
            </button>
          ))}
        </div>
        {loading ? <Skeletons /> : shown.length === 0 ? (
          <p className="empty">No products to show.</p>
        ) : (
          <div className="grid grid--cards">{shown.map((p) => <ProductCard key={p.doc_id} product={p} />)}</div>
        )}
      </section>
    </div>
  )
}

export function Skeletons({ n = 8 }) {
  return (
    <div className="grid grid--cards" aria-hidden="true">
      {Array.from({ length: n }, (_, i) => <div key={i} className="card skeleton" />)}
    </div>
  )
}
