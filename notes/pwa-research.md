# PWA installability brief — React 19 + Vite 6, 2026

> Historical record — dated research (5 Dec 2026). Includes PDF.js/Tesseract guidance for dependencies this tree has since removed.

Research date: 2026-12-05. Scope: making the MySenpai web app installable on Android Chrome and
iOS Safari, with the smallest defensible amount of machinery.

## Verdict

1. **Ship a hand-written `manifest.webmanifest` + a ~90-line `public/sw.js`.** Do not add
   `vite-plugin-pwa`/Workbox. The app is one HTML shell, one bundle, and an `/api` + `/ws` backend;
   Workbox's precache manifest solves a problem this app does not have, and costs a build-coupled
   dependency plus ~10 KB gzip of runtime.
2. **A service worker is no longer required for installability** (Chrome 108 Android / 112 desktop
   dropped it), but it is still what separates "installable from a hidden menu" from "the browser
   offers install", and it prevents Chrome's generic offline page. Ship a real one; never ship an
   empty `fetch` handler.
3. **iOS never fires `beforeinstallprompt`.** There is no programmatic install on iOS at all. The
   only honest UI is an instruction: Share → Add to Home Screen. Since iOS 26, every added site
   opens as a web app by default, so this matters more than it used to.
4. **Do not gate any UI on "is installed".** Detect the *display context*, not installation. Use
   `navigator.standalone === true` first, then `display-mode`, and treat "unknown" as "not
   installed" only for showing a quiet hint.

---

## 1. Chrome install criteria today, and what fires `beforeinstallprompt`

Chrome's published criteria for the install promotion and the `beforeinstallprompt` event:

- Not already installed in this browser profile.
- Served over HTTPS (`localhost` / `127.0.0.1` count).
- A linked manifest that parses and contains:
  - `name` or `short_name`
  - `icons` with a 192 px and a 512 px entry
  - `start_url`
  - `display` of `fullscreen`, `standalone`, `minimal-ui` (or a `display_override` that resolves
    to one)
  - `prefer_related_applications` absent or `false`
- Engagement heuristics (as documented): the user has tapped/clicked the page at least once, and
  spent at least 30 seconds on it, at any time including a previous load. Secondary testing against
  Chromium in 2026 reports this gate is gone; treat the event as asynchronous either way and never
  block UI on it.

Source: <https://web.dev/articles/install-criteria>, <https://developer.mozilla.org/en-US/docs/Web/Progressive_web_apps/Guides/Making_PWAs_installable>

`beforeinstallprompt` is Chromium-only (Chrome, Edge, Samsung Internet, Opera). It is not in Safari
(iOS or macOS) or Firefox. It fires once the browser decides the page is promotable; you must call
`preventDefault()` in the handler, keep the event, and call `prompt()` later **from a user gesture**.
`prompt()` can be used **once** per event; after `userChoice` resolves, the event is spent and you
must wait for the next fire.

### Two places the documentation and the implementation differ

These are the questions that produce "but the docs say…" arguments, so keep them straight:

| Claim | Reality |
| --- | --- |
| "Chrome requires 192 and 512 px icons" | The **documented** criteria say 192 + 512. Chromium's actual icon check (`DoesManifestContainRequiredIcon`) accepts one `purpose: any` icon in PNG/SVG/WebP, with `sizes` declared, of **at least 144 px** (48 dp × 3). 1024 px is the desktop ceiling. Ship 192 and 512 anyway; 144 px looks bad when a launcher scales it. |
| "A service worker with a `fetch` handler is required" | Removed for **installation from the menu** in Chrome 108 (Android) / 112 (desktop). Chrome's 2023 post said the *promotion* algorithm still checked for a fetch handler; testing against Chromium in 2026 found no service-worker check in the promotion pipeline at all. Do not rely on either statement: ship a real worker and both paths work. |

Sources: <https://developer.chrome.com/blog/update-install-criteria>,
<https://progressivewebapps.com/fundamentals/installability> (tests against Chrome 153),
<https://progressivewebapps.com/service-workers/fetch-handling>

**A no-op handler is worse than none.** Chromium 115+ detects an empty `fetch` listener, skips it,
and logs a warning — but you still paid to register it. If the worker only needs `push`, do not add a
`fetch` listener.

---

## 2. Chrome / Edge checklist, 2025–2026

