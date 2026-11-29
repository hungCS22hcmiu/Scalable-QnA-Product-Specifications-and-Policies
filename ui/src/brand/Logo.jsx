// The mark: a speech bubble (the question) whose tail is a small stack of layers (the cache that
// answers it). Original artwork, drawn here; nothing is copied from elsewhere.
export function LogoMark({ size = 32 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" aria-hidden="true" focusable="false">
      <rect x="3" y="2" width="26" height="17" rx="6" fill="var(--primary)" />
      <path d="M13 8.6a3 3 0 1 1 4.2 2.7c-.8.4-1.2.9-1.2 1.8" fill="none" stroke="#fff" strokeWidth="1.8" strokeLinecap="round" />
      <circle cx="16" cy="15.6" r="1.1" fill="#fff" />
      <rect x="6" y="21.5" width="10" height="2.4" rx="1.2" fill="var(--primary)" />
      <rect x="6" y="25" width="10" height="2.4" rx="1.2" fill="var(--primary)" opacity=".65" />
      <rect x="6" y="28.5" width="10" height="2.4" rx="1.2" fill="var(--primary)" opacity=".35" />
    </svg>
  )
}

export default function Logo() {
  return (
    <span className="logo">
      <LogoMark />
      <span className="logo-word">QnA Product Platform</span>
    </span>
  )
}
