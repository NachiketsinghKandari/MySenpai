# PWA implementation notes

Shipped 6 Dec 2026. Research is in `pwa-research.md`; the original proposed plan is
`pwa-plan.md`. This file records what actually shipped and why it differs.

## What ships

- `app/public/manifest.webmanifest` — id `/`, start_url `/`, scope `/`, standalone,
  paper `#f3ebdc`, icons 192 / 512 / maskable 512.
- `app/public/sw.js` — hand-written, no Workbox. Network-first navigation with a 3 s
  timeout and cached shell fallback; cache-first hashed `/assets`; stale-while-revalidate
  for the manifest/icons; `/api`, `/ws`, `/design`, non-GET, Range, audio and video bypassed.
  `cache.match(..., { ignoreVary: true })` is required because Vite preview and some hosts
  send `Vary: Origin` on assets.
- `app/public/icons/` — opaque 192, 512, padded maskable 512, and apple-touch 180.
- `app/public/favicon.svg` — Lamp & Leaf diya (ink `#17251f`, gold `#e0a63c`, paper `#f3ebdc`).
- `app/index.html` — manifest, apple-touch icon, `apple-mobile-web-app-*`,
  `mobile-web-app-capable`, `viewport-fit=cover`, pre-mount `beforeinstallprompt` capture.
- `app/src/lib/pwa.ts` — install state and prompt handling.
- `app/src/components/InstallApp.tsx` — the install row and the iOS instructions sheet.
- `app/src/install.css` — install surfaces only.
- `app/src/mobile.css`, `student-mobile.css`, `recite-mobile.css`, `teacher-mobile.css` —
  the mobile correction layers.
- `app/vercel.json`, `app/nginx.conf` — manifest MIME, no-cache for HTML/SW/manifest,
  immutable hashed assets.

## Install placement

Two mutually exclusive surfaces, one per view:

1. **Signed-out login:** a quiet `Install app` / `Add to Home Screen` row inside the form
   card, under `New here? Create an account`. This is the pre-sign-in path. On iOS the
   installed app does not inherit `localStorage`, so installing after sign-in means a second
   sign-in. The sheet says so.
2. **Signed-in account popover:** the same row above Sign out, for students and teachers.
   There is no header button, no home/studio card, and no banner.

The row disappears when the app is already running standalone, when the platform cannot
install, or after a dismissal (30-day snooze). There is no "Installed" row and no success
toast; the browser's own confirmation is the confirmation.

## State machine

`installed | available | ios-manual | unsupported`

- `installed`: `navigator.standalone`, `display-mode: standalone/minimal-ui`, or (iOS only)
  `display-mode: fullscreen`. Never inferred from a missing `beforeinstallprompt`.
- `available`: Chromium supplied the event and it is still in memory.
- `ios-manual`: iPhone/iPad Safari or any iOS browser, unless in an in-app browser.
- `unsupported`: everything else, in-app browsers, or an active snooze.

`appinstalled` and `display-mode` changes update the state live. The prompt is consumed
once; accept hides the row, dismiss snoozes it 30 days, failure shows the existing toast
and waits for a new event.

## Offline identity

`AuthProvider` now caches the last `ApiUser` under `mysenpai:user` and keeps the token on a
network failure. It clears both only on a real HTTP 401. This lets an installed app open to
the last known surface while offline instead of throwing the child back to sign-in.

## Verification

- `cd app && npm run build` — passes.
- `node --check app/public/sw.js` — passes.
- Chrome DevTools `Page.getInstallabilityErrors` — `[]`.
- Manifest parse — no errors; all three icons return 200 `image/png`.
- Service worker — `shell-v2` and `assets-v2` populated; offline reload renders the shell.
- `320x568` — no horizontal overflow on home, login, teacher studio, recitation setup or
  live deck; the home CTA, recitation start, upload action, mic and deck controls are visible.
- `390x844` — install row visible on login and in the teacher/student account popover.
- Standalone emulation — install row count is 0.
- Account popover at 320 — 280px wide, row 44px high, dismissal writes the snooze key.
- Reduced motion — install sheet animation is `none`.
- `prefers-reduced-motion` and 200% text — no horizontal clip on home.

## Deliberately not done

No Workbox, no `vite-plugin-pwa`, no push, no background sync, no analytics, no
`getInstalledRelatedApps`, no token in `start_url`, no offline API data.
