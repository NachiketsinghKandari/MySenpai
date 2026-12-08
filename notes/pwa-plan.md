# MySenpai PWA implementation plan

> Historical record — the original proposed PWA plan, superseded by `notes/pwa-implementation.md`. Keep for rationale only.

Status: proposed, implementation-ready. Read-only research; no app files were changed.
Date: 2026-12-05.
Scope: installability on Android Chrome and iOS Safari, a small offline shell, and a quiet update
path. No new dependencies, no auth backend change, no offline API data, no push, no Workbox.

## 0. Decision summary

1. **Hand-written manifest + service worker.** Keep `vite.config.ts` and `package.json` as they are.
   `vite-plugin-pwa`/Workbox would add a build-coupled dependency and a precache model this
   single-shell Vite app does not need. Modern Chrome no longer requires a worker for a menu
   install, but a real worker is what prevents the generic offline page and satisfies browsers
   that still look for a fetch handler. Never ship an empty fetch handler.
2. **One new Lamp & Leaf mark, generated into four opaque PNGs.** Replace the legacy teal
   `app/public/favicon.svg` with the prototype's diya mark recolored to the contract trio
   `#17251f` / `#e0a63c` / `#f3ebdc`, then rasterize `192`, `512`, a padded maskable `512`, and
   `apple-touch-icon-180`. Commit the PNGs; the build does not need `rsvg-convert`.
3. **Install UI is an offer, not a gate.** It appears only on the signed-out login screen, and only
   when Chromium supplies a real `beforeinstallprompt` or when the browser is iOS/iPadOS. It never
   appears in an installed app window, and never uses `beforeinstallprompt` absence as proof of
   installation.
4. **Promote install before sign-in.** On iOS the installed web app gets a fresh storage container;
   `localStorage['mysenpai:token']` is not copied. Asking before sign-in avoids the
   "installed and immediately signed out" surprise. Do not put a token in `start_url`.
5. **Fresh HTML online, cached shell offline.** Navigations are network-first with a short timeout
   and a cached `/index.html` fallback. Hashed `/assets/*` are cache-first. `/api`, `/ws`, audio,
   range requests, non-GET, and cross-origin requests are bypassed. The API config banner is
   compile-time state, not an API response; the network-first shell and no-cache headers keep it
   from going stale.
6. **Quiet update prompt only when the worker logic changes.** Normal app deploys update through
   network-first HTML plus new hashed assets; no toast is needed. When `sw.js` itself changes, show
   one "A new version is ready." / "Reload" toast; never `skipWaiting` on install.
7. **Make offline launch honest.** Fix the current auth behavior that clears the token on any
   network error. Keep the token on a network failure, clear it only on HTTP 401, and show a plain
   offline line. No fake offline content and no cached API JSON.

Non-goals: screenshots/shortcuts/launch_handler/getInstalledRelatedApps, push notifications,
background sync, offline audio, offline quiz data, token handoff, auth backend changes.

## 1. Current state and assumptions

- The app is a Vite 6 + React 19 SPA. `app/index.html` is the only HTML entry. `app/public/` is
  copied verbatim into `dist/` by Vite.
- `app/vercel.json` rewrites every path to `/index.html`; Vercel checks the filesystem before
  applying rewrites, so `public/sw.js` and `public/manifest.webmanifest` should still resolve.
  Verify with `curl` after deploy.
- The Docker image builds with `VITE_API_BASE=""`; nginx proxies same-origin `/api` and `/ws`.
  On Vercel, `VITE_API_BASE` points at a separate HTTPS API origin, so API calls are cross-origin.
  The worker bypasses both by path and by origin.
- `app/nginx.conf` has no `/assets/` location today. This plan adds one, because the existing
  `location /` will otherwise serve hashed assets with the shell's revalidation header.
- The auth token is a bearer token in `localStorage` under `mysenpai:token` (`app/src/lib/api.ts`).
  `AuthProvider` currently clears it on **any** `meRequest()` failure, including offline. That is a
  real offline bug and is fixed in §5.
- The live `app/src/styles.css` is still legacy (`--cream: #fbf5e9`, `--paper: #fffdf8`,
  `--teal: #0d5e56`). The Lamp & Leaf contract tokens are `--paper #f3ebdc`,
  `--ink #17251f`, `--gold #e0a63c`. The manifest uses the contract paper for splash/theme. The
  live shell is a few shades lighter, so the Android splash-to-shell transition is slightly
  visible. Do not invent a third paper; a later token migration can set `--cream: #f3ebdc`.
- `ToastProvider` is fire-and-forget with a 4.2 s timer and no action. This plan adds a narrow
  `sticky` + `action` option instead of introducing a second notification pattern.
- The prototype already has the mark we need: `app/public/design/favicon.svg` (dark jade, gold
  diya, paper base). We recolor its background to `#17251f` and its paper to `#f3ebdc`.

## 2. Files to add and change

### 2.0 Exact file list

Add:

- `app/public/manifest.webmanifest`
- `app/public/sw.js`
- `app/public/icons/icon-192.png` (generated)
- `app/public/icons/icon-512.png` (generated)
- `app/public/icons/icon-512-maskable.png` (generated)
- `app/public/icons/apple-touch-icon-180.png` (generated)
- `app/src/lib/pwa.ts`
- `app/src/components/InstallHint.tsx`
- `app/src/components/PwaUpdatePrompt.tsx`

Change:

- `app/public/favicon.svg` (replace the legacy teal sprout with the Lamp & Leaf diya)
- `app/index.html`
- `app/src/main.tsx`
- `app/src/App.tsx`
- `app/src/pages/LoginPage.tsx`
- `app/src/lib/auth.tsx`
- `app/src/lib/api.ts`
- `app/src/components/Toast.tsx`
- `app/src/styles.css`
- `app/vercel.json`
- `app/nginx.conf`

No change:

- `app/package.json`, `app/vite.config.ts`, `app/Dockerfile`, `app/src/components/ConfigNotice.tsx`, the API.

### 2.1 Add `app/public/manifest.webmanifest`

```json
{
  "id": "/",
  "name": "MySenpai — Learn by saying it out loud",
  "short_name": "MySenpai",
  "description": "A warm, voice-first recitation tutor for Indian school students.",
  "lang": "en-IN",
  "dir": "ltr",
  "start_url": "/",
  "scope": "/",
  "display": "standalone",
  "background_color": "#f3ebdc",
  "theme_color": "#f3ebdc",
  "categories": ["education"],
  "icons": [
    {
      "src": "/icons/icon-192.png",
      "sizes": "192x192",
      "type": "image/png",
      "purpose": "any"
    },
    {
      "src": "/icons/icon-512.png",
      "sizes": "512x512",
      "type": "image/png",
      "purpose": "any"
    },
    {
      "src": "/icons/icon-512-maskable.png",
      "sizes": "512x512",
      "type": "image/png",
      "purpose": "maskable"
    }
  ]
}
```

Notes:
- `id` and `start_url` are both `/`; set `id` before the first release so a later `start_url` change
  does not create a second app.
- `start_url` is deliberately `/`, not `/?source=pwa` and not a deep route. No token, no session id,
  no user-specific path.
- `prefer_related_applications` is omitted (it defaults to `false`). `screenshots`, `shortcuts`,
  `launch_handler`, `orientation`, and `related_applications` are deferred. The app is responsive;
  forcing orientation is wrong.
- `theme_color` and `background_color` are opaque hex, as required. No CSS variables, no alpha.
- `purpose: "any"` and `purpose: "maskable"` are separate files. Do not mark one file
  `"any maskable"`.
- `apple-touch-startup-image` is skipped; iOS startup images are optional and would need a matrix
  of device sizes.

### 2.2 Add `app/public/sw.js`

