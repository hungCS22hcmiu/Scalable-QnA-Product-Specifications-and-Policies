import { Link, useParams } from 'react-router-dom'
import { ChevronRight } from 'lucide-react'
import ProductCard from '../components/ProductCard.jsx'
import { CategoryArt } from '../illustrations/index.jsx'
import { categoryLabel } from '../lib/categories.js'
import { useProducts } from '../lib/products.jsx'
import { Skeletons } from './Home.jsx'

export function Breadcrumb({ items }) {
  return (
    <nav className="breadcrumb" aria-label="Breadcrumb">
      <ol>
        {items.map((it, i) => (
          <li key={i}>
            {it.to ? <Link to={it.to}>{it.label}</Link> : <span aria-current="page">{it.label}</span>}
            {i < items.length - 1 && <ChevronRight size={14} aria-hidden="true" />}
          </li>
        ))}
      </ol>
    </nav>
  )
}

export default function Category() {
  const { category } = useParams()
  const { products, loading } = useProducts()
  const list = products.filter((p) => p.category === category)
  const label = categoryLabel(category)

  return (
    <div>
      <Breadcrumb items={[{ label: 'Home', to: '/' }, { label }]} />
      <section className="banner">
        <div className="banner-art"><CategoryArt category={category} /></div>
        <div>
          <h1>{label}</h1>
          <p className="muted">{loading ? 'Loading…' : `${list.length} ${list.length === 1 ? 'product' : 'products'}`}</p>
        </div>
      </section>
      {loading ? <Skeletons /> : list.length === 0 ? (
        <p className="empty">No products in this category. <Link to="/">Back to all products</Link></p>
      ) : (
        <div className="grid grid--cards">{list.map((p) => <ProductCard key={p.doc_id} product={p} />)}</div>
      )}
    </div>
  )
}
