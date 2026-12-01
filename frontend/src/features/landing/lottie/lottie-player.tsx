"use client";

import { LottieLight, type LottieHandle } from "lottie-react";
import { useEffect, useRef, useState } from "react";
import { refreshScroll } from "@/hooks/use-scrub";
import { STILL_FRAME } from "./animations";
import type { LottieAnimation } from "./build";

type Props = {
  animation: LottieAnimation;
  /** Loop while true; otherwise hold still. */
  playing: boolean;
  /** While not playing, show the finished picture instead of the frame it stopped on (reduced motion). */
  still: boolean;
};

/**
 * The part that needs lottie-web, loaded on demand by `LottieFigure`. It uses the light build:
 * SVG only, no expressions, no eval. Playback is slow (0.6x) so the loop stays in the background.
 */
export default function LottiePlayer({ animation, playing, still }: Props) {
  const handle = useRef<LottieHandle>(null);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    const lottie = handle.current;
    if (!ready || !lottie) return;
    if (playing) return lottie.play();
    lottie.pause();
    if (still) lottie.seek(STILL_FRAME);
  }, [ready, playing, still]);

  return (
    <LottieLight
      src={animation}
      loop
      speed={0.6}
      autoplay={false}
      lottieRef={handle}
      subscriptions={{
        ready: () => {
          setReady(true);
          // The box is reserved, so nothing should move, but late content is how trigger positions go stale.
          refreshScroll();
        },
      }}
      className="size-full"
    />
  );
}
