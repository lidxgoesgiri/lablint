/**
 * What the hero lays over the page's particle field (particle-backdrop.tsx), all of it plain CSS
 * and always there: a veil in the page color that decides how much of the field shows behind the
 * copy (`hero-veil` in globals.css), then a soft desk-lamp light and graph paper. Under reduced
 * motion and on weak devices there is no field, and the light and the paper are the whole
 * background.
 */
export function HeroBackdrop() {
  return (
    <>
      {/* Outside the layer below, which lags behind while the hero scrolls away: the veil has to
          stay where the copy is. */}
      <div aria-hidden className="hero-veil pointer-events-none absolute inset-0 -z-10" />
      <div aria-hidden data-hero="backdrop" className="pointer-events-none absolute inset-0 -z-10 overflow-hidden">
        <div className="absolute inset-0 bg-[radial-gradient(60rem_circle_at_72%_28%,rgb(255_244_230/0.075),transparent_65%)]" />
        <div className="absolute inset-0 [background-image:linear-gradient(rgb(255_244_230/0.04)_1px,transparent_1px),linear-gradient(90deg,rgb(255_244_230/0.04)_1px,transparent_1px)] [background-size:48px_48px] [mask-image:radial-gradient(ellipse_at_center,black_30%,transparent_75%)]" />
      </div>
    </>
  );
}