```js
// Hand-written service worker. No Workbox.
// Fresh HTML online, a cached shell offline, hashed assets cache-first.
// /api and /ws are never cached.

const VERSION = 'v1'; // bump only when the caching logic changes
const SHELL_CACHE = `shell-${VERSION}`;
const ASSET_CACHE = `assets-${VERSION}`;
const SHELL_URL = '/index.html';
const NAV_TIMEOUT_MS = 3000;
const MAX_ASSET_ENTRIES = 80;

const PRECACHE = [
  SHELL_URL,
  '/manifest.webmanifest',
  '/favicon.svg',
  '/icons/icon-192.png',
  '/icons/icon-512.png',
  '/icons/icon-512-maskable.png',
  '/icons/apple-touch-icon-180.png',
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    (async () => {
      const cache = await caches.open(SHELL_CACHE);
      await Promise.allSettled(PRECACHE.map((url) => cache.add(url)));
      // The worker did not control the page while its first bundle loaded, so
      // read the shell and cache the hashed assets it references now.
      await precacheShellAssets();
    })(),
  );
});

async function precacheShellAssets() {
  try {
    const response = await fetch(SHELL_URL, { cache: 'no-cache' });
    if (!response.ok) return;

    const html = await response.text();
    const urls = new Set();
    for (const match of html.matchAll(/(?:src|href)="(\/assets\/[^"]+)"/g)) {
      urls.add(match[1]);
    }
    if (!urls.size) return;

    const cache = await caches.open(ASSET_CACHE);
    await Promise.allSettled([...urls].map((url) => cache.add(url)));
  } catch {
    // The next online navigation will fill the asset cache.
  }
}

self.addEventListener('activate', (event) => {
  event.waitUntil(
    (async () => {
      const keep = new Set([SHELL_CACHE, ASSET_CACHE]);
      for (const name of await caches.keys()) {
        if (!keep.has(name)) await caches.delete(name);
      }
      await self.clients.claim();
    })(),
  );
});

// The page asks for this after the user accepts the update toast.
// Never skipWaiting on install: that can mix an old bundle with new endpoints.
self.addEventListener('message', (event) => {
  if (event.data && event.data.type === 'SKIP_WAITING') {
    self.skipWaiting();
  }
});

self.addEventListener('fetch', (event) => {
  const { request } = event;
  if (request.method !== 'GET') return;

  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;
  if (url.pathname === '/api' || url.pathname.startsWith('/api/')) return;
  if (url.pathname === '/ws' || url.pathname.startsWith('/ws/')) return;
  if (request.headers.has('range')) return;
  if (request.destination === 'audio' || request.destination === 'video') return;

  if (isStaticPwaAsset(url.pathname)) {
    event.respondWith(staleWhileRevalidate(event, request, SHELL_CACHE));
    return;
  }

  if (request.mode === 'navigate') {
    event.respondWith(networkFirstShell(request));
    return;
  }

  if (url.pathname.startsWith('/assets/')) {
    event.respondWith(cacheFirstAsset(request));
  }
});

async function networkFirstShell(request) {
  const cache = await caches.open(SHELL_CACHE);
  const cached = await cache.match(SHELL_URL);

  // With nothing to fall back to, wait for the network instead of aborting
  // a slow first load after three seconds.
  if (!cached) {
    try {
      const fresh = await fetch(request);
      if (isShellResponse(fresh)) await safePut(cache, SHELL_URL, fresh.clone());
      return fresh;
    } catch {
      return offlineResponse();
    }
  }

  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), NAV_TIMEOUT_MS);

  try {
    const fresh = await fetch(request, { signal: controller.signal });
    if (isShellResponse(fresh)) await safePut(cache, SHELL_URL, fresh.clone());
    return fresh.ok ? fresh : cached;
  } catch {
    return cached;
  } finally {
    clearTimeout(timer);
  }
}

async function cacheFirstAsset(request) {
  const cache = await caches.open(ASSET_CACHE);
  const hit = await cache.match(request);
  if (hit) return hit;

  try {
    const response = await fetch(request);
    if (response.ok && response.type === 'basic') {
      await safePut(cache, request, response.clone());
      await trimCache(cache, MAX_ASSET_ENTRIES);
    }
    return response;
  } catch {
    return new Response('', { status: 504, statusText: 'Gateway Timeout' });
  }
}

function isStaticPwaAsset(pathname) {
  return (
    pathname === '/manifest.webmanifest' ||
    pathname === '/favicon.svg' ||
    pathname.startsWith('/icons/')
  );
}

async function staleWhileRevalidate(event, request, cacheName) {
  const cache = await caches.open(cacheName);
  const cached = await cache.match(request);

  const network = fetch(request)
    .then(async (response) => {
      if (response.ok) await safePut(cache, request, response.clone());
      return response;
    })
    .catch(() => cached ?? new Response('', { status: 504 }));

  // Keep the worker alive for the background refresh when the cached copy
  // is returned immediately.
  event.waitUntil(network.then(() => undefined).catch(() => undefined));
  return cached ?? network;
}

function isShellResponse(response) {
  return (
    response.ok &&
    !response.redirected &&
    (response.headers.get('content-type') ?? '').includes('text/html')
  );
}

async function safePut(cache, key, response) {
  try {
    await cache.put(key, response);
  } catch {
    // Quota or a private-mode cache failure must not break the response.
  }
}

async function trimCache(cache, max) {
  try {
    const keys = await cache.keys();
    if (keys.length <= max) return;
    await Promise.all(keys.slice(0, keys.length - max).map((key) => cache.delete(key)));
  } catch {
    // Trimming is best effort.
  }
}

function offlineResponse() {
  return new Response('MySenpai is offline. Connect once to load the app.', {
    status: 503,
    headers: { 'Content-Type': 'text/plain; charset=utf-8' },
  });
}
```

Why these choices:
- **Network-first navigation** is the guard against a frozen `index.html`. A cache-first navigation
  is the one mistake that makes users see an old app for a week.
- **Cache one shell**, not every route's HTML. The app router reads `location.pathname`, so a deep
  link offline gets the same shell and renders the right page (or login).
- **No timeout when there is no cached shell.** A first visit on a slow connection should wait for
  the network, not show a false "offline" screen after three seconds.
- **Cache-first `/assets/`** is safe because Vite filenames are content-hashed. The cap keeps old
  builds from accumulating forever; raise it if the bundle grows many chunks.
- **Install precaches the shell's current assets.** The worker did not control the page while the
  first bundle loaded, so parsing `/index.html` and caching its `/assets/...` references makes the
  first offline reload work. Dynamic chunks still cache on first online use.
- **Manifest, favicon, and icons use stale-while-revalidate.** They are available offline, and a
  background fetch refreshes them for the next visit.
- **`isShellResponse` rejects redirects and non-HTML.** A host redirect or a misrouted `/api` JSON
  must not poison the cached shell.
- **`safePut` and `trimCache` are best effort.** A quota failure must not break a navigation.
- **No `skipWaiting` on install.** The page asks for it after the update toast.

### 2.3 Replace `app/public/favicon.svg`

Use the prototype's diya mark, recolored to the contract trio. Full-bleed square; iOS and Android
apply their own masks.

```svg
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" role="img" aria-label="MySenpai">
  <rect width="64" height="64" fill="#17251f"/>
  <path d="M32 10c4 11 15 16 15 28a15 15 0 0 1-30 0c0-12 11-17 15-28Z" fill="#e0a63c"/>
  <path d="M32 28c2 5 7 8 7 13a7 7 0 0 1-14 0c0-5 5-8 7-13Z" fill="#f3ebdc"/>
  <path d="M12 48c6 4 13 6 20 6s14-2 20-6" fill="none" stroke="#f3ebdc" stroke-width="3" stroke-linecap="round"/>
</svg>
```

This is the same drawing as `app/public/design/favicon.svg`, with:
- background `#0f2b24` -> `#17251f` (contract ink),
- inner flame `#fff3cf` -> `#f3ebdc` (contract paper),
- base stroke `#f3ebdc` unchanged,
- no pre-rounded corners. The old favicon's `rx="16"` would double-round on iOS and give the
  maskable icon a visible square edge inside the launcher mask.

Browser favicon caches are sticky. If the old teal sprout persists after deploy, hard-reload or
temporarily point the link at `/favicon.svg?v=2`. Do not version the manifest icon URLs unless you
are prepared to reinstall; the PNGs are new paths anyway.

### 2.4 Replace `app/index.html`

```html
<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover" />
    <meta name="theme-color" content="#f3ebdc" />
    <meta
      name="description"
      content="MySenpai — a warm, voice-first recitation tutor for Indian school students."
    />
    <link rel="manifest" href="/manifest.webmanifest" />
    <link rel="icon" type="image/svg+xml" href="/favicon.svg" />
    <link rel="apple-touch-icon" sizes="180x180" href="/icons/apple-touch-icon-180.png" />
    <meta name="mobile-web-app-capable" content="yes" />
    <meta name="apple-mobile-web-app-capable" content="yes" />
    <meta name="apple-mobile-web-app-status-bar-style" content="default" />
    <meta name="apple-mobile-web-app-title" content="MySenpai" />
    <title>MySenpai · Learn by saying it out loud</title>
    <script>
      (function () {
        window.__pwa = { installPrompt: null, installed: false };
        window.addEventListener('beforeinstallprompt', function (event) {
          event.preventDefault();
          window.__pwa.installPrompt = event;
          window.dispatchEvent(new Event('pwa:installprompt'));
        });
        window.addEventListener('appinstalled', function () {
          window.__pwa.installPrompt = null;
          window.__pwa.installed = true;
          window.dispatchEvent(new Event('pwa:installed'));
        });
      })();
    </script>
  </head>
  <body>
    <div id="root"></div>
    <script type="module" src="/src/main.tsx"></script>
  </body>
</html>
```

Why:
- The inline script must run before React mounts. On a fast load, `beforeinstallprompt` can fire
  before the module script; if you only listen inside `pwa.ts`, the event is gone.
- `preventDefault()` is required to keep the event for a later `prompt()` call.
- `appinstalled` clears the spent prompt and records the installed flag for the first React read.
- `viewport-fit=cover` is requested; the safe-area guard in §2.12 keeps content out of the notch and
  home indicator. `apple-mobile-web-app-status-bar-style=default` keeps dark status-bar text on the
  paper background; `black-translucent` would force light text and require more inset work.
- `apple-mobile-web-app-capable` is kept for iOS 18 and earlier; iOS 26 opens every added site as
  a web app by default, but the legacy tag is still what older versions read (and what startup
  images depend on).