| Member | Required to install? | Notes |
| --- | --- | --- |
| `name` / `short_name` | Yes (one of) | `name` in the install dialog and window title; `short_name` on the launcher. Keep `short_name` ≤ 12 chars. |
| `icons` 192 + 512 | Documented requirement | Real floor is one `any` icon ≥ 144 px, PNG/SVG/WebP, `sizes` set. |
| `purpose: "maskable"` | No | Strongly recommended on Android. Chrome prefers a maskable icon for the launcher. Add a **separate** 512 maskable, keeping the artwork inside the central 80% circle so any launcher mask crops only background; do not mark the same artwork `any maskable`. |
| `start_url` | Yes | Must be same-origin, inside `scope`, and return a document. A redirect to another origin fails. Use `/`. |
| `scope` | No (defaults to `start_url`'s directory) | Set it explicitly. Everything inside opens in the app window; outside opens in a browser/Custom Tab. |
| `display` | Yes | `standalone` is the right default. `minimal-ui` if you have no in-app navigation. |
| `display_override` | No | Only needed for `window-controls-overlay` or a fallback chain. Skip. |
| `id` | No, but **set it** | Chrome 96+; Safari iOS 16.4+ / macOS 17+. Identity. Without it, identity is derived from `start_url`, so changing `start_url` later creates a second app and orphans the first install. Set `"id": "/"` before the first release. |
| `launch_handler` | No | Chromium-only, experimental. Defaults to `auto`. `focus-existing` means tapping the icon does **not** navigate, so `?source=pwa` never appears — you must read `window.launchQueue`. Skip unless you need single-window behavior. |
| `screenshots` | No | Required for Chrome's **richer install UI** (Android and desktop). At least one per form factor. 320–3840 px, max aspect 2.3:1, PNG/JPEG, all screenshots of one `form_factor` must share an aspect ratio, up to 8 shown. `form_factor: "narrow"` for phone, `"wide"` for desktop. |
| `description` | No | Shown in the richer install dialog. Truncates around 7 lines / ~324 chars. |
| `shortcuts` | No | Up to ~4 shown. Each `url` must be inside `scope`. Opens a separate launch URL, so it needs its own attribution marker if you track launches. |
| `theme_color` / `background_color` | No | `theme_color` tints the window/status bar; `background_color` is the splash background on Android. No transparency, no CSS variables. |
| `orientation` | No | Forces orientation. Skip for a responsive app. |
| `prefer_related_applications` | Must be absent or `false` | `true` sends Android users to the Play Store instead. |
| `related_applications` | No | Only needed for `getInstalledRelatedApps()`. See §5. |
| Service worker | No | Recommended. See §6. |
| `fetch` handler | No (removed) | Only add one if it actually serves something. |

Sources: <https://web.dev/articles/install-criteria>,
<https://developer.chrome.com/docs/capabilities/pwa-manifest-id>,
<https://developer.mozilla.org/en-US/docs/Web/Progressive_web_apps/Manifest/Reference/launch_handler>,
<https://web.dev/articles/web-apps/richer-install-ui>,
<https://developer.mozilla.org/en-US/docs/Web/Progressive_web_apps/Manifest/Reference/screenshots>

---

## 3. iOS Safari, 2025/2026

### How install works

There is no install API, no `beforeinstallprompt`, and no `navigator.install`. The only route is a
user gesture:

Safari → Share → **Add to Home Screen** → (optionally toggle **Open as Web App**) → Add.

iOS 16.4+ also exposes Add to Home Screen from Chrome, Edge, Firefox, and Orion on iOS, because they
are all WebKit with the share sheet. It still requires the user to do it by hand.

Sources: <https://support.apple.com/guide/iphone/open-as-web-app-iphea86e5236/ios>,
<https://developer.mozilla.org/en-US/docs/Web/Progressive_web_apps/Guides/Making_PWAs_installable>

### iOS 26 changed the default

Before iOS 26, an added site opened as a standalone web app only if the manifest said
`display: standalone`/`fullscreen`, or the legacy `apple-mobile-web-app-capable` meta was present.
Otherwise it became a bookmark that opened in Safari.

Since iOS 26 (September 2025), **every site added to the Home Screen opens as a web app by default**,
manifest or not. The user can turn off "Open as Web App" while adding it to get a bookmark instead.
WebKit calls this "zero requirements for installability". A manifest is still honoured: its icons,
name, `start_url`, and display mode are used when present.

Consequences:

- Users can land in standalone mode on a site that never opted in. Your app must work with no
  address bar, no reload button, and no browser back button. Verify this on device.
- iOS 26 also began using `theme-color` for installed web apps. Behaviour has shifted across
  26.x releases; do not make contrast depend on it.

Sources: <https://webkit.org/blog/17333/webkit-features-in-safari-26-0/>,
<https://progressivewebapps.com/platforms/ios-safari>

### Which tags actually matter

| Tag | Verdict |
| --- | --- |
| `<link rel="manifest">` | Keep. Supplies icons, name, `start_url`, `display` on iOS 11.4+. |
| `apple-mobile-web-app-capable` | Legacy. Not needed on iOS 26+, but keep it for iOS 18 and earlier, and because **iOS startup images only work when it is present**. |
| `mobile-web-app-capable` | Add it. Chromium deprecated the `apple-`prefixed alias and logs a console warning if only that one exists. |
| `apple-mobile-web-app-status-bar-style` | Optional. `default` is the safe choice for a light UI. `black-translucent` draws content under the status bar and forces light status-bar text — poor contrast on cream paper, and requires `viewport-fit=cover` plus `env(safe-area-inset-*)`. |
| `apple-mobile-web-app-title` | Optional. `short_name` wins since iOS 11.3; keep this only as an old-iOS fallback. |
| `apple-touch-icon` | **Keep.** iOS uses it in preference to manifest icons. 180×180 PNG, opaque, square, full-bleed — iOS applies its own mask, so do not pre-round it and do not ship transparency. |
| `theme-color` | Keep. Already present in `index.html` (`#fbf4e7`). |
| `apple-touch-startup-image` | Optional splash screens. Only work alongside `apple-mobile-web-app-capable`. Skip. |

Sources: <https://progressivewebapps.com/platforms/ios-safari>,
<https://firt.dev/notes/pwa-ios>, <https://developer.apple.com/library/archive/documentation/AppleApplications/Reference/SafariWebContent/ConfiguringWebApplications/ConfiguringWebApplications.html>

### Detecting standalone on iOS

`navigator.standalone` is a non-standard WebKit boolean: `true` in an iOS/iPadOS Home Screen web app,
`false` in a Safari tab, `undefined` in Chromium/Firefox. It also exists in Safari on macOS (false in
tabs, true in Dock web apps since Safari 17), so compare the **value**, not the property's presence.

`display-mode` on iOS is inconsistent. Browser-compat-data says an installed app with
`display: "standalone"` reports `fullscreen`, not `standalone` (WebKit bug 264218, still open).
An OpenPWA device run on iOS 18.6.2 measured the opposite: `standalone` matched, `fullscreen`
did not. Therefore: **check `navigator.standalone` first, then accept `standalone`, `minimal-ui`,
and `fullscreen` on iOS.**

---

## 4. Detecting "already installed" — what is reliable

There is no cross-browser "is installed" API. There are five partial signals, and each answers a
different question.

| Signal | Question | Where | Reliability |
| --- | --- | --- | --- |
| `display-mode` media feature | Is this document in an app window? | All engines, values differ | Good on Chromium; wrong/ambiguous on iOS; Firefox desktop never matches `standalone` |
| `navigator.standalone === true` | Is this an iOS/iPadOS Home Screen app (or macOS Dock app)? | Safari iOS/iPadOS; Safari 17+ macOS | Good. Not proof of iOS — pair with `maxTouchPoints > 0` |
| `appinstalled` event | Did an install just succeed? | Chromium only | Good. Fires once, in the tab that installed, including installs from browser UI |
| `beforeinstallprompt` absent | Maybe installed | Chromium | **Weak.** Also absent when not promotable, in incognito, or if it fired before your listener attached |
| `getInstalledRelatedApps()` | Is my app installed on this device? (asked from a tab) | Chromium only | Good within its limits — see §5 |

Sources: <https://developer.mozilla.org/en-US/docs/Web/CSS/@media/display-mode>,
<https://developer.mozilla.org/en-US/docs/Web/API/Window/appinstalled_event>,
<https://progressivewebapps.com/installation/detecting-installation>

### Does `beforeinstallprompt` disappear after install?

Yes, in the profile where the app is installed: Chromium's pipeline stops with `ALREADY_INSTALLED`.
It will fire again in a different browser or profile, and it fires again after uninstall. Never use
its absence as the sole signal — you will hide the install UI from users who simply are not
promotable yet (engagement heuristics, incognito, unsupported device).

### The dynamic UI pattern that holds up

```ts
// True only when the document is running in an installed-app window.
export function isAppWindow(): boolean {
  if (typeof window === 'undefined') return false;
  if (window.navigator.standalone === true) return true; // iOS/iPadOS, macOS Dock

  const mq = (q: string) => window.matchMedia(q).matches;
  if (mq('(display-mode: standalone)')) return true;
  if (mq('(display-mode: minimal-ui)')) return true;

  // iOS may report fullscreen for display:standalone (WebKit bug 264218).
  // Only trust fullscreen on iOS, because F11 in a desktop tab also matches it.
  const iOS =
    /iphone|ipad|ipod/i.test(navigator.userAgent) ||
    (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
  return iOS && mq('(display-mode: fullscreen)');
}
```

Rules for the UI:

1. **Show install UI only when `!isAppWindow()`.** That is the one signal that is true across engines.
2. **Chromium:** show the button only after a real `beforeinstallprompt` arrived and was saved.
   Never render an enabled install button optimistically.
3. **iOS:** show a one-line instruction (Share → Add to Home Screen), not a button. Detect "iOS
   Safari tab" as `!isAppWindow() && !('BeforeInstallPromptEvent' in window)`.
4. **Remember dismissal** in `localStorage` and do not re-ask in the same session. One quiet entry
   point, not a banner on every page.
5. **React to changes.** On desktop Chromium, installing moves the current tab into the app window,
   and the same document keeps running with a new display mode. Listen for `change` on the
   `display-mode` media queries and re-render.
6. **Never say "installed" from `beforeinstallprompt` absence.** If you need a definite answer on
   Chromium, use `getInstalledRelatedApps()` and treat `null` as unknown.

Capture the event before React mounts, or you will miss it on fast loads:

```html
<!-- index.html, before the module script -->
<script>
  window.__installPrompt = null;
  window.addEventListener('beforeinstallprompt', (e) => {
    e.preventDefault();
    window.__installPrompt = e;
    window.dispatchEvent(new Event('pwa:installprompt'));
  });
  window.addEventListener('appinstalled', () => {
    window.__installPrompt = null;
    window.dispatchEvent(new Event('pwa:installed'));
  });
</script>
```

---

## 5. `getInstalledRelatedApps()`

```js
const apps = await navigator.getInstalledRelatedApps?.();
// [{ platform: 'webapp', id: 'https://example.com/', url: '.../manifest.webmanifest' }]
```

Support:

- Chrome Android 84+ — PWAs, Play apps, and (via asset links) a PWA in a different scope/origin.
- Chrome/Edge desktop 140+ — a PWA in the **same scope**, Windows/macOS/Linux/ChromeOS. Before 140,
  desktop only answered for Windows UWP apps.
- Samsung Internet 14+, Opera 71+.
- **Not Safari (iOS or macOS), not Firefox.** No WebKit implementation.

Caveats:

- The method only reports apps declared in **your own** manifest's `related_applications`, and the
  relationship must be verified in both directions. For a self-check, the manifest must list itself:
  ```json
  "related_applications": [
    { "platform": "webapp", "url": "https://example.com/manifest.webmanifest", "id": "https://example.com/" }
  ]
  ```
  Desktop Chromium requires the **absolute** manifest id here; a relative `"/"` is skipped.
- Only the first three entries are considered.
- `[]` means "none of the declared apps is installed **or** could be verified". It does not mean
  "not installed" in a browser that does not implement the API.
- Throws `InvalidStateError` in an iframe. Resolves `[]` in incognito.
- `min_version` and `fingerprints` are in the spec but unimplemented everywhere.

**Recommendation for MySenpai: skip it.** It would only work on Chromium, requires a
`related_applications` block that must stay in sync with the absolute app id, and buys you nothing
that `display-mode` + a dismissal flag does not already cover.

Sources: <https://developer.chrome.com/docs/capabilities/get-installed-related-apps>,
<https://developer.mozilla.org/en-US/docs/Web/API/Navigator/getInstalledRelatedApps>

---

## 6. Service worker strategy for a Vite SPA with `/api`

### Is it required?

No, not for installation from the browser menu. Yes, recommended:

- It is what makes Chrome offer install rather than hide it in the menu (historically the promotion
  algorithm checked for a fetch handler; current Chromium appears not to, but a real worker satisfies
  every build).
- Without one, an installed app that loses network gets Chrome's generic offline page. That reads as
  broken.
- iOS has never required a service worker, but offline launch and instant repeat loads still help.

### What to cache

| Request | Strategy | Why |
| --- | --- | --- |
| Navigations (`request.mode === 'navigate'`) | **Network-first, 3 s timeout, fall back to cached `/`** | Always fresh HTML when online; never freeze `index.html`. Offline deep links get the SPA shell, which is correct because the router reads `location.pathname`. |
| `/assets/*` (Vite hashed output) | **Cache-first** | Filenames change with content. Serving a cached `index-abc123.js` is always safe. |
| `/icons/*`, `/favicon.svg`, fonts | Stale-while-revalidate | Cheap, non-critical. |
| `/api/*` | **Bypass (`return`)** | Auth, quiz state, audio upload. Never cache. |
| `/ws/*` | Bypass | WebSocket upgrades do not go through `fetch`, but be explicit. |
| Non-GET, `Range` requests | Bypass | Cache Storage cannot handle partial content; audio and PDF.js use ranges. |
| Cross-origin | Bypass | Tesseract/PDF.js workers and any CDN assets should not be cached under your origin. |

### How not to cache `index.html` forever

Two independent guards, use both:

1. **Network-first for navigations**, so an online user always gets the current HTML. The cached
   copy is only an offline fallback. This is the important one.
2. **HTTP `Cache-Control: no-cache` on `/index.html`, `/sw.js`, and `/manifest.webmanifest`.** A
   long-lived CDN or proxy copy of `sw.js` is the classic "users stuck on an old build for a week"
   bug; browsers revalidate the worker script, but a CDN in front of it may not.

Also: never precache every route's HTML. Cache one shell (`/`) and let the router handle paths.

### How to update

- Register with `updateViaCache: 'none'`.
- Do **not** call `self.skipWaiting()` in `install`. With an API-backed app, swapping the worker
  mid-session can mix an old bundle with new endpoints.
- Detect `registration.waiting`, surface a quiet "A new version is ready — Reload" toast (the app
  already has `ToastProvider`), and on accept `postMessage({ type: 'SKIP_WAITING' })`.
- Reload exactly once on `controllerchange`, guarded by a flag, or you can loop.
- Call `registration.update()` when the tab becomes visible again, and on `online`.

Sources: <https://web.dev/articles/handling-navigation-requests>,
<https://developer.mozilla.org/en-US/docs/Web/Progressive_web_apps/Guides/Caching>,
<https://vite-pwa-org.netlify.app/deployment/vercel>

---

## 7. Tooling: `vite-plugin-pwa` vs hand-written

| | Hand-written manifest + SW | `vite-plugin-pwa` |
| --- | --- | --- |
| Dependencies | None | `vite-plugin-pwa` + `workbox-*` (dev), ~30 KB min / <10 KB gzip runtime |
| Build coupling | A file in `public/` | Plugin hooks, virtual modules, generated `workbox-*.js` |
| Precache manifest of hashed assets | Manual, or unnecessary with the strategy above | Automatic |
| Update UX | ~25 lines you control | `registerType: 'prompt'` / `'autoUpdate'` + `virtual:pwa-register` |
| Risk | You write the cache logic | Defaults can surprise: `navigateFallback: index.html`, `cleanupOutdatedCaches`, `dontCacheBustURLsMatching: /^assets\//` |
| Ecosystem churn | None | The package is mid-migration to `@unplugin-pwa/vite`; `vite-plugin-pwa` 2.0.0 requires Node 20.19+ |

**Choose hand-written for this app.** Reasons specific to MySenpai:

- One HTML shell, one entry bundle, a handful of routes. There is no multi-page precache problem.
- Heavy optional assets (PDF.js, Tesseract WASM) should **not** be precached. Workbox's
  `globPatterns` default would try, and you would spend time excluding them.
- `/api` and `/ws` must be bypassed anyway; that is three lines in a hand-written worker and a
  `navigateFallbackDenylist` config in Workbox.
- The existing `ToastProvider` gives you a natural place for the update prompt, so you do not need
  the plugin's virtual module.

Use `vite-plugin-pwa` only if you later add: push notifications with a Workbox-friendly setup,
background sync, or many static routes that must all work offline on first launch.

Sources: <https://vite-pwa-org.netlify.app/guide/>,
<https://progressivewebapps.com/tooling/vite-pwa>

---

## 8. Gotchas

### iOS standalone launch

- **No browser chrome**: no address bar, no back button, no reload. The app must provide its own
  navigation. MySenpai has `AppHeader` + a custom router; verify every page can get back.
- **Storage is isolated.** A Home Screen web app has its own storage container, separate from Safari.
  WebKit copies **cookies** at creation time (iOS 17.2+), but not `localStorage`/IndexedDB. Since
  MySenpai stores its bearer token in `localStorage` (`mysenpai:token`), **a user who installs while
  signed in will open the installed app signed out.** Plan the copy and the flow accordingly: do not
  promise continuity, and do not put install promotion at the end of a long session.
- **Safe areas.** If you ever use `black-translucent` or `viewport-fit=cover`, pad with
  `env(safe-area-inset-*)`. With `default`, you do not need it.
- **Every added site is standalone by default on iOS 26**, including bookmarks users thought they
  were making. Test a cold launch with no browser UI.
- **`start_url` is fixed at install time.** Changing it later does not migrate existing icons.

### `start_url` and auth

- Never put a token, session id, or user-specific path in `start_url`. Use `/`.
- Do not point `start_url` at a deep route that can be logged-out; the app will bounce to `/login`
  and the user will think the icon is broken.
- If you want launch attribution, use `"?source=pwa"` **and** set `"id": "/"` so the identity does
  not change. Then strip the parameter with `history.replaceState` and make the SW's navigation
  fallback ignore the query string. For MySenpai, the analytics value is low and the router/auth
  complexity is real — skip the marker.

### `scope`

- `scope: "/"` covers the whole origin. Anything outside opens in a browser or Custom Tab.
- The service worker's scope (`/sw.js` at the root → `/`) is separate from the manifest `scope`.
  Keep them aligned.
- If you deploy under a subpath, `start_url`, `scope`, icon `src`s, Vite `base`, and the SW
  registration path must all agree. MySenpai deploys at the root on both targets, so `/` is correct.

### Vercel

The existing `app/vercel.json` rewrites everything to `/index.html`. Vercel checks the filesystem
before applying rewrites, so `/sw.js` and `/manifest.webmanifest` should still resolve — **verify
with `curl -I` after deploy**, because a rewrite that swallows them produces a manifest that parses
as HTML and a worker that registers a document.

Add:

```json
{
  "$schema": "https://openapi.vercel.sh/vercel.json",
  "rewrites": [{ "source": "/(.*)", "destination": "/index.html" }],
  "headers": [
    {
      "source": "/assets/(.*)",
      "headers": [{ "key": "Cache-Control", "value": "public, max-age=31536000, immutable" }]
    },
    {
      "source": "/sw.js",
      "headers": [{ "key": "Cache-Control", "value": "public, max-age=0, must-revalidate" }]
    },
    {
      "source": "/manifest.webmanifest",
      "headers": [
        { "key": "Content-Type", "value": "application/manifest+json" },
        { "key": "Cache-Control", "value": "public, max-age=0, must-revalidate" }
      ]
    }
  ]
}
```

`Service-Worker-Allowed` is only needed when the worker's scope must be wider than its directory.
At `/sw.js` it is unnecessary.

### nginx

The app is served by nginx 1.27 in Docker, with `/api` and `/ws` proxied. Do **not** add a
server-level `types { ... }` block: that replaces the entire inherited MIME map and breaks CSS/JS.
Use `default_type` inside an exact-match location instead.

```nginx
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

    # The SPA shell must revalidate so a new deploy is picked up.
    location = /index.html {
        add_header Cache-Control "no-cache" always;
    }
```

`add_header` does not apply to error responses unless you pass `always`. Keep the existing
`location ^~ /assets/` immutable rule; hashed filenames make it safe.

Verify after deploy:

```sh
curl -sI https://your.host/sw.js | grep -iE '^(HTTP|content-type|cache-control|location)'
curl -sI https://your.host/manifest.webmanifest | grep -iE '^(HTTP|content-type|cache-control)'
```

Expect `200`, a JavaScript content type for `sw.js`, `application/manifest+json` for the manifest,
`cache-control: no-cache`, and **no `location` header** — service worker registration fails on a
redirect.

### Other

- HTTPS is mandatory in production; a LAN IP over plain HTTP is not installable.
- `theme_color` must be an opaque color. No `rgba()`, no CSS variables.
- SVG icons work in Chrome but **not iOS**. Ship PNGs.
- Chrome desktop has a 1024 px icon ceiling; a 2048 px icon alone fails the check.

---

## 9. Minimum vs nice-to-have

| Item | Minimum | Nice-to-have | Why |
| --- | --- | --- | --- |
| `manifest.webmanifest` linked from `index.html` | Yes | | Without it there is no install promotion anywhere |
| `name`, `short_name` | Yes | | Dialog, launcher label |
| `icons` 192 + 512 PNG, `purpose: any` | Yes | | Documented criteria; real floor is 144 px |
| 512 maskable icon | | Yes | Android launcher looks intentional instead of white-plated |
| `apple-touch-icon` 180 PNG, opaque | Yes (iOS) | | iOS prefers it over manifest icons |
| `start_url: "/"` | Yes | | Avoids auth/deep-link breakage |
| `scope: "/"` | Yes | | Keeps navigation in the app window |
| `display: "standalone"` | Yes | | The install criteria and the app feel |
| `id: "/"` | | Yes (do it now) | Stable identity; makes future `start_url` changes safe |
| `theme_color`, `background_color` | | Yes | Splash + window tint; cheap |
| `description` | | Yes | Richer install dialog |
| `screenshots` (narrow + wide) | | Yes | Richer install UI on Android/desktop; skip until you have a signed-in screen worth showing |
| `shortcuts` | | Later | Nice, but each URL needs auth-safe routing and its own marker |
| `launch_handler` | | No | Chromium-only; `focus-existing` breaks `start_url` markers |
| `related_applications` / `getInstalledRelatedApps` | | No | Chromium-only, sync burden, no UX gain here |
| Service worker | | Yes | Offline shell, instant repeat loads, no Chrome default offline page |
| Update prompt | | Yes | Avoids stale-bundle bug reports |
| iOS meta tags (`mobile-web-app-capable`, `apple-mobile-web-app-capable`) | Yes | | iOS ≤ 25 standalone; suppresses Chromium deprecation warning |
| `apple-mobile-web-app-status-bar-style` | | Optional | `default` for a light UI |
| `beforeinstallprompt` capture | Chromium | | Only path to a custom install button |
| Install hint for iOS | Yes | | The only route on iOS |
| Dismissal memory | | Yes | Prevents nagging |

---

## 10. Exact code

### `app/public/manifest.webmanifest`

```json
{
  "$schema": "https://json.schemastore.org/web-manifest-combined.json",
  "id": "/",
  "name": "MySenpai — Learn by saying it out loud",
  "short_name": "MySenpai",
  "description": "A warm, voice-first recitation tutor for Indian school students.",
  "lang": "en-IN",
  "dir": "ltr",
  "start_url": "/",
  "scope": "/",
  "display": "standalone",
  "background_color": "#fbf4e7",
  "theme_color": "#fbf4e7",
  "categories": ["education"],
  "icons": [
    { "src": "/icons/icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any" },
    { "src": "/icons/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any" },
    { "src": "/icons/icon-512-maskable.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable" }
  ]
}
```

Add later, once you have real captures and a reason:

```json
  "screenshots": [
    { "src": "/screenshots/phone-recite.png", "sizes": "390x844", "type": "image/png", "form_factor": "narrow", "label": "Reciting a phrase with the streak diya visible" },
    { "src": "/screenshots/desktop-home.png", "sizes": "1440x900", "type": "image/png", "form_factor": "wide", "label": "Today's recitation deck" }
  ],
  "shortcuts": [
    { "name": "Start reciting", "short_name": "Recite", "url": "/", "icons": [{ "src": "/icons/icon-192.png", "sizes": "192x192" }] }
  ]
```

### `app/index.html` head additions

```html
    <link rel="manifest" href="/manifest.webmanifest" />
    <link rel="apple-touch-icon" href="/icons/apple-touch-icon-180.png" />
    <meta name="mobile-web-app-capable" content="yes" />
    <meta name="apple-mobile-web-app-capable" content="yes" />
    <meta name="apple-mobile-web-app-status-bar-style" content="default" />
    <meta name="apple-mobile-web-app-title" content="MySenpai" />
```

Keep the existing `<meta name="theme-color" content="#fbf4e7" />`.

### `app/public/sw.js`

```js
// Hand-written service worker. No Workbox.
// Goal: fresh HTML online, an offline shell, cached hashed assets, and no API caching.

const VERSION = 'v1'; // bump to force a clean cache
const SHELL_CACHE = `shell-${VERSION}`;
const ASSET_CACHE = `assets-${VERSION}`;

// One missing file must not fail the whole install, so add individually.
const PRECACHE = [
  '/',
  '/manifest.webmanifest',
  '/icons/icon-192.png',
  '/icons/icon-512.png',
  '/icons/apple-touch-icon-180.png',
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(SHELL_CACHE).then((cache) =>
      Promise.allSettled(PRECACHE.map((url) => cache.add(url)))
    )
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    (async () => {
      const keep = new Set([SHELL_CACHE, ASSET_CACHE]);
      for (const name of await caches.keys()) {
        if (!keep.has(name)) await caches.delete(name);
      }
      await self.clients.claim();
    })()
  );
});

// The page asks for this from the update toast; never skipWaiting on install.
self.addEventListener('message', (event) => {
  if (event.data && event.data.type === 'SKIP_WAITING') self.skipWaiting();
});

self.addEventListener('fetch', (event) => {
  const { request } = event;
  if (request.method !== 'GET') return;

  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;
  if (url.pathname.startsWith('/api/')) return; // never cache the API
  if (url.pathname.startsWith('/ws/')) return; // sockets never reach fetch anyway
  if (request.headers.has('range')) return; // audio/PDF partial content

  if (request.mode === 'navigate') {
    event.respondWith(networkFirstShell(request));
    return;
  }

  if (url.pathname.startsWith('/assets/')) {
    event.respondWith(cacheFirst(request, ASSET_CACHE));
  }
});

const NAV_TIMEOUT_MS = 3000;

async function networkFirstShell(request) {
  const cache = await caches.open(SHELL_CACHE);
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), NAV_TIMEOUT_MS);

  try {
    const fresh = await fetch(request, { signal: controller.signal });
    if (fresh.ok) await cache.put('/', fresh.clone()); // one shell, always replaced
    return fresh;
  } catch {
    // ignoreSearch so /?source=pwa and deep links resolve to the cached shell
    const shell = await cache.match('/', { ignoreSearch: true });
    if (shell) return shell;
    return new Response('Offline', { status: 503, headers: { 'Content-Type': 'text/plain' } });
  } finally {
    clearTimeout(timer);
  }
}

async function cacheFirst(request, cacheName) {
  const cache = await caches.open(cacheName);
  const hit = await cache.match(request);
  if (hit) return hit;

  const response = await fetch(request);
  if (response.ok) await cache.put(request, response.clone());
  return response;
}
```

Do not cache navigations cache-first. That is the one mistake that produces "users see the old app
for a week" and it cannot be fixed by a server header once the worker controls the page.

### `app/src/lib/pwa.ts` — registration + update toast

```ts
type BeforeInstallPromptEvent = Event & {
  prompt: () => Promise<void>;
  userChoice: Promise<{ outcome: 'accepted' | 'dismissed' }>;
};

export type { BeforeInstallPromptEvent };

type UpdateHandler = (apply: () => void) => void;

export function registerServiceWorker(onUpdateReady: UpdateHandler): void {
  if (!('serviceWorker' in navigator)) return;
  if (import.meta.env.DEV) return; // no worker in dev; avoids stale HMR

  let reloading = false;

  navigator.serviceWorker.addEventListener('controllerchange', () => {
    if (reloading) return; // reload exactly once
    reloading = true;
    window.location.reload();
  });

  window.addEventListener('load', async () => {
    try {
      const registration = await navigator.serviceWorker.register('/sw.js', {
        scope: '/',
        updateViaCache: 'none',
      });

      registration.addEventListener('updatefound', () => {
        const installing = registration.installing;
        if (!installing) return;

        installing.addEventListener('statechange', () => {
          if (installing.state !== 'installed') return;
          if (!navigator.serviceWorker.controller) return; // first install, no prompt

          onUpdateReady(() => {
            installing.postMessage({ type: 'SKIP_WAITING' });
          });
        });
      });

      // Check for a new build when the user comes back to the tab.
      document.addEventListener('visibilitychange', () => {
        if (document.visibilityState === 'visible') registration.update().catch(() => {});
      });
    } catch (error) {
      console.warn('Service worker registration failed', error);
    }
  });
}

export function takeInstallPrompt(): BeforeInstallPromptEvent | null {
  const event = (window as unknown as { __installPrompt?: BeforeInstallPromptEvent }).__installPrompt;
  return event ?? null;
}

export function isAppWindow(): boolean {
  if (typeof window === 'undefined') return false;

  // navigator.standalone is WebKit-only and absent from TypeScript's DOM lib.
  const nav = navigator as Navigator & { standalone?: boolean };
  if (nav.standalone === true) return true;

  const mq = (query: string) => window.matchMedia(query).matches;
  if (mq('(display-mode: standalone)') || mq('(display-mode: minimal-ui)')) return true;

  const iOS =
    /iphone|ipad|ipod/i.test(navigator.userAgent) ||
    (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
  return iOS && mq('(display-mode: fullscreen)');
}
```

Wire it in `main.tsx` before `createRoot(...).render(...)`, and pass the app's toast in:

```tsx
import { registerServiceWorker } from './lib/pwa';
import { toast } from './lib/toast'; // wherever ToastProvider exposes it

registerServiceWorker((apply) => {
  toast({
    message: 'A new version is ready.',
    actionLabel: 'Reload',
    onAction: apply,
    // Keep it on screen until the user acts.
  });
});
```

If `ToastProvider` does not expose a module-level `toast()`, move the call into a tiny component
inside the provider and pass a `showUpdate` callback into `registerServiceWorker`.

### Install UI copy (Lamp & Leaf)

One line, one action, only in a browser tab, dismissible:

- Chromium: **"Keep MySenpai on your Home Screen."** — action: **Add to Home Screen**
- iOS: **"Add MySenpai from the Share menu, then Add to Home Screen."** — no action button, or a
  single **Got it**.
- Never "Install our app". No badges, no repeated banner. Remember dismissal in
  `localStorage['mysenpai:install-dismissed']`.

---

## 11. Implementation order for this repo

1. Add `app/public/icons/` — `icon-192.png`, `icon-512.png`, `icon-512-maskable.png` (safe-zone
   padding), `apple-touch-icon-180.png` (opaque, square, no rounded corners).
2. Add `app/public/manifest.webmanifest` and link it from `index.html`, plus the iOS meta tags.
3. Add `app/public/sw.js` and register it from `main.tsx` (production only).
4. Add the inline `beforeinstallprompt` capture to `index.html`.
5. Add the quiet install note to the signed-in home page only, hidden when `isAppWindow()`.
6. Update `app/nginx.conf` with the three exact-match locations, and `app/vercel.json` with headers.
7. Verify:
   - Chrome DevTools → Application → Manifest: no installability errors; "Computed App Id" is `/`.
   - Application → Service Workers: activated, no no-op warning.
   - Offline reload of a deep link (`/teacher`) returns the shell.
   - `curl -sI` on `sw.js` and `manifest.webmanifest` as above.
   - Real iPhone: Share → Add to Home Screen → cold launch → sign in → confirm no browser chrome and
     that back navigation works.
   - Real Android: install from the in-app button, then confirm the launcher icon is not white-plated
     (maskable) and the splash background matches the paper color.

---

## Sources

Primary documentation:

- Chrome install criteria — <https://web.dev/articles/install-criteria>
- MDN, Making PWAs installable — <https://developer.mozilla.org/en-US/docs/Web/Progressive_web_apps/Guides/Making_PWAs_installable>
- Chrome, Revisiting installability criteria — <https://developer.chrome.com/blog/update-install-criteria>
- Chrome, manifest `id` — <https://developer.chrome.com/docs/capabilities/pwa-manifest-id>
- MDN, `launch_handler` — <https://developer.mozilla.org/en-US/docs/Web/Progressive_web_apps/Manifest/Reference/launch_handler>
- Chrome, Launch Handler API — <https://developer.chrome.com/docs/web-platform/launch-handler>
- web.dev, Richer install UI — <https://web.dev/articles/web-apps/richer-install-ui>
- MDN, `screenshots` — <https://developer.mozilla.org/en-US/docs/Web/Progressive_web_apps/Manifest/Reference/screenshots>
- MDN, `display-mode` — <https://developer.mozilla.org/en-US/docs/Web/CSS/@media/display-mode>
- MDN, `appinstalled` — <https://developer.mozilla.org/en-US/docs/Web/API/Window/appinstalled_event>
- Chrome, `getInstalledRelatedApps()` — <https://developer.chrome.com/docs/capabilities/get-installed-related-apps>
- MDN, `getInstalledRelatedApps()` — <https://developer.mozilla.org/en-US/docs/Web/API/Navigator/getInstalledRelatedApps>
- WebKit, Safari 26.0 features — <https://webkit.org/blog/17333/webkit-features-in-safari-26-0/>
- Apple, Add to Home Screen — <https://support.apple.com/guide/iphone/open-as-web-app-iphea86e5236/ios>
- WebKit bug 264218 (display-mode on iOS) — <https://bugs.webkit.org/show_bug.cgi?id=264218>
- MDN, PWA caching — <https://developer.mozilla.org/en-US/docs/Web/Progressive_web_apps/Guides/Caching>
- web.dev, Handling navigation requests — <https://web.dev/articles/handling-navigation-requests>

Deployment and tooling:

- vite-plugin-pwa guide — <https://vite-pwa-org.netlify.app/guide/>
- vite-plugin-pwa, Vercel — <https://vite-pwa-org.netlify.app/deployment/vercel>
- vite-plugin-pwa, nginx — <https://vite-pwa-org.netlify.app/deployment/nginx>
- vite-plugin-pwa releases — <https://github.com/vite-pwa/vite-plugin-pwa/releases>

Cross-checked secondary sources (dated 2026, useful for the implementation details the primary docs
omit):

- Installability criteria, per browser — <https://progressivewebapps.com/fundamentals/installability>
- Detecting installed apps — <https://progressivewebapps.com/installation/detecting-installation>
- iOS & iPadOS Home Screen web apps — <https://progressivewebapps.com/platforms/ios-safari>
- Service worker fetch handling and the no-op anti-pattern — <https://progressivewebapps.com/service-workers/fetch-handling>
- Firt.dev, iOS PWA compatibility — <https://firt.dev/notes/pwa-ios>
- OpenPWA, iOS install APIs — <https://openpwa.net/lab/behaviour/install-apis-on-ios>
- OpenPWA, iOS display-mode measurement — <https://openpwa.net/lab/behaviour/standalone-viewport-and-display-mode>
