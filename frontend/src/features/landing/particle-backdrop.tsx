"use client";

import { useEffect, useRef, useState } from "react";
import { useDeviceTier } from "@/hooks/use-device-tier";
import { useReducedMotion } from "@/hooks/use-reduced-motion";
import { useTheme } from "@/lib/theme";
import { cn } from "@/lib/utils";
import { LINK, REACH, createField, resizeField, stepField, type Field, type Pointer } from "./particle-field";

/** A color token such as `--particle-bright`, which globals.css writes as #rrggbb. */
function token(name: string): string {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
}

/** A #rrggbb color at the given alpha. Anything else comes back transparent. */
export function withAlpha(color: string, alpha: number): string {
  const hex = /^#([0-9a-f]{2})([0-9a-f]{2})([0-9a-f]{2})$/i.exec(color);
  if (!hex) return "transparent";
  const [r, g, b] = hex.slice(1).map((pair) => parseInt(pair, 16));
  return `rgba(${r}, ${g}, ${b}, ${alpha})`;
}

type Colors = { bright: string; dim: string; clear: string };

function readColors(): Colors {
  const bright = token("--particle-bright");
  // A beam fades to its own color at zero alpha, not to transparent black.
  return { bright, dim: token("--particle-dim"), clear: withAlpha(bright, 0) };
}

function line(ctx: CanvasRenderingContext2D, x1: number, y1: number, x2: number, y2: number) {
  ctx.beginPath();
  ctx.moveTo(x1, y1);
  ctx.lineTo(x2, y2);
  ctx.stroke();
}

/** One frame: the beams, then the lines between glyphs that are close, then the glyphs. */
function paint(ctx: CanvasRenderingContext2D, field: Field, pointer: Pointer | null, { bright, dim, clear }: Colors) {
  ctx.clearRect(0, 0, field.width, field.height);

  ctx.lineWidth = 1.5;
  for (const { x, y, length, alpha } of field.beams) {
    const fade = ctx.createLinearGradient(x, y, x, y + length);
    fade.addColorStop(0, bright);
    fade.addColorStop(1, clear);
    ctx.globalAlpha = alpha;
    ctx.strokeStyle = fade;
    line(ctx, x, y, x, y + length);
  }

  ctx.lineWidth = 0.5;
  ctx.strokeStyle = dim;
  field.particles.forEach((a, i) => {
    for (let j = i + 1; j < field.particles.length; j++) {
      const b = field.particles[j];
      const gap = Math.hypot(a.x - b.x, a.y - b.y);
      if (gap >= LINK) continue;
      ctx.globalAlpha = 0.5 * (1 - gap / LINK);
      line(ctx, a.x, a.y, b.x, b.y);
    }
  });

  for (const { x, y, glyph } of field.particles) {
    // From 1 at the pointer down to 0 at the edge of its reach.
    const pull = pointer ? 1 - Math.hypot(x - pointer.x, y - pointer.y) / REACH : 0;
    if (pointer && pull > 0) {
      ctx.globalAlpha = pull;
      ctx.strokeStyle = bright;
      line(ctx, x, y, pointer.x, pointer.y);
    }
    ctx.globalAlpha = 1;
    ctx.fillStyle = pull > 0 ? bright : dim;
    ctx.fillText(glyph, x, y);
  }
}

/**
 * Background of the landing page (docs/ui-ux.md 4.1): the digits and signs of a lab report sink
 * through the window, joined by faint lines where they come close, while beams rise past them.
 * Near the pointer the glyphs light up and keep changing. All of it is one 2D canvas in brand
 * colors. It stays where it is behind the page, and the page scrolls over it.
 *
 * Reduced motion and weak devices get no canvas at all: the page color is their whole background.
 *
 * The canvas is drawn at 70% in the dark theme and 40% in the light one, and its brightest pixel
 * is `--particle-bright` at full alpha. How much of that shows is up to what lies over it: every
 * block of the page covers the field as far as its text needs (`hero-veil` and `field-cover` in
 * globals.css). A theme switch only recolors the field; the glyphs stay where they are.
 */
export function ParticleBackdrop() {
  const canvas = useRef<HTMLCanvasElement>(null);
  const { low, coarse } = useDeviceTier();
  const reduced = useReducedMotion();
  const { resolved } = useTheme();
  const [live, setLive] = useState(false);
  const colors = useRef<Colors | null>(null);
  const animated = !reduced && !low;

  useEffect(() => {
    colors.current = readColors();
  }, [resolved]);

  useEffect(() => {
    const el = canvas.current;
    const ctx = el?.getContext("2d");
    if (!el || !ctx) return;
    const font = `12px ${getComputedStyle(el).fontFamily}`;
    let field = createField(0, 0);
    // Where the pointer is in the window, which is where it is on the canvas too.
    let pointer: Pointer | null = null;
    let frame = 0;
    let last = 0;

    const resize = () => {
      // Sharp on dense screens, at no more than four device pixels per CSS pixel.
      const ratio = Math.min(window.devicePixelRatio, 2);
      el.width = Math.round(el.clientWidth * ratio);
      el.height = Math.round(el.clientHeight * ratio);
      // A new size resets everything the context was told.
      ctx.scale(ratio, ratio);
      ctx.font = font;
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      field = resizeField(field, el.clientWidth, el.clientHeight);
    };
    const draw = (now: number) => {
      frame = requestAnimationFrame(draw);
      stepField(field, (now - last) / 1000, pointer);
      last = now;
      if (colors.current) paint(ctx, field, pointer, colors.current);
    };
    // The canvas fades in with its first frame, not while it is still empty. A tab opened in the
    // background holds that frame until it is shown, and `visibility` asks for it again then.
    const start = () => {
      frame = requestAnimationFrame((now) => {
        setLive(true);
        last = now;
        draw(now);
      });
    };
    // No frames while the tab is hidden; back from where it was, not with one long step.
    const visibility = () => {
      cancelAnimationFrame(frame);
      if (!document.hidden) start();
    };
    const follow = (event: PointerEvent) => {
      pointer = { x: event.clientX, y: event.clientY };
    };
    const lose = () => {
      pointer = null;
    };

    const sizes = new ResizeObserver(resize);
    sizes.observe(el);
    start();
    document.addEventListener("visibilitychange", visibility);
    if (!coarse) {
      window.addEventListener("pointermove", follow, { passive: true });
      document.documentElement.addEventListener("pointerleave", lose);
    }

    return () => {
      cancelAnimationFrame(frame);
      sizes.disconnect();
      document.removeEventListener("visibilitychange", visibility);
      window.removeEventListener("pointermove", follow);
      document.documentElement.removeEventListener("pointerleave", lose);
    };
  }, [animated, coarse]);

  if (!animated) return null;
  return (
    <canvas
      ref={canvas}
      aria-hidden
      // As tall as the window gets, so a phone that hides its address bar leaves no gap below it.
      className={cn(
        "pointer-events-none fixed inset-x-0 top-0 -z-10 h-lvh w-full font-mono transition-opacity duration-1000",
        live ? "opacity-40 dark:opacity-70" : "opacity-0",
      )}
    />
  );
}
