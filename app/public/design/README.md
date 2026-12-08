# Lamp & Leaf — UI prototype

A clickable, mobile-first prototype of the new MySenpai direction. It is intentionally
outside the React app so the live product is not half-redesigned while we choose a direction.

## Open it

With the Vite dev server running:

```text
http://localhost:5173/design/index.html
```

Use a 390 × 844 viewport (or a phone). The prototype:

- logs in with the demo account;
- shows the lamp/streak card and the six-question path;
- plays the six-question card deck, with swipe-up, spoken hint and type sheets;
- ends with the “Daily Leaf” paparazzi celebration;
- shows the compressed session note;
- has a sound toggle, reduced-motion support, and a demo reset in the avatar sheet.

## Files

- `index.html` — screens, SVG sprite, celebration and sheet shells.
- `design.css` — tokens, layouts, cards, motion, mobile rules.
- `design.js` — state, swipe, sound synthesis, confetti, demo data.

There are no external fonts, images, audio files, or runtime dependencies. Sound is
synthesized with WebAudio; confetti is a small canvas routine.

## What this is not

This is not wired to the FastAPI session, the real auth, or the real transcript. It uses the
six seeded `Nutrition in Plants` questions and their key points so the feel is honest. The
production rules are in `.opencode/skills/interface-craft/references/mysenpai.md`; this prototype is
the visual reference.

## QA seams

- `window.__lamp` exposes the demo state and `completeChapter()` / `showCelebration()` for
  screenshots and QA.
- `prefers-reduced-motion: reduce` removes flashes, confetti, card flight and the flame loop.
- The app frame follows `visualViewport.height` through `--app-height`, with `100dvh` as the
  fallback, safe-area padding, and no body scroll. The mic dock stays visible down to 320 × 568.
- Transient toasts sit above the card, never over the mic.
