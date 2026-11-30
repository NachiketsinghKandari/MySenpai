/**
 * Where the API lives, and whether the build was told.
 *
 * The Docker image builds with VITE_API_BASE="" on purpose: same origin, and
 * nginx proxies /api and /ws. A Vercel build has no such proxy, so it must
 * carry the public API origin. If it does not, the old fallback pointed the
 * deployed site at the visitor's own laptop — a confusing dead end. This
 * resolver keeps the local default and reports the misconfiguration instead.
 */

const LOCAL_HOSTS = new Set(['localhost', '127.0.0.1', '::1', '[::1]']);

export function isLocalHost(hostname: string): boolean {
  const host = (hostname || '').toLowerCase();
  return LOCAL_HOSTS.has(host) || host.endsWith('.localhost') || host.endsWith('.local');
}

export interface ApiBase {
  base: string;
  missing: boolean;
}

export function resolveApiBase(configured: string | undefined, hostname: string): ApiBase {
  if (configured !== undefined) {
    // An empty string is a deliberate "same origin" build (Docker + nginx).
    return { base: configured.trim().replace(/\/+$/, ''), missing: false };
  }
  if (isLocalHost(hostname)) {
    return { base: 'http://127.0.0.1:8010', missing: false };
  }
  // Same origin is the only sensible attempt: it is correct behind a reverse
  // proxy, and the notice explains the 404s when there is none.
  return { base: '', missing: true };
}
