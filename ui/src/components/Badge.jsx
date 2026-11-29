// Outcome badge: the outcome colour as text and border on a 12 % tint, never a solid fill.
export default function Badge({ tone, children }) {
  return <span className={`badge badge--${tone}`}>{children}</span>
}