- `mobile-web-app-capable` suppresses Chromium's deprecation warning for the `apple-` alias.
- `apple-mobile-web-app-title` is a fallback for old iOS; `short_name` wins on iOS 11.3+.
- `apple-touch-icon` is 180 px, opaque, square, full-bleed. iOS applies its own mask; do not
  pre-round it.

### 2.5 Add `app/src/lib/pwa.ts`

```ts
import { useCallback, useEffect, useState } from 'react';

export interface BeforeInstallPromptEvent extends Event {
  readonly platforms: string[];
  readonly userChoice: Promise<{ outcome: 'accepted' | 'dismissed'; platform: string }>;
  prompt: () => Promise<void>;
}

type PwaWindow = Window & {
  __pwa?: {
    installPrompt: BeforeInstallPromptEvent | null;
    installed?: boolean;
  };
};

const DISMISS_KEY = 'mysenpai:install-dismissed';
const INSTALL_PROMPT_EVENT = 'pwa:installprompt';
const INSTALLED_EVENT = 'pwa:installed';
const UPDATE_EVENT = 'pwa:update-ready';

export type InstallStatus = 'installed' | 'available' | 'ios-manual' | 'unsupported';

export interface InstallState {
  status: InstallStatus;
  dismissed: boolean;
}

export interface UseInstallResult extends InstallState {
  promptInstall: () => Promise<'accepted' | 'dismissed' | 'unavailable'>;
  dismiss: () => void;
}

function pwaWindow(): PwaWindow | null {
  return typeof window === 'undefined' ? null : (window as PwaWindow);
}

export function isIOS(): boolean {
  if (typeof navigator === 'undefined') return false;
  return (
    /iphone|ipad|ipod/i.test(navigator.userAgent) ||
    (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1)
  );
}

export function isAppWindow(): boolean {
  if (typeof window === 'undefined') return false;

  const nav = navigator as Navigator & { standalone?: boolean };
  if (nav.standalone === true) return true; // iOS/iPadOS, macOS Dock

  const matches = (query: string) => window.matchMedia(query).matches;
  if (matches('(display-mode: standalone)')) return true;
  if (matches('(display-mode: minimal-ui)')) return true;

  // iOS may report fullscreen for display: standalone (WebKit bug 264218).
  // Do not trust fullscreen on desktop: F11 also matches it.
  return isIOS() && matches('(display-mode: fullscreen)');
}

function readDismissed(): boolean {
  try {
    return localStorage.getItem(DISMISS_KEY) === '1';
  } catch {
    return false;
  }
}

function clearDismissed(): void {
  try {
    localStorage.removeItem(DISMISS_KEY);
  } catch {
    // Storage can be blocked; the install UI simply stays available.
  }
}

function readInstallState(): InstallState {
  const win = pwaWindow();
  if (isAppWindow() || win?.__pwa?.installed) {
    return { status: 'installed', dismissed: false };
  }
  if (win?.__pwa?.installPrompt) {
    return { status: 'available', dismissed: readDismissed() };
  }
  if (isIOS()) {
    return { status: 'ios-manual', dismissed: readDismissed() };
  }
  // Not installed and no prompt yet. This is not a claim that the browser
  // cannot install; the event may arrive later, or the prompt may be spent.
  return { status: 'unsupported', dismissed: readDismissed() };
}

export function getInstallState(): InstallState {
  return readInstallState();
}

export function useInstall(): UseInstallResult {
  const [state, setState] = useState<InstallState>(readInstallState);

  useEffect(() => {
    const sync = () => setState(readInstallState());

    const onInstalled = () => {
      const win = pwaWindow();
      if (win?.__pwa) win.__pwa.installPrompt = null;
      clearDismissed();
      setState({ status: 'installed', dismissed: false });
    };

    window.addEventListener(INSTALL_PROMPT_EVENT, sync);
    window.addEventListener(INSTALLED_EVENT, onInstalled);

    const queries = [
      '(display-mode: standalone)',
      '(display-mode: minimal-ui)',
      '(display-mode: fullscreen)',
    ].map((query) => window.matchMedia(query));
    queries.forEach((query) => query.addEventListener('change', sync));

    return () => {
      window.removeEventListener(INSTALL_PROMPT_EVENT, sync);
      window.removeEventListener(INSTALLED_EVENT, onInstalled);
      queries.forEach((query) => query.removeEventListener('change', sync));
    };
  }, []);

  const dismiss = useCallback(() => {
    try {
      localStorage.setItem(DISMISS_KEY, '1');
    } catch {
      // The hint still hides for this page load.
    }
    setState((current) => ({ ...current, dismissed: true }));
  }, []);

  const promptInstall = useCallback(async (): Promise<
    'accepted' | 'dismissed' | 'unavailable'
  > => {
    const win = pwaWindow();
    const event = win?.__pwa?.installPrompt;
    if (!event) {
      setState(readInstallState());
      return 'unavailable';
    }

    try {
      // Keep prompt() before the first await: it must stay inside the click gesture.
      await event.prompt();
      const choice = await event.userChoice;
      if (win?.__pwa) win.__pwa.installPrompt = null;

      if (choice.outcome === 'accepted') {
        clearDismissed();
        setState({ status: 'installed', dismissed: false });
        return 'accepted';
      }

      dismiss();
      setState((current) => ({ ...current, status: 'unsupported', dismissed: true }));
      return 'dismissed';
    } catch {
      if (win?.__pwa) win.__pwa.installPrompt = null;
      setState(readInstallState());
      return 'unavailable';
    }
  }, [dismiss]);

  return { ...state, promptInstall, dismiss };
}

// --- service worker registration and the update signal ---------------------

let registered = false;
let updateReady = false;
let waitingWorker: ServiceWorker | null = null;
let acceptedUpdate = false;
let reloading = false;

export function isUpdateReady(): boolean {
  return updateReady;
}

export function subscribeToUpdate(listener: () => void): () => void {
  if (updateReady) listener(); // covers a worker that was already waiting on mount
  window.addEventListener(UPDATE_EVENT, listener);
  return () => window.removeEventListener(UPDATE_EVENT, listener);
}

export function applyUpdate(): void {
  // A worker that is still waiting needs the message; a worker that another
  // tab already activated just needs this tab to reload.
  if (waitingWorker && waitingWorker.state === 'installed') {
    acceptedUpdate = true;
    waitingWorker.postMessage({ type: 'SKIP_WAITING' });
    return;
  }

  void navigator.serviceWorker
    .getRegistration()
    .then((registration) => {
      const waiting = registration?.waiting;
      if (waiting) {
        acceptedUpdate = true;
        waiting.postMessage({ type: 'SKIP_WAITING' });
        return;
      }
      window.location.reload();
    })
    .catch(() => window.location.reload());
}

export function registerServiceWorker(): void {
  if (registered) return;
  registered = true;

  if (!('serviceWorker' in navigator)) return;
  if (!window.isSecureContext) return;
  if (import.meta.env.DEV) return; // no worker in dev; avoids stale HMR

  navigator.serviceWorker.addEventListener('controllerchange', () => {
    if (!acceptedUpdate || reloading) return;
    reloading = true;
    window.location.reload();
  });

  const notify = (worker: ServiceWorker) => {
    waitingWorker = worker;
    if (updateReady) return;
    updateReady = true;
    window.dispatchEvent(new Event(UPDATE_EVENT));
  };

  const watch = (worker: ServiceWorker | null) => {
    if (!worker) return;
    const check = () => {
      if (worker.state === 'installed' && navigator.serviceWorker.controller) {
        notify(worker);
      }
    };
    check();
    worker.addEventListener('statechange', check);
  };

  const start = async () => {
    try {
      const registration = await navigator.serviceWorker.register('/sw.js', {
        scope: '/',
        updateViaCache: 'none',
      });

      if (registration.waiting && navigator.serviceWorker.controller) {
        notify(registration.waiting);
      }
      watch(registration.installing);
      registration.addEventListener('updatefound', () => watch(registration.installing));

      const checkForUpdate = () => {
        void registration.update().catch(() => undefined);
      };
      document.addEventListener('visibilitychange', () => {
        if (document.visibilityState === 'visible') checkForUpdate();
      });
      window.addEventListener('online', checkForUpdate);
    } catch (error) {
      console.warn('Service worker registration failed', error);
    }
  };

  if (document.readyState === 'complete') void start();
  else window.addEventListener('load', () => void start(), { once: true });
}
```

Notes:
- `useState(readInstallState)` is a synchronous initializer. There is no optimistic install button
  and no flash of an install offer in an installed app.
- `promptInstall` calls `event.prompt()` before the first `await`; inserting an `await` before it
  loses the user-gesture permission.
- `appinstalled` and an accepted prompt both clear the dismissal key, so a future uninstall can
  offer again. A browser-dismissed prompt persists `mysenpai:install-dismissed=1`.
- `registerServiceWorker` is idempotent via `registered`; only `main.tsx` calls it.
- The worker is skipped in `import.meta.env.DEV` and on insecure origins. `localhost` is a secure
  context; a LAN IP over plain HTTP is not.
