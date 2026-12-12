// @vitest-environment happy-dom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { waitForPlayable } from '../lib/liveOpening';

describe('ready frame', () => {
  beforeEach(() => {
    vi.useFakeTimers();
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it('stops waiting on a suspended context instead of hanging forever', async () => {
    let settled = false;
    const stuck = {
      resume: () => new Promise<void>(() => undefined),
    } as unknown as AudioContext;

    const frame = waitForPlayable(stuck).then(() => {
      settled = true;
    });

    await vi.advanceTimersByTimeAsync(1499);
    expect(settled).toBe(false);

    await vi.advanceTimersByTimeAsync(1);
    await frame;
    expect(settled).toBe(true);
  });

  it('sends ready even when resume() rejects', async () => {
    const blocked = {
      resume: () => Promise.reject(new Error('blocked')),
    } as unknown as AudioContext;

    await expect(waitForPlayable(blocked)).resolves.toBeUndefined();
  });
});
