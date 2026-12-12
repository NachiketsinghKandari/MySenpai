/**
 * Browser timing that is small enough to ship without a vendor.
 *
 * The API sends `X-Request-ID` and `Server-Timing`; this module keeps the
 * browser half of the same story: route commit, screen ready, API duration and
 * the read-back lifecycle. Samples are batched to `/api/client-metrics` on page
 * hide or every few seconds.
 *
 * Nothing here sends a query string, a token, or user content. Paths are
 * stripped at the boundary, so an audio URL cannot leak its token by accident.
 */

export type PerfKind =
  | 'api'
  | 'route'
  | 'screen'
  | 'navigation'
  | 'web-vital'
  | 'long-task'
  | 'tts'
  | 'error';

export interface PerfSample {
  kind: PerfKind;
  name: string;
  duration_ms?: number;
  status?: number;
  request_id?: string;
  detail?: string;
}

interface PerfConfig {
  apiBase: string;
  appVersion: string;
  sessionId: string;
  send: (url: string, body: string) => boolean;
  debug: boolean;
}

const MAX_QUEUE = 200;
const MAX_BATCH = 50;
const FLUSH_AT = 20;
const FLUSH_INTERVAL_MS = 20_000;

let config: PerfConfig | null = null;
let initialized = false;
let queue: PerfSample[] = [];
let routeStartedAt = now();
// Attach the last server request id to a browser error when one is available.
let lastRequestId: string | undefined;

function now(): number {
  return typeof performance !== 'undefined' ? performance.now() : Date.now();
}

function pageSessionId(): string {
  try {
    if (typeof crypto !== 'undefined' && 'randomUUID' in crypto) {
      return crypto.randomUUID();
    }
  } catch {
    // A blocked randomUUID is not a reason to lose the page id.
  }
  return `page-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 8)}`;
}

