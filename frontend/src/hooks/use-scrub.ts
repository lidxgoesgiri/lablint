"use client";

import { useEffectEvent, useLayoutEffect, useRef, type RefObject } from "react";
import { useDeviceTier } from "./use-device-tier";
import { useReducedMotion } from "./use-reduced-motion";

type Gsap = typeof import("gsap").gsap;
type ScrollTriggerPlugin = typeof import("gsap/ScrollTrigger").ScrollTrigger;

/** What a section gets to build its scroll-linked animation with. */
export type Scrub = {
  gsap: Gsap;
  ScrollTrigger: ScrollTriggerPlugin;
  /** The element the ref is on. Selector strings in the setup only match inside it. */
  root: HTMLElement;
  /** Below 768px: nothing pins. */
  small: boolean;
  /** Four cores or fewer: leave out the purely decorative layers. */
  low: boolean;
  /** Smoothing for `scrub`, in seconds. Shorter on touch screens, where the finger leads the page. */
  scrub: number;
  /** A distance in px for this screen: half as far on small screens. */
  travel: (px: number) => number;
};

let loaded: Promise<{ gsap: Gsap; ScrollTrigger: ScrollTriggerPlugin }> | undefined;
let remeasure = () => {};
let land = () => {};
let landing = false;

/**
 * A link to #features is followed before the pinned section has added its scroll length, so the
 * browser's jump lands short of the target. This goes there again: right after the triggers are
 * made and after their first measurement, and never once the visitor has scrolled.
 */
function landOnHash() {
  let moved = false;
  for (const type of ["wheel", "touchstart", "keydown", "pointerdown"]) {
    window.addEventListener(type, () => (moved = true), { once: true, passive: true });
  }
  land = () => {
    if (moved || location.hash.length < 2) return;
    document.getElementById(decodeURIComponent(location.hash.slice(1)))?.scrollIntoView();
  };
}

/** GSAP and ScrollTrigger, fetched once and only when a page scrolls with them (docs/ui-ux.md 7.1). */
export function loadGsap() {
  if (loaded) return loaded;
  landOnHash();
  loaded = Promise.all([import("gsap"), import("gsap/ScrollTrigger")]).then(([{ gsap }, { ScrollTrigger }]) => {
    gsap.registerPlugin(ScrollTrigger);
    const measured = () => {
      ScrollTrigger.removeEventListener("refresh", measured);
      land();
      land = () => {};
    };
    ScrollTrigger.addEventListener("refresh", measured);
    let timer = 0;
    remeasure = () => {
      window.clearTimeout(timer);
      timer = window.setTimeout(() => {
        // Sorted first: a pin only pushes the triggers below it when they are measured after it.
        ScrollTrigger.sort();
        ScrollTrigger.refresh(true);
      }, 200);
    };
    // Trigger positions are measured once. Late fonts move them, and so does anything else that
    // changes the height of the page, so measure again whenever that happens.
    void document.fonts.ready.then(remeasure);
    new ResizeObserver(remeasure).observe(document.body);
    // A refresh pauses every scrub that is still catching up with the scroll, and where the
    // trigger did not move it leaves the animation short of its place until the next scroll.
    // Put each one exactly where the scroll is.
    ScrollTrigger.addEventListener("refresh", () => {
      for (const trigger of ScrollTrigger.getAll()) {
        if (typeof trigger.vars.scrub === "number") trigger.animation?.totalProgress(trigger.progress);
      }
    });
    return { gsap, ScrollTrigger };
  });
  return loaded;
}

/** Measures every trigger again. For content that arrives late, such as the Lottie figures. */
export function refreshScroll() {
  remeasure();
}

/**
 * Scroll-linked animation for one element and what is inside it (docs/ui-ux.md 4.3). The setup
 * builds tweens with `scrollTrigger: { scrub }`, so progress follows the scroll position in both
 * directions and nothing is ever used up.
 *
 * Until GSAP has loaded, and always under reduced motion, the element is simply as the markup
 * left it. Start states therefore come from the tween (`fromTo`), never from a class that hides.
 *
 * A new `rebuild` value builds the tweens again, for a setup that reads something that changed.
 */
export function useScrub<T extends HTMLElement>(setup: (scrub: Scrub) => void, rebuild?: unknown): RefObject<T | null> {
  const ref = useRef<T>(null);
  const reduced = useReducedMotion();
  const { coarse, low } = useDeviceTier();
  const build = useEffectEvent(setup);

  // A layout effect, so the revert runs before React detaches the element: a pin moves it into a
  // spacer, and React cannot remove a node from a parent it no longer has.
  useLayoutEffect(() => {
    const root = ref.current;
    if (!root || reduced) return;
    let revert = () => {};
    let cancelled = false;
    void loadGsap().then(({ gsap, ScrollTrigger }) => {
      if (cancelled) return;
      // matchMedia is a context: it scopes selectors to `root`, reverts every tween and trigger
      // made inside it, and builds them again when the page crosses the breakpoint.
      const media = gsap.matchMedia(root);
      media.add({ small: "(max-width: 767px)", wide: "(min-width: 768px)" }, (context) => {
        const small = Boolean(context.conditions?.small);
        build({
          gsap,
          ScrollTrigger,
          root,
          small,
          low,
          scrub: coarse ? 0.6 : 0.8,
          travel: (px) => (small ? px / 2 : px),
        });
      });
      revert = () => media.revert();
      remeasure();
      // One microtask for the whole page: it runs after every section has made its triggers.
      if (!landing) {
        landing = true;
        queueMicrotask(() => {
          landing = false;
          land();
        });
      }
    });
    return () => {
      cancelled = true;
      revert();
    };
  }, [reduced, coarse, low, rebuild]);

  return ref;
}
