// Hand-written service worker. No Workbox.
// Fresh HTML online, a cached shell offline, hashed assets cache-first.
// /api and /ws are never cached.

const VERSION = 'v2'; // bump only when the caching logic changes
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

// The page asks for this after the user accepts an update prompt.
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
  if (url.pathname === '/design' || url.pathname.startsWith('/design/')) return;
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
  const hit = await cache.match(request, { ignoreVary: true });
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
  const cached = await cache.match(request, { ignoreVary: true });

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