- The `controllerchange` reload is gated by `acceptedUpdate`, so the first install does not reload
  the page, and an update reloads exactly once.

### 2.6 Add `app/src/components/InstallHint.tsx`

```tsx
import { useInstall } from '../lib/pwa';

export function InstallHint() {
  const { status, dismissed, promptInstall, dismiss } = useInstall();

  if (dismissed) return null;

  if (status === 'available') {
    return (
      <div className="install-hint">
        <p>Keep MySenpai on your Home Screen.</p>
        <button type="button" className="text-button" onClick={() => void promptInstall()}>
          Add to Home Screen
        </button>
      </div>
    );
  }

  if (status === 'ios-manual') {
    return (
      <div className="install-hint">
        <p>Add MySenpai from the Share menu, then Add to Home Screen.</p>
        <button type="button" className="text-button" onClick={dismiss}>
          Got it
        </button>
      </div>
    );
  }

  return null;
}
```

Placement: `LoginPage` only, below the "New here? Create an account" line and above the demo
divider. This is a quiet secondary offer; the gold primary action remains "Sign in and speak".
Do not put it on the signed-in home page: on iOS that encourages the install-after-sign-in flow
that loses the session.

### 2.7 Add `app/src/components/PwaUpdatePrompt.tsx`

```tsx
import { useEffect, useRef } from 'react';
import { useToast } from './Toast';
import { applyUpdate, subscribeToUpdate } from '../lib/pwa';
import { useLocation } from '../lib/router';

export function PwaUpdatePrompt() {
  const toast = useToast();
  const { pathname } = useLocation();
  const shown = useRef(false);
  const immersive = pathname.startsWith('/recite/') || pathname.startsWith('/learn/');

  useEffect(() => {
    // Do not put a sticky reload notice over the recitation deck. The waiting
    // worker is safe; show the notice when the student is back on a normal page.
    if (immersive) return;

    const show = () => {
      if (shown.current) return;
      shown.current = true;
      toast('A new version is ready.', 'info', {
        sticky: true,
        action: { label: 'Reload', onClick: applyUpdate },
      });
    };

    return subscribeToUpdate(show);
  }, [toast, immersive]);

  return null;
}
```

`subscribeToUpdate` calls the listener immediately if a worker was already waiting when the
component mounted. The toast stays until the user acts or closes it; the worker waits. A normal app
deploy does not trigger this because `sw.js` did not change. The `/recite/*` and `/learn/*` deferral
is deliberate: a sticky reload prompt does not belong over the live recitation. A toast that is
already on screen when the route changes remains until the user closes it; if that is not
acceptable, render the update notice as a dedicated component that returns `null` on immersive
routes instead of using the shared toast stack.

### 2.8 Change `app/src/components/Toast.tsx`

Add a sticky/action option; keep the existing `push(message, tone)` calls working.

```diff
 type ToastTone = 'success' | 'info' | 'error';
+interface ToastAction {
+  label: string;
+  onClick: () => void;
+}
+interface ToastOptions {
+  sticky?: boolean;
+  action?: ToastAction;
+}
 interface ToastItem {
   id: number;
   message: string;
   tone: ToastTone;
+  action?: ToastAction;
 }

-const ToastContext = createContext<(message: string, tone?: ToastTone) => void>(() => undefined);
+const ToastContext = createContext<
+  (message: string, tone?: ToastTone, options?: ToastOptions) => void
+>(() => undefined);

-  const push = useCallback((message: string, tone: ToastTone = 'success') => {
-    const id = nextId.current;
-    nextId.current += 1;
-    setToasts((current) => [...current, { id, message, tone }]);
-    window.setTimeout(() => {
-      setToasts((current) => current.filter((toast) => toast.id !== id));
-    }, 4200);
-  }, []);
+  const push = useCallback(
+    (message: string, tone: ToastTone = 'success', options: ToastOptions = {}) => {
+      const id = nextId.current;
+      nextId.current += 1;
+      setToasts((current) => [
+        ...current,
+        { id, message, tone, action: options.action },
+      ]);
+      if (!options.sticky) {
+        window.setTimeout(() => {
+          setToasts((current) => current.filter((toast) => toast.id !== id));
+        }, 4200);
+      }
+    },
+    [],
+  );

             <span>{toast.message}</span>
+            {toast.action && (
+              <button
+                type="button"
+                className="toast-action"
+                onClick={() => {
+                  toast.action?.onClick();
+                  setToasts((current) =>
+                    current.filter((item) => item.id !== toast.id),
+                  );
+                }}
+              >
+                {toast.action.label}
+              </button>
+            )}
             <button
```

### 2.9 Change `app/src/main.tsx`

```tsx
import { createRoot } from 'react-dom/client';
import App from './App';
import './styles.css';
import './learn.css';
import { registerServiceWorker } from './lib/pwa';

const root = document.getElementById('root');
if (!root) throw new Error('Root element is missing');

createRoot(root).render(<App />);
registerServiceWorker();
```

Registration is after render and waits for `load` internally. Only this file registers a worker.

### 2.10 Change `app/src/App.tsx`

```diff
 import { ConfigNotice } from './components/ConfigNotice';
+import { PwaUpdatePrompt } from './components/PwaUpdatePrompt';
 import { ToastProvider } from './components/Toast';

       <ToastProvider>
         <ConfigNotice />
+        <PwaUpdatePrompt />
         <AppRoutes />
       </ToastProvider>
```

`PwaUpdatePrompt` returns `null` unless a worker is waiting, so it adds no layout.

### 2.11 Change `app/src/pages/LoginPage.tsx`

```diff
 import { useState } from 'react';
 import { ArrowRight, Flame, GraduationCap, Loader2, Mic, Sprout } from 'lucide-react';
+import { InstallHint } from '../components/InstallHint';
+import { getToken } from '../lib/api';
 import { useAuth } from '../lib/auth';
 import { readPendingJoin } from '../lib/join';
+import { isAppWindow, useInstall } from '../lib/pwa';
 import { Link, navigate } from '../lib/router';

 export function LoginPage() {
-  const { signIn } = useAuth();
+  const { signIn, offline } = useAuth();
+  const { status: installStatus } = useInstall();
+  const installedWindow = installStatus === 'installed' && isAppWindow();
   const [email, setEmail] = useState('aryan@mysenpai.app');
   const [password, setPassword] = useState('mysenpai123');
   const [error, setError] = useState('');
   const [busy, setBusy] = useState(false);
+  const savedSession = Boolean(getToken());

   async function submit(nextEmail = email, nextPassword = password) {
+    if (offline) return;
     setBusy(true);

           <h2>Start reciting</h2>
           <p className="muted">
-            Sign in to pick up where you left off.
+            {installedWindow
+              ? "You're in the installed app. Sign in once here; this app keeps its own session."
+              : 'Sign in to pick up where you left off.'}
           </p>
+          {offline && (
+            <p className="muted" role="status">
+              {savedSession
+                ? "You're offline. Your session is saved on this device; reconnect to continue."
+                : "You're offline. Reconnect to sign in."}
+            </p>
+          )}

             <button type="submit" className="button button-primary button-full button-large" disabled={busy}>
               {busy ? <Loader2 size={19} className="spin" /> : <Mic size={19} />}
               {busy ? 'Opening your space…' : 'Sign in and speak'}
               {!busy && <ArrowRight size={18} />}
             </button>
           </form>

           <p className="auth-foot">
             New here? <Link to="/signup">Create an account</Link>
           </p>
+
+          <InstallHint />

           <div className="auth-divider">
```

Also change the submit button and demo account buttons to `disabled={busy || offline}`:

```diff
-            <button type="submit" className="button button-primary button-full button-large" disabled={busy}>
+            <button
+              type="submit"
+              className="button button-primary button-full button-large"
+              disabled={busy || offline}
+            >
...
-                  disabled={busy}
+                  disabled={busy || offline}
```

The installed copy is the honest first-open explanation. It does not promise continuity; it tells
the user what to do and why the Safari session is not here.

### 2.12 Change `app/src/lib/auth.tsx`

Add `offline` to the context, clear the token only on 401, and retry on `online`.

