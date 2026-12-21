/**
 * The LabLint symbol. Decorative wherever the wordmark stands next to it. Its colors are the
 * brand's own per theme (--logo-ink, --logo-dot): equal to --primary and --sev-error today, not
 * tied to them.
 */
export function LogoMark({ className }: { className?: string }) {
  return (
    <svg aria-hidden viewBox="0 0 96 96" className={className}>
      <path d="M0 28H12V84H68V96H0Z" className="fill-(--logo-ink)" />
      <path d="M96 68H84V12H28V0H96Z" className="fill-(--logo-ink)" />
      <path d="M45 28h6v40h-6zM38 28h20v6H38zM38 62h20v6H38z" className="fill-(--logo-ink)" />
      <circle cx="48" cy="48" r="10" className="fill-(--logo-dot)" />
    </svg>
  );
}
