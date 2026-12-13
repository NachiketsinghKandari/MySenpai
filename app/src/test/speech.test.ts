// @vitest-environment happy-dom
import { describe, expect, it } from 'vitest';

import { speechChunks } from '../lib/speech';

describe('speechChunks', () => {
  it('keeps a short answer in one chunk', () => {
    expect(speechChunks('Plants make food.')).toEqual(['Plants make food.']);
  });

  it('merges short sentences up to the chunk budget', () => {
    const chunks = speechChunks('Plants make food. They release oxygen.');

    expect(chunks).toEqual(['Plants make food. They release oxygen.']);
  });

  it('splits long answers across chunks on sentence boundaries', () => {
    const first = 'Plants make food using sunlight, water, and air.';
    const second = 'This process is called photosynthesis by scientists.';
    const third = 'Oxygen is released as a by-product for us to breathe.';
    const chunks = speechChunks(`${first} ${second} ${third}`);

    expect(chunks.length).toBeGreaterThan(1);
    for (const chunk of chunks) {
      expect(chunk.length).toBeLessThanOrEqual(120);
    }
    expect(chunks.join(' ')).toBe(`${first} ${second} ${third}`);
  });

  it('hard-splits a sentence with no terminator', () => {
    const long = Array.from({ length: 40 }, () => 'photosynthesis').join(' ');
    const chunks = speechChunks(long);

    expect(chunks.length).toBeGreaterThan(1);
    for (const chunk of chunks) {
      expect(chunk.length).toBeLessThanOrEqual(120);
    }
    expect(chunks.join(' ')).toBe(long);
  });

  it('returns nothing for empty text', () => {
    expect(speechChunks('')).toEqual([]);
    expect(speechChunks('   ')).toEqual([]);
  });
});
