/**
 * Mobile viewport height for full-bleed screens (the recitation deck).
 *
 * The on-screen keyboard shrinks the visual viewport, but browsers also
 * wobble its height for the address bar, the IME suggestion strip and pinch
 * zoom. Writing every wobble to `--app-height` reflows the page while the
 * caret is in a field, and some browsers answer that by closing the keyboard
 * mid-word. So: ignore zoom, ignore sub-keyboard jitter, and let only a real
 * height change (keyboard open/close, rotation) move the layout.
 */

/** Changes smaller than this are browser chrome noise, not the keyboard. */
const HEIGHT_JITTER_PX = 16;

export interface ViewportSize {
  height: number;
  scale: number;
}

export function appHeightFromViewport(
  viewport: ViewportSize | null | undefined,
  fallback: number,
): number | null {
  if (viewport && Number.isFinite(viewport.scale) && Math.abs(viewport.scale - 1) > 0.01) {
    // A pinch zoom shrinks the visual viewport without the app getting shorter.
    return null;
  }
  const height = Math.round(viewport?.height ?? fallback);
  return Number.isFinite(height) && height > 0 ? height : null;
}

export function shouldUpdateAppHeight(next: number | null, current: number): boolean {
  if (next === null) return false;
  return Math.abs(next - current) >= HEIGHT_JITTER_PX;
}