```diff
 import {
+  ApiError,
   getToken,
   loginRequest,
@@
 interface AuthContextValue {
   user: ApiUser | null;
   loading: boolean;
   error: string;
+  offline: boolean;
   signIn: (email: string, password: string) => Promise<void>;
@@
   const [user, setUser] = useState<ApiUser | null>(null);
   const [loading, setLoading] = useState(true);
   const [error, setError] = useState('');
+  const [offline, setOffline] = useState(() => !navigator.onLine);

   const refresh = useCallback(async () => {
     if (!getToken()) {
       setUser(null);
       setLoading(false);
       return;
     }
     try {
       setUser(await meRequest());
-    } catch {
-      setToken(null);
+      setOffline(false);
+    } catch (err) {
+      // A network failure is not a bad session. Keep the token so the next
+      // online refresh can restore the user; only a real 401 signs out.
+      if (err instanceof ApiError && err.status === 401) setToken(null);
+      const unreachable = err instanceof ApiError && err.status === 0;
       setUser(null);
+      setOffline(unreachable || !navigator.onLine);
     } finally {
       setLoading(false);
     }
   }, []);

   useEffect(() => {
     void refresh();
   }, [refresh]);
+
+  useEffect(() => {
+    const onOnline = () => {
+      setOffline(false);
+      void refresh();
+    };
+    const onOffline = () => setOffline(true);
+    window.addEventListener('online', onOnline);
+    window.addEventListener('offline', onOffline);
+    return () => {
+      window.removeEventListener('online', onOnline);
+      window.removeEventListener('offline', onOffline);
+    };
+  }, [refresh]);

   const signIn = useCallback(async (email: string, password: string) => {
@@
       const result = await loginRequest(email, password);
       setToken(result.access_token);
       setUser(result.user);
+      setOffline(false);
@@
       const result = await registerRequest(input);
       setToken(result.access_token);
       setUser(result.user);
+      setOffline(false);
       return result.user;
@@
   const value = useMemo(
-    () => ({ user, loading, error, signIn, signUp, signOut, refresh }),
-    [user, loading, error, signIn, signUp, signOut, refresh],
+    () => ({ user, loading, error, offline, signIn, signUp, signOut, refresh }),
+    [user, loading, error, offline, signIn, signUp, signOut, refresh],
   );
```

This is frontend-only. It does not change the auth backend or token format.

### 2.13 Change `app/src/lib/api.ts`

Turn a network failure into a plain, actionable `ApiError` instead of a raw `TypeError`, and keep
the token:

```diff
-  const response = await fetch(`${API_BASE}${path}`, { ...options, headers });
+  let response: Response;
+  try {
+    response = await fetch(`${API_BASE}${path}`, { ...options, headers });
+  } catch {
+    throw new ApiError(
+      'Could not reach the MySenpai API. Check your connection and try again.',
+      0,
+    );
+  }
```

`auth.tsx` now only clears the token on `status === 401`, so this status-0 error no longer signs the
user out.

### 2.14 Change `app/src/styles.css`

Add near the auth block:

```css
/* PWA install offer: one quiet line, secondary to the gold sign-in action. */
.install-hint {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 6px 12px;
  margin-top: 1rem;
  padding-top: 0.9rem;
  border-top: 1px solid var(--line);
  color: var(--muted);
  font-size: 0.84rem;
  line-height: 1.45;
}

.install-hint p {
  margin: 0;
}

.install-hint .text-button {
  min-height: 44px;
  padding: 0 4px;
}
```

Add near the toast block:

```css
.toast-action {
  border: 0;
  background: transparent;
  color: var(--amber-soft);
  padding: 0 2px;
  font: inherit;
  font-weight: 750;
  white-space: nowrap;
}

.toast-action:hover {
  text-decoration: underline;
}
```

Add at the end, for the requested `viewport-fit=cover`:

```css
/* viewport-fit=cover opts into the full screen; keep the shell and the fixed
   toasts above the home indicator and out of the landscape notch. */
@supports (padding: env(safe-area-inset-bottom)) {
  .app-shell,
  .auth-page {
    padding-left: env(safe-area-inset-left);
    padding-right: env(safe-area-inset-right);
    padding-bottom: env(safe-area-inset-bottom);
  }

  .site-header {
    padding-top: calc(13px + env(safe-area-inset-top));
  }

  .recite-topbar {
    padding-top: env(safe-area-inset-top);
  }

  .toast-stack {
    bottom: calc(18px + env(safe-area-inset-bottom));
  }

  .recite-summary-toast {
    bottom: calc(22px + env(safe-area-inset-bottom));
  }
}
```

No new hue, radius, shadow, or font size. The install offer uses the existing `.text-button`
pattern; the update toast uses the existing toast surface and the existing `--amber-soft` token.

### 2.15 Replace `app/vercel.json`

```json
{
  "$schema": "https://openapi.vercel.sh/vercel.json",
  "rewrites": [{ "source": "/(.*)", "destination": "/index.html" }],
  "headers": [
    {
      "source": "/assets/(.*)",
      "headers": [
        { "key": "Cache-Control", "value": "public, max-age=31536000, immutable" }
      ]
    },
    {
      "source": "/sw.js",
      "headers": [
        { "key": "Cache-Control", "value": "public, max-age=0, must-revalidate" }
      ]
    },
    {
      "source": "/manifest.webmanifest",
      "headers": [
        { "key": "Content-Type", "value": "application/manifest+json" },
        { "key": "Cache-Control", "value": "public, max-age=0, must-revalidate" }
      ]
    },
    {
      "source": "/icons/(.*)",
      "headers": [
        { "key": "Cache-Control", "value": "public, max-age=0, must-revalidate" }
      ]
    },
    {
      "source": "/:path((?!assets/|icons/|sw\\.js|manifest\\.webmanifest|favicon\\.svg).*)",
      "headers": [
        { "key": "Cache-Control", "value": "public, max-age=0, must-revalidate" }
      ]
    },
    {
      "source": "/",
      "headers": [
        { "key": "Cache-Control", "value": "public, max-age=0, must-revalidate" }
      ]
    }
  ]
}
```

Why the negative lookahead: the SPA rewrite means `/teacher` and every other deep link must
revalidate like `index.html`, but `/assets/*` must stay immutable and the manifest and worker need
their own rules. The explicit `/` rule covers the root if the parameter pattern does not match an
empty path. If Vercel's matcher rejects the regex in your project, fall back to `/index.html` plus
`/` only and verify `/teacher` with `curl`; Vercel normally revalidates HTML by default, but the
header check is the source of truth.

`Service-Worker-Allowed` is omitted: `/sw.js` is at the root, so its default scope is already `/`.

### 2.16 Replace `app/nginx.conf`

```nginx
server {
    listen 80;
    server_name _;

    root /usr/share/nginx/html;
    index index.html;

    # API calls. Long timeout for the audio upload that happens at session end.
    location /api/ {
        proxy_pass http://api:8010;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 120s;
        client_max_body_size 25m;
    }

    # The recitation socket stays open for the whole session.
    location /ws/ {
        proxy_pass http://api:8010;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_read_timeout 3600s;
        proxy_send_timeout 3600s;
    }

    # Web app manifest: registered MIME type, always revalidated.
    location = /manifest.webmanifest {
        default_type application/manifest+json;
        add_header Cache-Control "no-cache" always;
        try_files $uri =404;
    }

    # The worker must never be served stale by a proxy or CDN.
    location = /sw.js {
        default_type application/javascript;
        add_header Cache-Control "no-cache" always;
        try_files $uri =404;
    }

    # Hashed Vite output is immutable.
    location ^~ /assets/ {
        add_header Cache-Control "public, max-age=31536000, immutable" always;
        try_files $uri =404;
    }

    # The SPA shell and every deep link must revalidate.
    location = /index.html {
        add_header Cache-Control "no-cache" always;
    }

    # Single-page app.
    location / {
        add_header Cache-Control "no-cache" always;
        try_files $uri $uri/ /index.html;
    }
}
```

Do not add a server-level `types { ... }` block; that replaces nginx's inherited MIME map and breaks
CSS/JS. nginx 1.27's stock `mime.types` has no `.webmanifest` entry, so `default_type` inside the
exact manifest location supplies the registered type. `add_header ... always` matters so error
responses carry the same headers. `sw.js` is at the root, so no `Service-Worker-Allowed` is needed.

### 2.17 No changes

- `app/package.json`: no new dependency.
- `app/vite.config.ts`: no plugin, no base path change.
- `app/Dockerfile`: Vite copies `public/` into `dist/`; the existing `COPY --from=build` picks up
  `sw.js`, the manifest, and the icons.
- `app/src/components/ConfigNotice.tsx`: it reads a build-time constant, not an API response.
- Auth backend: no changes.

## 3. Icon plan

### 3.1 Tooling check on this macOS machine

Verified with `command -v` and import checks:

| Tool | Result | Use |
| --- | --- | --- |
| `sips` | `/usr/bin/sips` | Verify dimensions and `hasAlpha`; not used to render SVG |
| `qlmanage` | `/usr/bin/qlmanage` | Thumbnail previews only; not exact-size output |
| ImageMagick `magick` | `/opt/homebrew/bin/magick`, 7.1.2-10 | Pad, flatten, inspect |
| `rsvg-convert` | `/opt/homebrew/bin/rsvg-convert`, 2.61.3 | Exact SVG rasterization |
| Node `sharp` | not installed | Not needed |
| Python PIL | 11.0.0 | Not used; no `cairosvg` for SVG rendering |

Use `rsvg-convert` for clean vector rasterization and `magick` for padding/flattening. `sips` is
fine for verification but cannot reliably rasterize SVG at exact sizes.

### 3.2 Generate the PNGs

The source is the new `app/public/favicon.svg` (64×64 viewBox, full-bleed background). Run from the
repo root:

