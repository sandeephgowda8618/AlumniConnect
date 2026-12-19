/** Two people joined by an arc: one mark, readable from 16px up. */
export default function Logo({ className = 'h-9 w-9' }: { className?: string }) {
  return (
    <svg viewBox="0 0 36 36" className={className} aria-hidden>
      <rect width="36" height="36" rx="9" fill="#0f5c4a" />
      <path d="M10 23.5C10 12 26 12 26 23.5" fill="none" stroke="#fff" strokeWidth="3" strokeLinecap="round" />
      <circle cx="10" cy="24" r="4" fill="#fff" />
      <circle cx="26" cy="24" r="4" fill="#f0b13a" />
    </svg>
  );
}