/** Path only. The fragment and query string never leave the browser. */
export function sanitizePath(path: string, limit = 80): string {
  let pathname = String(path || '');
  try {
    const url = new URL(pathname, 'https://local.invalid');
    pathname = url.pathname;
  } catch {
    pathname = pathname.split(/[?#]/, 1)[0];
  }
  return pathname.slice(0, limit) || '/';
}

/** Strip URLs to origin + pathname and remove any remaining query/fragment. */
export function sanitizeMessage(text: string, limit = 180): string {
  const cleaned = String(text || '')
    .replace(/https?:\/\/[^\s"'<>]+/g, (value) => {
      try {
        const url = new URL(value);
        return `${url.origin}${url.pathname}`;
      } catch {
        return value.split(/[?#]/, 1)[0];
      }
    })
    .replace(/[?#][^\s"'<>]*/g, '');
  return cleaned.slice(0, limit);
}

function enqueue(sample: PerfSample): void {
  const cleaned: PerfSample = {
    kind: sample.kind,
    name: sample.name.slice(0, 80),
    duration_ms:
      sample.duration_ms === undefined ? undefined : Math.max(0, Math.round(sample.duration_ms)),
    status: sample.status,
    request_id: sample.request_id?.slice(0, 64),
    detail: sample.detail?.slice(0, 200),
  };
  queue.push(cleaned);
  if (queue.length > MAX_QUEUE) queue = queue.slice(queue.length - MAX_QUEUE);
  if (config?.debug) {
    // eslint-disable-next-line no-console
    console.info('[perf]', cleaned);
  }
  if (queue.length >= FLUSH_AT) flushPerf();
}

function defaultSend(url: string, body: string): boolean {
  if (typeof navigator !== 'undefined' && typeof navigator.sendBeacon === 'function') {
    return navigator.sendBeacon(url, new Blob([body], { type: 'text/plain;charset=UTF-8' }));
  }
  if (typeof fetch === 'function') {
    void fetch(url, {
      method: 'POST',
      body,
      headers: { 'Content-Type': 'text/plain;charset=UTF-8' },
      keepalive: true,
    }).catch(() => undefined);
    return true;
  }
  return false;
}

export function initPerf(options: {
  apiBase: string;
  appVersion: string;
  send?: (url: string, body: string) => boolean;
  observe?: boolean;
}): void {
  if (initialized) return;
  initialized = true;
  const debug =
    typeof window !== 'undefined' &&
    new URLSearchParams(window.location.search).get('debug') === 'perf';
  config = {
    apiBase: options.apiBase.replace(/\/+$/, ''),
    appVersion: options.appVersion || 'dev',
    sessionId: pageSessionId(),
    send: options.send ?? defaultSend,
    debug,
  };

  if (debug && typeof window !== 'undefined') {
    (window as unknown as { __mysenpaiPerf?: unknown }).__mysenpaiPerf = {
      snapshot: () => [...queue],
      flush: () => flushPerf(true),
    };
  }
  if (options.observe !== false) installObservers();
}

/** Send the next batch. Returns true when the transport accepted it. */
export function flushPerf(force = false): boolean {
  if (!config || queue.length === 0) return false;
  if (!force && queue.length < FLUSH_AT) return false;
  let sent = false;
  while (queue.length > 0 && (force || queue.length >= FLUSH_AT)) {
    const batch = queue.slice(0, MAX_BATCH);
    const body = JSON.stringify({
      app_version: config.appVersion,
      session_id: config.sessionId,
      connection: connectionType(),
      samples: batch,
    });
    let accepted = false;
    try {
      accepted = config.send(`${config.apiBase}/api/client-metrics`, body);
    } catch {
      accepted = false;
    }
    if (!accepted) break;
    queue.splice(0, batch.length);
    sent = true;
  }
  return sent;
}

export function markRouteStart(): void {
  routeStartedAt = now();
}

export function recordRouteCommit(pathname: string): void {
  enqueue({
    kind: 'route',
    name: sanitizePath(pathname),
    duration_ms: now() - routeStartedAt,
  });
}

export function recordScreenReady(screen: string): void {
  enqueue({
    kind: 'screen',
    name: sanitizePath(screen, 40),
    duration_ms: now() - routeStartedAt,
  });
}

export function recordApi(input: {
  path: string;
  status: number;
  durationMs: number;
  requestId?: string | null;
  detail?: string;
}): void {
  if (input.requestId) lastRequestId = input.requestId;
  enqueue({
    kind: 'api',
    name: sanitizePath(input.path),
    status: input.status,
    duration_ms: input.durationMs,
    request_id: input.requestId ?? undefined,
    detail: input.detail,
  });
}

/** One uncaught browser error, with the route and the last request id. */
export function recordError(error: unknown, context: { route?: string } = {}): void {
  const name = error instanceof Error ? error.name : 'Error';
  const message = error instanceof Error ? error.message : String(error);
  const route = context.route ? ` @ ${sanitizePath(context.route)}` : '';
  enqueue({
    kind: 'error',
    name: name.slice(0, 80),
    detail: sanitizeMessage(`${message}${route}`, 200),
    request_id: lastRequestId,
  });
}

export interface TtsTiming {
  playing: () => void;
  ended: () => void;
  failed: (reason: string) => void;
}

/** Time from the click to the first audible frame. */
export function startTtsTiming(name: string): TtsTiming {
  const startedAt = now();
  let settled = false;
  let playing = false;

  return {
    playing() {
      if (settled || playing) return;
      playing = true;
      enqueue({ kind: 'tts', name, duration_ms: now() - startedAt, detail: 'playing' });
    },
    ended() {
      if (settled) return;
      settled = true;
      enqueue({ kind: 'tts', name, duration_ms: now() - startedAt, detail: 'ended' });
    },
    failed(reason: string) {
      if (settled) return;
      settled = true;
      enqueue({
        kind: 'tts',
        name,
        duration_ms: now() - startedAt,
        detail: `failed:${reason}`.slice(0, 160),
      });
    },
  };
}

function connectionType(): string | undefined {
  if (typeof navigator === 'undefined') return undefined;
  const navigatorWithConnection = navigator as Navigator & {
    connection?: { effectiveType?: string };
  };
  return navigatorWithConnection.connection?.effectiveType;
}

function installObservers(): void {
  if (
    typeof window === 'undefined' ||
    typeof document === 'undefined' ||
    typeof performance === 'undefined'
  ) {
    return;
  }

  try {
    const navigation = performance.getEntriesByType('navigation')[0] as
      | PerformanceNavigationTiming
      | undefined;
    if (navigation) {
      enqueue({
        kind: 'navigation',
        name: 'document',
        duration_ms: navigation.duration,
        detail: `ttfb=${Math.round(navigation.responseStart)};dcl=${Math.round(
          navigation.domContentLoadedEventEnd,
        )}`,
      });
    }
  } catch {
    // Navigation timing is an enhancement.
  }

  if (typeof PerformanceObserver !== 'undefined') {
    observe('largest-contentful-paint', (entry) => {
      enqueue({ kind: 'web-vital', name: 'lcp', duration_ms: entry.startTime });
    });
    observe('longtask', (entry) => {
      enqueue({ kind: 'long-task', name: 'main-thread', duration_ms: entry.duration });
    });
  }

  window.addEventListener('pagehide', () => flushPerf(true));
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'hidden') flushPerf(true);
  });
  window.addEventListener('error', (event) => {
    // Resource load failures have a target other than window and no Error.
    if (event.target && event.target !== window) return;
    recordError(event.error ?? event.message, { route: location.pathname });
  });
  window.addEventListener('unhandledrejection', (event) => {
    recordError(event.reason, { route: location.pathname });
  });
  window.setInterval(() => {
    if (queue.length >= FLUSH_AT) flushPerf();
  }, FLUSH_INTERVAL_MS);
}

function observe(type: string, onEntry: (entry: PerformanceEntry) => void): void {
  try {
    const observer = new PerformanceObserver((list) => {
      for (const entry of list.getEntries()) onEntry(entry);
    });
    observer.observe({ type, buffered: true } as PerformanceObserverInit);
  } catch {
    // Some browsers do not expose every entry type.
  }
}

export function perfSnapshot(): PerfSample[] {
  return [...queue];
}

/** Test seam. Production never calls this. */
export function resetPerfForTests(): void {
  config = null;
  initialized = false;
  queue = [];
  routeStartedAt = now();
  lastRequestId = undefined;
}
