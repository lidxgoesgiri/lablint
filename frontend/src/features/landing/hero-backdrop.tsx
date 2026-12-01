"use client";

import type { VantaEffect } from "vanta/dist/vanta.net.min";
import { useEffect, useRef, useState } from "react";
import { AmbientToggle } from "@/components/motion/ambient-toggle";
import { useAmbientPaused } from "@/hooks/use-ambient-motion";
import { useDeviceTier } from "@/hooks/use-device-tier";
import { useReducedMotion } from "@/hooks/use-reduced-motion";
import { cn } from "@/lib/utils";

let gpu: boolean | undefined;

/**
 * WebGL on a real GPU, checked once per page. A software renderer counts as none: it would draw
 * the network on the CPU and cost scroll frames. Browsers report one through
 * `failIfMajorPerformanceCaveat`; the renderer name catches those that do not (headless Chromium).
 */
function hasGpuWebGL(): boolean {
  if (gpu !== undefined) return gpu;
  try {
    const options: WebGLContextAttributes = { failIfMajorPerformanceCaveat: true };
    const canvas = document.createElement("canvas");
    const gl = canvas.getContext("webgl2", options) ?? canvas.getContext("webgl", options);
    const info = gl?.getExtension("WEBGL_debug_renderer_info");
    const renderer = gl && info ? String(gl.getParameter(info.UNMASKED_RENDERER_WEBGL)) : "";
    // Browsers cap the number of live contexts, so the probe gives its own back straight away.
    gl?.getExtension("WEBGL_lose_context")?.loseContext();
    gpu = Boolean(gl) && !/swiftshader|llvmpipe|software/i.test(renderer);
  } catch {
    gpu = false;
  }
  return gpu;
}

/** A color token such as `--primary` (written as #rrggbb in globals.css) as the number Vanta wants. */
function token(name: string): number {
  return parseInt(getComputedStyle(document.documentElement).getPropertyValue(name).trim().slice(1), 16);
}

/**
 * Hero background (docs/ui-ux.md 4.1): a Vanta NET network in brand colors over a static gradient.
 *
 * The gradient and grid are plain CSS and always there: they are the whole background under
 * reduced motion, without GPU WebGL, on weak devices, on one-column layouts, and until Vanta has
 * loaded. Vanta and three.js load in an idle moment after the headline has painted, so they never
 * sit on the critical path. Vanta has no pause, so the effect is destroyed while the hero is off
 * screen, the tab is hidden or the visitor paused motion, and built again when it is needed.
 *
 * Contrast decides where the network may show. Its lines add up and its dots are lit, so single
 * pixels reach pure white. Muted copy keeps 4.5:1 over white only while the layer stays under
 * about 20% opacity. On two columns a mask holds it below that across the copy and lets it reach
 * full strength beside the example card. On one column the copy covers the whole hero, and a
 * network that faint is not worth a WebGL context on a phone, so it does not load there at all.
 */
export function HeroBackdrop() {
  const host = useRef<HTMLDivElement>(null);
  const mount = useRef<HTMLDivElement>(null);
  const tier = useDeviceTier();
  const reduced = useReducedMotion();
  const paused = useAmbientPaused();
  const [live, setLive] = useState(false);
  // Once the network has run on this device, keep the pause control around so it can be resumed.
  const [capable, setCapable] = useState(false);
  const { low, coarse } = tier;

  useEffect(() => {
    const root = host.current;
    const el = mount.current;
    if (!root || !el || reduced || low || paused) return;
    // Tailwind's `lg`: from here up the hero has two columns.
    const columns = window.matchMedia("(min-width: 64rem)");
    let effect: VantaEffect | null = null;
    let visible = false;
    let disposed = false;

    const wanted = () => visible && !document.hidden && columns.matches;
    const start = async () => {
      if (effect || !hasGpuWebGL()) return;
      const [{ default: NET }, THREE] = await Promise.all([import("vanta/dist/vanta.net.min"), import("./vanta-three")]);
      // The hero may have scrolled away, or the tab gone to the background, while the chunks loaded.
      if (disposed || effect || !wanted()) return;
      try {
        effect = NET({
          el,
          THREE,
          mouseControls: !coarse,
          touchControls: false,
          gyroControls: false,
          points: 9,
          maxDistance: 21,
          spacing: 17,
          color: token("--primary"),
          backgroundColor: token("--background"),
          backgroundAlpha: 0,
        });
      } catch {
        return; // no usable WebGL context after all: the static background stays
      }
      setLive(true);
      setCapable(true);
    };
    const stop = () => {
      if (!effect) return;
      // destroy() drops the renderer but leaves its WebGL context to the garbage collector. This
      // effect is rebuilt every time the hero comes back, so the context is released here instead.
      const renderer = effect.renderer;
      effect.destroy();
      renderer?.forceContextLoss();
      effect = null;
    };
    const sync = () => {
      if (wanted()) return void start();
      stop();
      setLive(false);
    };

    const io = new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting;
      sync();
    });
    const begin = () => io.observe(root);
    // Safari only got requestIdleCallback recently, hence the timer fallback.
    const hasIdle = typeof window.requestIdleCallback === "function";
    const idle = hasIdle ? window.requestIdleCallback(begin, { timeout: 2500 }) : window.setTimeout(begin, 300);
    document.addEventListener("visibilitychange", sync);
    columns.addEventListener("change", sync);

    return () => {
      disposed = true;
      if (hasIdle) window.cancelIdleCallback(idle);
      else window.clearTimeout(idle);
      io.disconnect();
      document.removeEventListener("visibilitychange", sync);
      columns.removeEventListener("change", sync);
      stop();
    };
  }, [reduced, low, coarse, paused]);

  const showNetwork = live && !paused && !reduced;

  return (
    <>
      <div ref={host} aria-hidden className="pointer-events-none absolute inset-0 -z-10 overflow-hidden">
        {/* Static fallback: a soft desk-lamp light, and graph paper that steps back once the network is up. */}
        <div className="absolute inset-0 bg-[radial-gradient(60rem_circle_at_72%_28%,rgb(255_244_230/0.075),transparent_65%)]" />
        <div
          className={cn(
            "absolute inset-0 transition-opacity duration-1000 [background-image:linear-gradient(rgb(255_244_230/0.04)_1px,transparent_1px),linear-gradient(90deg,rgb(255_244_230/0.04)_1px,transparent_1px)] [background-size:48px_48px] [mask-image:radial-gradient(ellipse_at_center,black_30%,transparent_75%)]",
            showNetwork ? "opacity-0" : "opacity-100",
          )}
        />
        {/* Vanta appends its canvas here. The mask is the contrast rule above: at the right edge of
            the copy (about 52% along this gradient at 1024px, less on wider screens) it passes 39%,
            which leaves the network at 18% there. */}
        <div
          ref={mount}
          className={cn(
            "absolute inset-0 transition-opacity duration-1000 [mask-image:linear-gradient(100deg,transparent_34%,black_80%)]",
            showNetwork ? "opacity-45" : "opacity-0",
          )}
        />
      </div>
      {/* Its label sits where the network is strongest, so it gets a solid backing of its own. */}
      {capable && <AmbientToggle className="absolute right-4 bottom-4 z-10 border border-border bg-surface" />}
    </>
  );
}
