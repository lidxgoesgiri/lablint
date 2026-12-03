/** Placeholder with the same two-panel dimensions as the confirmation and results screens (CLS). */
export function PanelsSkeleton() {
  return (
    <div aria-hidden className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,27rem)]">
      <div className="surface space-y-3 rounded-3xl p-6">
        {Array.from({ length: 12 }, (_, i) => (
          <div key={i} className="skeleton h-4 rounded-md" style={{ width: `${60 + ((i * 37) % 40)}%` }} />
        ))}
      </div>
      <div className="space-y-2">
        {Array.from({ length: 5 }, (_, i) => (
          <div key={i} className="skeleton h-20 rounded-2xl" />
        ))}
      </div>
    </div>
  );
}

/** What the run page shows before its client code has loaded: never a blank screen. */
export function RunSkeleton() {
  return (
    <div aria-busy="true" className="mx-auto w-full max-w-7xl px-4 pt-8 pb-24 sm:px-6 sm:pt-10">
      <div className="mb-8 grid items-start gap-x-6 gap-y-4 sm:grid-cols-[minmax(0,1fr)_auto]">
        <div className="space-y-3">
          <div className="skeleton h-9 w-72 max-w-full rounded-lg" />
          <div className="skeleton h-5 w-96 max-w-full rounded-md" />
        </div>
        <div className="skeleton h-8 w-28 justify-self-start rounded-full" />
      </div>
      <div className="skeleton mb-8 h-9 w-full max-w-2xl rounded-full" />
      <PanelsSkeleton />
    </div>
  );
}
