// @vitest-environment happy-dom
import { afterEach, describe, expect, it, vi } from 'vitest';
import {
  cached,
  clearApiCache,
  readCached,
  writeCached,
} from '../lib/api/cache';

afterEach(() => {
  clearApiCache();
  vi.restoreAllMocks();
});

describe('api cache', () => {
  it('serves a fresh entry without calling the loader', async () => {
    writeCached('study:chp-1', { answer: 'photosynthesis' }, 1000);
    const loader = vi.fn(async () => ({ answer: 'other' }));

    await expect(cached('study:chp-1', loader)).resolves.toEqual({
      answer: 'photosynthesis',
    });
    expect(loader).not.toHaveBeenCalled();
  });

  it('deduplicates an in-flight load', async () => {
    let resolve: (value: number) => void = () => undefined;
    const loader = vi.fn(
      () =>
        new Promise<number>((done) => {
          resolve = done;
        }),
    );

    const first = cached('home', loader);
    const second = cached('home', loader);
    expect(loader).toHaveBeenCalledTimes(1);

    resolve(7);
    await expect(first).resolves.toBe(7);
    await expect(second).resolves.toBe(7);
    expect(readCached('home')).toBe(7);
  });

  it('expires an entry after its ttl', () => {
    vi.spyOn(Date, 'now').mockReturnValue(1_000);
    writeCached('chapter:chp-1', { id: 'chp-1' }, 10);
    expect(readCached('chapter:chp-1')).toEqual({ id: 'chp-1' });

    vi.spyOn(Date, 'now').mockReturnValue(1_011);
    expect(readCached('chapter:chp-1')).toBeNull();
  });

  it('does not let a pre-clear load overwrite the next account', async () => {
    let resolve: (value: { user: string }) => void = () => undefined;
    const loader = vi.fn(
      () =>
        new Promise<{ user: string }>((done) => {
          resolve = done;
        }),
    );

    const first = cached('home', loader);
    clearApiCache();
    writeCached('home', { user: 'two' });

    resolve({ user: 'one' });
    await expect(first).resolves.toEqual({ user: 'one' });
    expect(readCached('home')).toEqual({ user: 'two' });
  });

  it('clears everything on sign-out', () => {
    writeCached('home', { user: 'one' });
    clearApiCache();
    expect(readCached('home')).toBeNull();
  });
});