```sh
cd /Users/nachiket/.local/share/opencode/worktree/bf4427/mighty-moon
mkdir -p app/public/icons

# Full-bleed "any" icons.
rsvg-convert -w 192 -h 192 app/public/favicon.svg -o app/public/icons/icon-192.png
rsvg-convert -w 512 -h 512 app/public/favicon.svg -o app/public/icons/icon-512.png
rsvg-convert -w 180 -h 180 app/public/favicon.svg -o app/public/icons/apple-touch-icon-180.png

# Maskable: scale the artwork to 81.25% and pad to 512 with the same ink.
# 416/512 keeps the visible mark inside the 80% safe circle:
# measured trim is 280x296 at +116+113, farthest corner ~200px from centre
# (safe radius is 204.8px).
rsvg-convert -w 416 -h 416 app/public/favicon.svg -o /tmp/mysenpai-icon-416.png
magick /tmp/mysenpai-icon-416.png \
  -background '#17251f' -gravity center -extent 512x512 \
  app/public/icons/icon-512-maskable.png

# Force opaque 8-bit sRGB PNGs: no alpha channel for iOS or launchers.
for f in app/public/icons/icon-192.png \
         app/public/icons/icon-512.png \
         app/public/icons/icon-512-maskable.png \
         app/public/icons/apple-touch-icon-180.png; do
  magick "$f" -background '#17251f' -alpha remove -alpha off "$f"
done
```

Verify:

```sh
magick identify -format '%f %wx%h %[channels] opaque=%[opaque]\n' app/public/icons/*.png
sips -g pixelWidth -g pixelHeight -g hasAlpha app/public/icons/*.png
magick app/public/icons/icon-512-maskable.png -fuzz 1% -trim \
  -format 'artwork=%wx%h offset=%X%Y\n' info:
```

Expected: `192x192`, `512x512`, `512x512`, `180x180`; all `opaque=True`; `hasAlpha: no`; maskable
artwork around `280x296+116+113`. The background corners of the maskable icon are `#17251f`.

### 3.3 Rules and caveats

- **Maskable safe zone:** the important content must sit inside the central 80% circle. The padding
  is background, so any launcher mask crops only ink. Do not use a pre-rounded PNG; the launcher
  masks it.
- **Apple touch icon:** 180×180, opaque, square, full-bleed, no pre-rounding. iOS applies its own
  mask. Transparency turns black or white depending on the iOS version.
- **No SVG for iOS:** the manifest can list SVG for Chrome, but iOS does not support SVG app icons.
  Ship PNGs.
- **Chrome desktop icon ceiling:** 1024 px; 512 is safe. Chrome's real floor is 144 px for a
  single `any` icon, but 192 + 512 is the documented pair and looks right on a launcher.
- **Do not mark one file `any maskable`.** Keep the padded maskable separate.
- **Commit the PNGs.** They are one-time generated assets; the Docker/Vercel build does not need
  `rsvg-convert`.
- If the mark changes later, rerun the commands. iOS caches the home-screen icon at add time;
  changing it requires removing and re-adding the app.
- The in-app header still renders Lucide `Sprout` in `.brand-mark`; the prototype's brand mark is the
  diya. This plan unifies the favicon and install icon with the prototype. Swapping the header mark
  is a separate brand cleanup; do not mix it into the PWA diff unless the product wants the full
  mark rollout.

## 4. Detection and state semantics

### 4.1 Type shape

```ts
export type InstallStatus = 'installed' | 'available' | 'ios-manual' | 'unsupported';

export interface InstallState {
  status: InstallStatus;
  dismissed: boolean;
}

export interface UseInstallResult extends InstallState {
  promptInstall: () => Promise<'accepted' | 'dismissed' | 'unavailable'>;
  dismiss: () => void;
}
```

The four statuses mean:

| Status | Meaning | UI |
| --- | --- | --- |
| `installed` | The app is installed on this device (`appinstalled`) or this document is in an app window (`navigator.standalone`/`display-mode`) | No install offer; show the installed first-open copy only when `isAppWindow()` is also true |
| `available` | A real Chromium `beforeinstallprompt` has been captured and not spent | One line + "Add to Home Screen" |
| `ios-manual` | iOS/iPadOS browser tab; no programmatic install exists | One line + "Got it" |
| `unsupported` | No honest install affordance right now; **not** a claim that the app is installed or that the browser cannot install | Nothing |

`dismissed` is orthogonal: the state may still be `available`/`ios-manual`, but the UI hides it.
Dismissal is stored in `localStorage['mysenpai:install-dismissed']`.

### 4.2 Why `beforeinstallprompt` absence must not mean "unsupported" in the bad sense

The event is absent when:

- the page is already installed in this profile (Chromium stops the pipeline),
- the browser has not decided the page is promotable yet (engagement heuristics; the research notes
  these may be gone in current Chromium, but do not rely on it),
- the page is in incognito or a restricted profile,
- the event fired before the listener attached (the inline script prevents this),
- the prompt was already used once (one prompt per event),
- the browser is Safari, Firefox, or another engine without the event.

Therefore:
- Absence **never** sets `installed`.
- Absence **never** hides the app or claims anything about installation.
- It sets `unsupported`, which only means "render no install offer now." If the event arrives later,
  the custom event updates the state to `available` and the offer appears.
- The only paths to `installed` are `isAppWindow()` and `appinstalled`.

This is also why we do not use `getInstalledRelatedApps()`: it is Chromium-only, needs a
self-referential `related_applications` block in the manifest that must stay in sync with an
absolute app id, and buys nothing that `display-mode` + dismissal does not already cover.

### 4.3 Avoiding a flash of the install button

`useInstall` computes its first state synchronously:

```ts
const [state, setState] = useState<InstallState>(readInstallState);
```

`readInstallState` checks, in order:
1. `isAppWindow()` or `window.__pwa.installed` -> `installed`.
2. `window.__pwa.installPrompt` -> `available` (or dismissed).
3. `isIOS()` -> `ios-manual`.
4. otherwise -> `unsupported`.

Because the installed check happens before the prompt check, an installed app can never render an
install button for a frame. Because the inline script captured the prompt before React mounted, a
fast `beforeinstallprompt` is not lost. Because no component renders an optimistic button, there is
no "flash then hide" on load.

`appinstalled` means the app is installed on the device; it does not turn the current browser tab
into the installed app. The login copy therefore checks `isAppWindow()` as well, so a tab that just
installed the app does not claim "You're in the installed app."

### 4.4 Event listeners and cleanup

| Listener | Where | Cleanup |
| --- | --- | --- |
| `beforeinstallprompt` | Inline script in `index.html` | Page lifetime; one listener |
| `appinstalled` | Inline script in `index.html` | Page lifetime; one listener |
| `pwa:installprompt` | `useInstall` effect | Removed in the effect cleanup |
| `pwa:installed` | `useInstall` effect | Removed in the effect cleanup |
| `display-mode` `change` on standalone/minimal-ui/fullscreen | `useInstall` effect | Removed in the effect cleanup |
| `controllerchange` | `registerServiceWorker` | Page lifetime; one listener |
| `updatefound` / worker `statechange` | `registerServiceWorker` | Worker lifetime; one watcher |
| `visibilitychange` / `online` update checks | `registerServiceWorker` | Page lifetime; one listener each |

`navigator.standalone` does not emit an event; the app window does not change mid-document on iOS.
Desktop Chromium can move the current tab into an app window after install, and the `display-mode`
query fires; the hook re-renders as `installed`.

### 4.5 `isAppWindow` rules

```ts
if (navigator.standalone === true) return true;      // iOS/iPadOS, macOS Dock
if (matchMedia('(display-mode: standalone)').matches) return true;
if (matchMedia('(display-mode: minimal-ui)').matches) return true;
return isIOS() && matchMedia('(display-mode: fullscreen)').matches;
```

- `navigator.standalone` is WebKit-only and absent from TypeScript's DOM lib; compare the value,
  not the property's presence.
- iOS can report `fullscreen` for `display: standalone` (WebKit bug 264218), so accept it on iOS.
- Do not accept `fullscreen` on desktop: F11 matches it but is not an installed app.
- `isIOS()` includes iPadOS's `MacIntel` + `maxTouchPoints > 1` case.

### 4.6 Prompt lifecycle

- `promptInstall()` calls `event.prompt()` before any `await`, inside the click gesture.
- After `userChoice`:
  - `accepted`: clear the global prompt, clear dismissal, set `installed`. `appinstalled` will also
    fire in Chromium.
  - `dismissed`: clear the global prompt, persist `mysenpai:install-dismissed=1`, set
    `unsupported` (the event is spent; wait for the next fire).
- `prompt()` is one-shot per event. Do not reuse a spent event.
- If `prompt()` throws, clear the event and return `unavailable`; do not leave a dead button.

## 5. Auth gotcha: iOS installed apps do not copy localStorage

### 5.1 What actually happens

- The bearer token is `localStorage['mysenpai:token']` (`app/src/lib/api.ts`).
- An iOS/iPadOS Home Screen web app has its own storage container, separate from Safari. WebKit
  may copy cookies at creation time (iOS 17.2+), but it does **not** copy localStorage or
  IndexedDB.
- Result: a user who installs while signed in opens the installed app **signed out**. On
  Android/desktop Chromium the storage may be shared, but do not rely on it; the copy and flow must
  be correct for iOS.

