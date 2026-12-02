/**
 * The LabLint symbol, as drawn for dark backgrounds. Decorative wherever the wordmark stands next
 * to it. Its colors are the brand's own: equal to --primary and --sev-error today, not tied to them.
 */
export function LogoMark({ className }: { className?: string }) {
  return (
    <svg aria-hidden viewBox="0 0 96 96" className={className}>
      <path d="M0 28H12V84H68V96H0Z" fill="#E8DCC7" />
      <path d="M96 68H84V12H28V0H96Z" fill="#E8DCC7" />
      <path d="M45 28h6v40h-6zM38 28h20v6H38zM38 62h20v6H38z" fill="#E8DCC7" />
      <circle cx="48" cy="48" r="10" fill="#FF7E76" />
    </svg>
  );
}
