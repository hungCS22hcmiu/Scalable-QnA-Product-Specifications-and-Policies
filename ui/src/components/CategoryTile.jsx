import { Link } from 'react-router-dom'
import { CategoryArt } from '../illustrations/index.jsx'

export default function CategoryTile({ category, label, count }) {
  return (
    <Link to={`/c/${category}`} className="card tile">
      <div className="card-art"><CategoryArt category={category} /></div>
      <div className="tile-text">
        <h3>{label}</h3>
        <span>{count} {count === 1 ? 'product' : 'products'}</span>
      </div>
    </Link>
  )
}
