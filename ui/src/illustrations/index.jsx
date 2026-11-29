// Nine flat category illustrations, drawn for this project (Amazon-PQA has no photos and nothing is
// copied from the web). One style: a 4:3 artboard, 2 px rounded strokes in --text, pastel fills from one
// blue / teal / amber set, no text. Keys are exactly the corpus categories.

const C = { blue: '#cfe0ff', teal: '#c6f0e6', amber: '#fde9b8', white: '#ffffff', bg: '#eef3fb' }

function Art({ label, children }) {
  return (
    <svg
      className="art"
      viewBox="0 0 160 120"
      role="img"
      aria-label={label}
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <rect width="160" height="120" rx="12" fill={C.bg} stroke="none" />
      <ellipse cx="80" cy="106" rx="52" ry="5" fill="#dbe5f5" stroke="none" />
      {children}
    </svg>
  )
}

const Phones = () => (
  <Art label="A smartphone">
    <rect x="58" y="12" width="44" height="92" rx="9" fill={C.white} />
    <rect x="63" y="21" width="34" height="72" rx="3" fill={C.blue} />
    <path d="M74 16.5h12" />
    <rect x="67" y="27" width="26" height="14" rx="3" fill={C.amber} />
    <rect x="67" y="46" width="12" height="12" rx="3" fill={C.teal} />
    <rect x="81" y="46" width="12" height="12" rx="3" fill={C.white} />
    <path d="M67 66h26M67 73h18" />
  </Art>
)

const Laptops = () => (
  <Art label="A laptop">
    <rect x="34" y="20" width="92" height="60" rx="5" fill={C.white} />
    <rect x="40" y="26" width="80" height="48" rx="2" fill={C.blue} />
    <rect x="47" y="33" width="26" height="16" rx="2" fill={C.amber} />
    <path d="M80 36h32M80 44h24M47 58h66" />
    <rect x="20" y="80" width="120" height="11" rx="5.5" fill={C.teal} />
    <path d="M70 85h20" />
  </Art>
)

const Electronics = () => (
  <Art label="Headphones and a television">
    <rect x="78" y="32" width="68" height="46" rx="4" fill={C.white} />
    <rect x="83" y="37" width="58" height="36" rx="2" fill={C.blue} />
    <path d="M90 62l9-9 8 6 9-12 11 15" />
    <path d="M112 78v10M100 90h24" />
    <path d="M20 80V62a22 22 0 0 1 44 0v18" />
    <rect x="14" y="64" width="13" height="24" rx="6" fill={C.amber} />
    <rect x="57" y="64" width="13" height="24" rx="6" fill={C.amber} />
  </Art>
)

const Furniture = () => (
  <Art label="A chair and a desk">
    <rect x="24" y="24" width="32" height="36" rx="6" fill={C.blue} />
    <rect x="20" y="62" width="40" height="10" rx="4" fill={C.teal} />
    <path d="M28 72v28M52 72v28M40 72v14" />
    <rect x="72" y="54" width="76" height="9" rx="3" fill={C.amber} />
    <path d="M78 63v37M142 63v37" />
    <rect x="108" y="63" width="28" height="18" rx="2" fill={C.white} />
    <path d="M118 72h8" />
  </Art>
)

const Cameras = () => (
  <Art label="A camera">
    <rect x="30" y="38" width="100" height="56" rx="9" fill={C.white} />
    <path d="M54 38l5-9h22l5 9" fill={C.teal} />
    <circle cx="80" cy="66" r="22" fill={C.blue} />
    <circle cx="80" cy="66" r="12" fill={C.white} />
    <circle cx="80" cy="66" r="4" fill={C.blue} />
    <rect x="100" y="45" width="20" height="8" rx="3" fill={C.amber} />
    <circle cx="42" cy="49" r="3" fill={C.amber} />
  </Art>
)

const Mattresses = () => (
  <Art label="A bed with a mattress and a pillow">
    <rect x="30" y="42" width="38" height="14" rx="7" fill={C.blue} />
    <rect x="20" y="54" width="120" height="26" rx="9" fill={C.white} />
    <rect x="20" y="54" width="120" height="12" rx="6" fill={C.teal} />
    <path d="M52 66v14M80 66v14M108 66v14" />
    <rect x="16" y="80" width="128" height="9" rx="3" fill={C.amber} />
    <path d="M26 89v12M134 89v12" />
  </Art>
)

const Gaming = () => (
  <Art label="A game controller">
    <path d="M46 40h68a24 24 0 0 1 22 31l-5 17a9 9 0 0 1-16 3l-9-12H54l-9 12a9 9 0 0 1-16-3l-5-17a24 24 0 0 1 22-31z" fill={C.blue} />
    <path d="M44 34h16M100 34h16" />
    <path d="M48 56v16M40 64h16" strokeWidth="3" />
    <circle cx="112" cy="56" r="3.5" fill={C.amber} />
    <circle cx="120" cy="64" r="3.5" fill={C.teal} />
    <circle cx="104" cy="64" r="3.5" fill={C.white} />
    <circle cx="112" cy="72" r="3.5" fill={C.amber} />
    <circle cx="70" cy="76" r="6.5" fill={C.white} />
    <circle cx="90" cy="76" r="6.5" fill={C.white} />
  </Art>
)

const Tablets = () => (
  <Art label="A tablet">
    <rect x="34" y="14" width="92" height="88" rx="10" fill={C.white} />
    <rect x="40" y="20" width="80" height="76" rx="3" fill={C.blue} />
    <circle cx="60" cy="41" r="7" fill={C.amber} />
    <path d="M40 96l26-28 18 18 14-12 22 22z" fill={C.teal} />
    <circle cx="80" cy="17" r="1" fill="currentColor" />
  </Art>
)

const Monitors = () => (
  <Art label="A computer monitor">
    <rect x="22" y="18" width="116" height="68" rx="5" fill={C.white} />
    <rect x="28" y="24" width="104" height="56" rx="2" fill={C.blue} />
    <rect x="38" y="52" width="12" height="20" rx="2" fill={C.teal} />
    <rect x="56" y="42" width="12" height="30" rx="2" fill={C.amber} />
    <rect x="74" y="34" width="12" height="38" rx="2" fill={C.white} />
    <path d="M94 56l10-8 10 6 10-12" />
    <path d="M70 86l-4 12h28l-4-12" fill={C.white} />
    <rect x="54" y="98" width="52" height="6" rx="3" fill={C.amber} />
  </Art>
)

const Generic = () => (
  <Art label="A product box">
    <path d="M44 44l36-16 36 16v40l-36 16-36-16z" fill={C.blue} />
    <path d="M44 44l36 16 36-16M80 60v40" />
    <path d="M62 36l36 16" />
  </Art>
)

const ART = { phones: Phones, laptops: Laptops, electronics: Electronics, furniture: Furniture, cameras: Cameras, mattresses: Mattresses, gaming: Gaming, tablets: Tablets, monitors: Monitors }

export const ART_KEYS = Object.keys(ART)

// CategoryArt maps a corpus category to its drawing, with a neutral box for any other key.
export function CategoryArt({ category }) {
  const Drawing = ART[category] ?? Generic
  return <Drawing />
}