### 5.2 Smallest honest UX

Promote install on the **signed-out login screen**, before the student signs in. If they install
there, the installed app's first open is the normal sign-in screen, not a surprise sign-out.

What the installed app shows on first open:
- With a network connection: the shell, then `AuthProvider`'s loading screen, then `LoginPage`.
- The intro line is replaced with:
  **"You're in the installed app. Sign in once here; this app keeps its own session."**
- After sign-in, the installed app keeps its own token and works normally.

On iOS, assume the installed container starts with no localStorage **and no service-worker cache**.
The first open needs the network once; after that the shell is cached. If the app is opened offline
before that first online load, the browser's offline page is the honest result. Do not promise
offline-from-install.

What we do **not** do:
- No token, session id, email, or user-specific path in `start_url`. It is `/`.
- No token handoff via `start_url`, query string, fragment, or referrer. Reasons: the manifest and
  URL are visible/loggable, the token would persist in history and screenshots, `start_url` is
  fixed at install time, tokens expire, and shared devices leak sessions. The manifest is public.
- No auth backend change. No cookie migration, no new endpoint, no "magic link" in this scope.
- If a handoff is ever needed, use a short-lived, single-use code exchanged over HTTPS and stripped
  from the URL immediately; that is a separate product/security change.

Trade-off: the inline handler calls `preventDefault()` globally, so Chrome's automatic mini-infobar
is suppressed on every page. The address-bar install icon and the browser menu remain. That is the
cost of keeping one authored entry point on the login screen. If install volume matters later, add
the same one-line offer to the signed-in home **for Chromium only**; because iOS never fires
`beforeinstallprompt`, that does not create the iOS install-after-sign-in trap. Do not add it for
iOS.

### 5.3 Copy table

| Situation | Copy | Action |
| --- | --- | --- |
| Chromium, prompt available | "Keep MySenpai on your Home Screen." | "Add to Home Screen" |
| iOS/iPadOS browser tab | "Add MySenpai from the Share menu, then Add to Home Screen." | "Got it" |
| Installed app window, signed out | "You're in the installed app. Sign in once here; this app keeps its own session." | Normal sign-in |
| Offline, saved token | "You're offline. Your session is saved on this device; reconnect to continue." | None; sign-in disabled |
| Offline, no token | "You're offline. Reconnect to sign in." | None; sign-in disabled |
| Worker update ready | "A new version is ready." | "Reload" |

No "Install our app", no badges, no repeated banner. One quiet line, one entry point. Dismissal
only hides this line; the browser's own install menu remains available.

## 6. Offline behavior

### 6.1 What the user sees with this worker

| Request | Strategy | Offline result |
| --- | --- | --- |
| Navigation to `/`, `/teacher`, `/learn/...` | Network-first, 3 s timeout, cached `/index.html` fallback | Cached shell; the router renders the route (or login) |
| `/assets/*` | Install precaches the shell's current assets; then cache-first | Cached JS/CSS; a never-loaded lazy chunk returns 504 |
| `/manifest.webmanifest`, `/icons/*`, `/favicon.svg` | Stale-while-revalidate; precached on install | Available; background refresh |
| `/api/*` | Bypass | Network error / `ApiError`; no cached JSON |
| `/ws/*` | Bypass | Socket fails; the in-app status explains the connection |
| Audio, `Range`, non-GET, cross-origin | Bypass | No partial-content cache corruption |

First visit while offline (nothing cached): the worker returns a plain `503` text:
`MySenpai is offline. Connect once to load the app.` After one successful online load, the shell
and the current bundle are available offline.

Offline deep links work because there is one shell and the app router reads `location.pathname`.
Offline API-backed content does not work; we do not fake it.

### 6.2 Offline auth behavior

The current `AuthProvider` clears the token on any `meRequest()` failure. Offline, that means a
signed-in user is silently signed out. The plan fixes it:
- Keep the token on a network failure (`ApiError` status 0).
- Clear the token only on HTTP 401.
- Show the offline line on `LoginPage`.
- On the `online` event, call `refresh()`; if the token is still valid, the user is restored without
  retyping a password.
- Disable sign-in and demo-account buttons while offline, so the user does not get a raw fetch error.

### 6.3 What not to cache, and the config banner

- Never cache `/api`, `/ws`, audio/video, `Range` requests, non-GET requests, or cross-origin
  requests.
- Do not cache every route's HTML. One `/index.html` shell only.
- The `ConfigNotice` banner is driven by `API_BASE_MISSING`, which is computed at build time from
  `VITE_API_BASE`; it is part of the JS bundle, not an API response. It cannot be "cached stale"
  independently of the bundle. A corrected deploy produces a new hashed bundle; network-first HTML
  picks it up, and the no-cache headers prevent a CDN/proxy from pinning the old HTML. If the user
  is offline, they see the last build they actually loaded; that banner is correct for that build.
- Do not serve `index.html` cache-first. That is the failure mode that keeps a misconfigured build
  or an old bundle alive.

## 7. Verification

### 7.1 Build and static checks

```sh
cd app
npm run build
node --check public/sw.js
node -e "const fs=require('fs');const m=JSON.parse(fs.readFileSync('public/manifest.webmanifest','utf8'));console.log(m.name,m.start_url,m.display,m.icons.map(i=>i.sizes+':'+i.purpose).join(', '))"
ls -l dist/sw.js dist/manifest.webmanifest dist/icons
```

Expected: build passes `tsc --noEmit`; `sw.js` parses; manifest prints the four expected values;
all public files are in `dist/`.

### 7.2 Chrome DevTools, Application panel

- **Manifest:** name, short name, start URL `/`, scope `/`, display `standalone`; no installability
  errors; computed app id `/`; 192 and 512 `any` icons; 512 maskable icon; the maskable preview
  keeps the diya inside the safe circle.
- **Service Workers:** status activated and running; no "no-op fetch handler" warning; source
  `/sw.js`; scope `/`.
- **Cache Storage:** `shell-v1` and `assets-v1`; no `/api` keys; `shell-v1` contains
  `/index.html`.
- **Storage:** clear site data to test a first install; after install, check
  `window.__pwa.installed`, `window.__pwa.installPrompt`, and
  `matchMedia('(display-mode: standalone)').matches`.
- **Lighthouse:** Lighthouse 12+ removed the PWA category. If your version still has it, run
  `npx lighthouse <url> --only-categories=pwa`; otherwise the authoritative check is the Manifest
  panel plus the install icon in the address bar.

### 7.3 Local server and offline

Use a production build, because the worker is skipped in dev:

```sh
cd app
npm run preview -- --host 127.0.0.1
# or the Docker path:
# docker compose up --build
# open http://localhost:5173
```

Then:
1. Load `/` online; wait for the worker to activate.
2. DevTools -> Network -> Offline; reload `/`; the shell loads, not the browser dinosaur.
3. Visit a deep link online once (`/teacher`, `/learn/<id>`), go offline, reload it; the shell loads
   and the router renders the route or login.
4. In the console, confirm no API cache:
   `caches.open('assets-v1').then(c => c.keys()).then(keys => keys.map(k => new URL(k.url).pathname).filter(p => p.startsWith('/api')))`
   should be empty.
5. Check the cached asset list includes the current JS/CSS and no audio URLs.
6. In a fresh profile with no cache, go offline and load `/`; expect the plain 503 text.

### 7.4 Update flow

1. Serve build A; open it; let the worker activate.
2. Change a visible string; build B; reload. Network-first HTML loads B and the new hashed assets;
   this is the normal app update path, no toast.
3. To test the worker update path, change `VERSION` or a comment in `public/sw.js`; rebuild; reload
   or wait for `visibilitychange` -> `registration.update()`.
4. The toast "A new version is ready." appears once. Click "Reload"; the page reloads once, and the
   new worker controls it. No reload loop.
5. Confirm first install does **not** show the update toast and does **not** reload.

### 7.5 Already installed locally

- **Real install:** use the install icon in Chrome's address bar (or DevTools -> Manifest). Then
  open `chrome://apps` and launch MySenpai. This gives a standalone window.
- **Standalone window without installing:**
  ```sh
  open -na "Google Chrome" \
    --args --app=http://127.0.0.1:4173/ \
    --user-data-dir=/tmp/mysenpai-pwa-profile
  ```
  An `--app` window matches `display-mode: standalone`; `isAppWindow()` returns true and the install
  offer disappears. This is the fastest way to test the installed UI.
- **DevTools emulation:** DevTools -> More tools -> Rendering -> "Emulate CSS media feature
  display-mode" -> `standalone`. This changes `matchMedia` and the install UI, but it does not fire
  `appinstalled` or emulate `navigator.standalone`; test iOS on a device.
- **Reset:** remove the app from `chrome://apps`; DevTools -> Application -> Storage -> Clear site
  data; `chrome://serviceworker-internals` if a registration lingers.
- **Prompt without waiting:** `chrome://flags/#bypass-app-banner-engagement-checks` if present;
  otherwise interact with the page for ~30 s. The research notes the engagement gate may be gone in
  current Chromium, but treat the event as asynchronous either way.
