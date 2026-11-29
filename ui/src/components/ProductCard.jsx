import { Link } from 'react-router-dom'
import { CategoryArt } from '../illustrations/index.jsx'
import { categoryLabel } from '../lib/categories.js'

// Title clamped to two lines; the doc ID shows only on hover or keyboard focus.
export default function ProductCard({ product, decorative = false }) {
  return (
    <Link
      to={`/p/${product.doc_id}`}
      className="card product-card"
      tabIndex={decorative ? -1 : undefined}
      aria-label={decorative ? undefined : `${product.title}, ${categoryLabel(product.category)}`}
    >
      <div className="card-art"><CategoryArt category={product.category} /></div>
      <h3 className="card-title" title={product.title}>{product.title}</h3>
      <span className="card-cat">{categoryLabel(product.category)}</span>
      <code className="card-id">{product.doc_id}</code>
    </Link>
  )
}
