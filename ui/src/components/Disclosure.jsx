import { ChevronDown } from 'lucide-react'

// A controlled accordion section. The parent owns `open`, so a "Grounded in" chip can open the section that
// holds its chunk before scrolling to it. The body stays mounted (hidden) so chunk ids exist in the DOM.
export default function Disclosure({ id, title, count, open, onToggle, children }) {
  return (
    <section className={`panel disclosure ${open ? 'is-open' : ''}`}>
      <h2 className="disclosure-h">
        <button type="button" className="disclosure-btn" aria-expanded={open} aria-controls={`${id}-body`} id={`${id}-btn`} onClick={onToggle}>
          <span>{title}</span>
          {count != null && <span className="disclosure-count">{count}</span>}
          <ChevronDown size={18} aria-hidden="true" className="disclosure-chev" />
        </button>
      </h2>
      <div id={`${id}-body`} role="region" aria-labelledby={`${id}-btn`} hidden={!open} className="disclosure-body">
        {children}
      </div>
    </section>
  )
}