- **`appinstalled`:** install and check `window.__pwa.installed === true` and
  `window.__pwa.installPrompt === null`; other open tabs will not receive the event.

### 7.6 iOS manual test

Use HTTPS (a tunnel or a trusted local certificate); a plain HTTP LAN IP is not installable.
1. Safari -> Share -> Add to Home Screen -> Add.
2. Open the icon: no address bar, no Safari back button. Verify the in-app back/home controls can
   reach every page.
3. Check the home-screen icon: opaque, no white plate, no transparent corners.
4. Sign in inside the installed app; force-quit; relaunch; the session persists in the installed
   container.
5. Open the Safari tab: it has its own session. The two containers are expected to differ.
6. In Safari Web Inspector, confirm `window.navigator.standalone === true` and
   `matchMedia('(display-mode: standalone)').matches`.
7. Repeat on iOS 26 if available: added sites open as web apps by default; the app must work with no
   browser chrome, and `theme-color` must not be relied on for contrast.
8. Check landscape/notch and the home-indicator inset; the safe-area guard should keep the header
   and toasts clear.

### 7.7 Header checks

Vercel:

```sh
curl -sI https://<host>/manifest.webmanifest | grep -iE '^(HTTP|content-type|cache-control)'
curl -sI https://<host>/sw.js | grep -iE '^(HTTP|content-type|cache-control|location)'
curl -sI https://<host>/ | grep -iE '^(HTTP|cache-control)'
curl -sI https://<host>/teacher | grep -iE '^(HTTP|cache-control)'
curl -s https://<host>/manifest.webmanifest | head -c 200
```

Docker/nginx:

```sh
curl -sI http://localhost:5173/manifest.webmanifest | grep -iE '^(HTTP|content-type|cache-control)'
curl -sI http://localhost:5173/sw.js | grep -iE '^(HTTP|content-type|cache-control|location)'
curl -sI http://localhost:5173/ | grep -iE '^(HTTP|cache-control)'
curl -sI http://localhost:5173/teacher | grep -iE '^(HTTP|cache-control)'
```

Expect:
- manifest: `200`, `application/manifest+json`, cache-control `no-cache` or `max-age=0,
  must-revalidate`;
- `sw.js`: `200`, a JavaScript content type, same cache policy, and **no `location` header**
  (service-worker registration fails on a redirect);
- `/` and deep links: revalidate, not a long-lived cache;
- the manifest body starts with `{`, not `<!doctype html>`.

### 7.8 Design and accessibility checks

Because this adds a visible install offer and update toast:
1. `cd app && npm run build`.
2. Screenshot the login screen at 390 px and 1440 px with the install offer visible; screenshot the
   update toast.
3. Run `node .opencode/skills/interface-craft/scripts/audit-ui.mjs`; budget is 0 hard bans and 0
   un-authored tells.
4. Check 320 px width, 200% text, keyboard focus, and reduced motion. The install offer wraps; the
   action stays a 44 px target.
5. Remove one accessory: do not add a second install banner, a badge, or an "installed" chip.

## 8. Risks and rollbacks

| Risk | Guard | Rollback |
| --- | --- | --- |
| Stale `index.html` | Network-first navigation; never cache-first HTML; no-cache headers; 3 s timeout only when a cache exists | Deploy a new worker that clears `shell-*` and `assets-*`; or the kill-switch below |
| Bad service worker controls the origin | `skipWaiting` only after the user accepts; reload once on `controllerchange`; no auto-skip on install | Deploy a kill-switch `sw.js` that deletes all caches and unregisters; keep it for one release cycle |
| Duplicate registrations | Only `main.tsx` calls `registerServiceWorker`; module-level `registered` guard; one scope `/` | Unregister extras in DevTools/`chrome://serviceworker-internals`; remove any legacy worker file |
| Dev-mode SW interference | `import.meta.env.DEV` skip; insecure-origin skip | If a preview worker controls `localhost:5173`, unregister it or use `vite preview` on 4173; do not auto-unregister in app code |
| Vercel rewrite swallows `/sw.js` | Filesystem-first; `curl -sI` checks; no redirect; JS content type | Add explicit `/sw.js` and `/manifest.webmanifest` rewrites above the catch-all, or serve them from a route that returns the file |
| Vercel caches HTML | Catch-all revalidation rule on non-asset paths; verify `/teacher` | Add `/index.html` + `/` rules; fall back to Vercel's default HTML revalidation |
| Manifest parse failure | Exact JSON; `Content-Type`; `node -e` parse check | Remove the `rel="manifest"` link; install promotion stops but the app still runs |
| Maskable icon crops the diya | 416/512 padded source; safe-zone trim check | Regenerate at 384/512 for more padding; keep the background full-bleed |
| iOS install-after-sign-in loses the session | Promote before sign-in; installed first-open copy; no token in URL | Do not promise continuity; future one-time handoff code only if the product needs it |
| Offline token cleared | Only clear on 401; keep token on network errors; refresh on `online` | Revert `auth.tsx`; users will be signed out offline, but no security regression |
| Cache growth | `MAX_ASSET_ENTRIES = 80`; trim oldest; bump `VERSION` for logic changes | Raise the cap or bump `VERSION` to clear and recache |
| `theme_color` mismatch | Manifest uses contract paper `#f3ebdc`; live shell is legacy `#fbf5e9` | Accept the slight splash difference or do a separate token migration; do not add a new hex |
| Favicon cache shows the old teal sprout | New `/favicon.svg`; hard reload | Append `?v=2` to the icon link temporarily |
| CSP blocks the inline capture script | No CSP today | Add a nonce/hash for the inline script if a CSP is introduced; keep the capture before the module |
| iOS standalone viewport clips the recitation dock | Safe-area guard; device test; the deck currently uses `100vh` | If clipped, use `100dvh` or the interface-craft `--app-height` / `visualViewport.height` pattern; do not add a PWA-only hack |
| Multi-tab update mixes an old bundle with the new worker | `skipWaiting` only after an explicit user action; `applyUpdate` reloads a tab whose worker is already active; `clients.claim()` makes the accepting tab's `controllerchange` fire; worker-logic deploys are rare | If this matters, remove `clients.claim()` and test two tabs; the accepting tab can still reload from its own toast |

Kill-switch worker (deploy as `app/public/sw.js`, keep for at least one release cycle):

```js
self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', (event) => {
  event.waitUntil(
    (async () => {
      for (const key of await caches.keys()) await caches.delete(key);
      await self.clients.claim();
      await self.registration.unregister();
    })(),
  );
});
```

## 9. Implementation order

1. Replace `app/public/favicon.svg`; generate and commit the four PNGs.
2. Add `app/public/manifest.webmanifest`; update `app/index.html` head tags and capture script.
3. Add `app/public/sw.js`.
4. Add `app/src/lib/pwa.ts`; wire `app/src/main.tsx`.
5. Add `InstallHint.tsx` and `PwaUpdatePrompt.tsx`; change `Toast.tsx`, `App.tsx`, `LoginPage.tsx`.
6. Apply the offline auth/API fixes (`auth.tsx`, `api.ts`).
7. Add `styles.css` install hint, toast action, and safe-area rules.
8. Update `app/vercel.json` and `app/nginx.conf`.
9. Run §7 checks, including the design audit.

### 9.1 Definition of done

- [ ] `/manifest.webmanifest` is linked, parses, and has `id`/`start_url`/`scope` `/`, `display:
      standalone`, and 192 + 512 + maskable icons.
- [ ] 192, 512, maskable 512, and apple-touch-icon 180 are opaque PNGs; maskable art is inside the
      safe circle.
- [ ] The worker registers only in production, activates at `/`, and has a real fetch handler.
- [ ] Offline reload of `/` and a deep link serves the cached shell; `/api`, `/ws`, audio, and range
      requests are not in Cache Storage.
- [ ] Chromium shows the install line only after a real `beforeinstallprompt`; iOS shows the Share
      instruction; an app window shows neither.
- [ ] The installed first-open copy is visible when `isAppWindow()` and signed out.
- [ ] The update toast appears once for a changed `sw.js`, reloads once, and does not appear on
      first install.
- [ ] Vercel/nginx return `application/manifest+json` for the manifest, JavaScript for `sw.js`, and
      no-cache for HTML/worker/manifest, with no redirect on `sw.js`.
- [ ] `npm run build` and `node .opencode/skills/interface-craft/scripts/audit-ui.mjs` pass; 390 px
      and 1440 px screenshots reviewed.

## 10. Non-goals and deferred items

- No `vite-plugin-pwa`, Workbox, or new runtime dependency.
- No push notifications, background sync, periodic sync, or share target.
- No offline quiz/API data, no offline audio, no offline TTS.
- No auth backend change, no cookie migration, no token handoff.
- No screenshots in the manifest until there is a signed-in screen worth showing; no shortcuts until
  their URLs are auth-safe; no `launch_handler` (its `focus-existing` behavior complicates launch
  attribution); no `getInstalledRelatedApps`.
- No analytics `?source=pwa` marker. If added later, keep `id: "/"` and strip the parameter with
  `history.replaceState`; the analytics value is low for this app.
