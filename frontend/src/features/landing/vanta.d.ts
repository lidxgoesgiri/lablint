// Minimal declarations for the two untyped packages behind the hero background.

declare module "vanta/dist/vanta.net.min" {
  export type VantaNetOptions = {
    el: HTMLElement;
    /** three.js namespace, or the subset in ./vanta-three. */
    THREE: unknown;
    mouseControls?: boolean;
    touchControls?: boolean;
    gyroControls?: boolean;
    minHeight?: number;
    minWidth?: number;
    /** Divides the device pixel ratio the canvas renders at. */
    scale?: number;
    scaleMobile?: number;
    color?: number;
    backgroundColor?: number;
    backgroundAlpha?: number;
    points?: number;
    maxDistance?: number;
    spacing?: number;
    showDots?: boolean;
  };
  export type VantaEffect = {
    destroy(): void;
    /** The three.js renderer, until `destroy()` clears it. */
    renderer: { forceContextLoss(): void } | null;
  };
  const NET: (options: VantaNetOptions) => VantaEffect;
  export default NET;
}

// three r134 ships no types and only a few of its classes are passed through to Vanta.
declare module "three";
