/**
 * Small in-memory cache for the catalog screens.
 *
 * Read and Practice are separate routes but read the same chapter. Without a
 * cache every tab switch unmounts the page and pays another API round trip.
 * These entries live for one page session; a full reload starts clean.
 *
 * The cache is deliberately not persisted to localStorage: answers and class
 * data should not survive a sign-out or another account on the same device.
 */

const DEFAULT_TTL_MS = 5 * 60 * 1000;

interface Entry {
  value: unknown;
  storedAt: number;
  ttlMs: number;
}

const entries = new Map<string, Entry>();
const pending = new Map<string, Promise<unknown>>();

// Bumped on every clear (sign-in/out). A loader started before the clear
// must not write its result into the next account's cache when it lands.
let generation = 0;

export const HOME_CACHE_KEY = 'home';

export function chapterCacheKey(chapterId: string): string {
  return `chapter:${chapterId}`;
}

export function studyCacheKey(chapterId: string): string {
  return `study:${chapterId}`;
}

export function readCached<T>(key: string): T | null {
  const entry = entries.get(key);
  if (!entry) return null;
  if (Date.now() - entry.storedAt > entry.ttlMs) {
    entries.delete(key);
    return null;
  }
  return entry.value as T;
}

export function writeCached<T>(key: string, value: T, ttlMs = DEFAULT_TTL_MS): void {
  entries.set(key, { value, storedAt: Date.now(), ttlMs });
}

export function dropCached(key: string): void {
  entries.delete(key);
}

export function clearApiCache(): void {
  entries.clear();
  pending.clear();
  generation += 1;
}

/**
 * Return a fresh cached value, or run the loader once and share the in-flight
 * promise with every caller. This is what makes the sibling-tab prefetch and
 * the page's own request collapse into one network call.
 */
export function cached<T>(
  key: string,
  loader: () => Promise<T>,
  ttlMs = DEFAULT_TTL_MS,
): Promise<T> {
  const hit = readCached<T>(key);
  if (hit !== null) return Promise.resolve(hit);

  const running = pending.get(key);
  if (running) return running as Promise<T>;

  const startedAtGeneration = generation;
  const promise = loader()
    .then((value) => {
      if (startedAtGeneration === generation) {
        writeCached(key, value, ttlMs);
      }
      return value;
    })
    .finally(() => {
      if (pending.get(key) === promise) {
        pending.delete(key);
      }
    });
  pending.set(key, promise);
  return promise;
}
