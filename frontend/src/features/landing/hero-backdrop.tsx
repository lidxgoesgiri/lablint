"use client";

import { useEffect, useRef, useState } from "react";
import { useDeviceTier } from "@/hooks/use-device-tier";
import { useReducedMotion } from "@/hooks/use-reduced-motion";
import { cn } from "@/lib/utils";
import { LINK, REACH, createField, resizeField, stepField, type Field, type Pointer } from "./particle-field";

/** A color token such as `--primary`, which globals.css writes as #rrggbb. */
function token(name: string): string {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
}

function line(ctx: CanvasRenderingContext2D, x1: number, y1: number, x2: number, y2: number) {
  ctx.beginPath();
  ctx.moveTo(x1, y1);
  ctx.lineTo(x2, y2);
  ctx.stroke();
}

/** One frame: the beams, then the lines between glyphs that are close, then the glyphs. */
function paint(ctx: CanvasRenderingContext2D, field: Field, pointer: Pointer | null, bright: string, dim: string) {
  ctx.clearRect(0, 0, field.width, field.height);

  ctx.lineWidth = 1.5;
  for (const { x, y, length, alpha } of field.beams) {
    const fade = ctx.createLinearGradient(x, y, x, y + length);
    fade.addColorStop(0, bright);
    fade.addColorStop(1, `${bright}00`);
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
 * Hero background (docs/ui-ux.md 4.1): the digits and signs of a lab report sink through the hero,
 * joined by faint lines where they come close, while beams rise past them. Near the pointer the
 * glyphs light up and keep changing. All of it is one 2D canvas in brand colors, over a static
 * gradient and graph paper.
 *
 * The gradient and the graph paper are plain CSS and always there. They are the whole background
 * under reduced motion and on weak devices, which get no canvas at all. The loop runs only while
 * the hero is on screen.
 *
 * Contrast decides how strong the field may be. Its brightest pixel is `--primary` at full alpha,
 * and it can pass over a line of the graph paper where the lamp glow is strongest. On one column
 * the copy covers the whole hero, so the whole layer stays at 14%: over that pixel muted copy
 * keeps 4.8:1 and the highlighted keyword 4.6:1. On two columns the layer is stronger, and a mask
 * keeps the copy and the navigation links at 4.6:1 or better.
 */
export function HeroBackdrop() {
  const canvas = useRef<HTMLCanvasElement>(null);
  const { low, coarse } = useDeviceTier();
  const reduced = useReducedMotion();
  const [live, setLive] = useState(false);
  const animated = !reduced && !low;

  useEffect(() => {
    const el = canvas.current;
    const ctx = el?.getContext("2d");
    if (!el || !ctx) return;
    const bright = token("--primary");
    const dim = token("--muted-foreground");
    const font = `12px ${getComputedStyle(el).fontFamily}`;
    let field = createField(0, 0);
    // Where the pointer is in the window. The canvas moves under it while the page scrolls.
    let cursor: Pointer | null = null;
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
      const box = cursor && el.getBoundingClientRect();
      const pointer = cursor && box ? { x: cursor.x - box.left, y: cursor.y - box.top } : null;
      stepField(field, (now - last) / 1000, pointer);
      last = now;
      paint(ctx, field, pointer, bright, dim);
    };
    const follow = (event: PointerEvent) => {
      cursor = { x: event.clientX, y: event.clientY };
    };
    const lose = () => {
      cursor = null;
    };

    const sizes = new ResizeObserver(resize);
    sizes.observe(el);
    const io = new IntersectionObserver((entries) => {
      cancelAnimationFrame(frame);
      if (!entries[entries.length - 1].isIntersecting) return;
      frame = requestAnimationFrame(draw);
      setLive(true);
    });
    io.observe(el);
    if (!coarse) {
      window.addEventListener("pointermove", follow, { passive: true });
      document.documentElement.addEventListener("pointerleave", lose);
    }

    return () => {
      cancelAnimationFrame(frame);
      sizes.disconnect();
      io.disconnect();
      window.removeEventListener("pointermove", follow);
      document.documentElement.removeEventListener("pointerleave", lose);
    };
  }, [animated, coarse]);

  return (
    <div aria-hidden data-hero="backdrop" className="pointer-events-none absolute inset-0 -z-10 overflow-hidden">
      {/* Always there: a soft desk-lamp light and graph paper. The field drifts over both. */}
      <div className="absolute inset-0 bg-[radial-gradient(60rem_circle_at_72%_28%,rgb(255_244_230/0.075),transparent_65%)]" />
      <div className="absolute inset-0 [background-image:linear-gradient(rgb(255_244_230/0.04)_1px,transparent_1px),linear-gradient(90deg,rgb(255_244_230/0.04)_1px,transparent_1px)] [background-size:48px_48px] [mask-image:radial-gradient(ellipse_at_center,black_30%,transparent_75%)]" />
      {/* The opacity and the mask are the contrast rule above. On two columns the right edge of
          the copy lies about 52% along the mask's gradient at 1024px (less on wider screens).
          The mask holds the field at 17% there and at 20% a little further, at 55%. Past that,
          where no copy lies, the field rises to its full 70%. */}
      {animated && (
        <canvas
          ref={canvas}
          className={cn(
            "absolute inset-0 size-full font-mono transition-opacity duration-1000 lg:[mask-image:linear-gradient(100deg,transparent_34%,rgb(0_0_0/0.29)_55%,black_80%)]",
            live ? "opacity-14 lg:opacity-70" : "opacity-0",
          )}
        />
      )}
    </div>
  );
}
