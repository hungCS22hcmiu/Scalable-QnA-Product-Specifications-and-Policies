// One stored chunk, labelled #chunk-N. Its DOM id is the chunk ID, so an answer's "Grounded in" chip can
// find it, scroll to it and highlight it.
export default function ChunkBlock({ chunk, highlighted, edited }) {
  return (
    <div id={chunk.chunk_id} className={`chunk ${highlighted ? 'is-highlighted' : ''}`}>
      <div className="chunk-label">
        <span>#chunk-{chunk.ordinal}</span>
        {edited && <span className="tag tag--edited">edited</span>}
      </div>
      <p className="chunk-text">{chunk.text}</p>
    </div>
  )
}
