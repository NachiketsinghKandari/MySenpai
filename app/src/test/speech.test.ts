// @vitest-environment happy-dom
import { describe, expect, it } from 'vitest';

import { speechChunks, voiceNeedsSecureOrigin } from '../lib/speech';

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

  it('keeps decimal numbers verbatim', () => {
    expect(speechChunks('The value is 3.14.')).toEqual(['The value is 3.14.']);
  });

  it('preserves decimals in long answers that split across chunks', () => {
    const text =
      'The area is 12.5 square units when the side measures 3.54 units across. ' +
      'Formulas with decimals like 0.75 or 2.5 appear in many Class 6 chapters.';
    const chunks = speechChunks(text);

    expect(chunks.length).toBeGreaterThan(1);
    expect(chunks.join(' ')).toBe(text);
    for (const chunk of chunks) {
      expect(chunk.length).toBeLessThanOrEqual(120);
    }
  });

  it('returns nothing for empty text', () => {
    expect(speechChunks('')).toEqual([]);
    expect(speechChunks('   ')).toEqual([]);
  });
});

describe('voiceNeedsSecureOrigin', () => {
  it('matches the browser secure-context rule', () => {
    const original = Object.getOwnPropertyDescriptor(window, 'isSecureContext');
    const setSecure = (value: boolean) => {
      Object.defineProperty(window, 'isSecureContext', {
        configurable: true,
        value,
      });
    };

    setSecure(true);
    expect(voiceNeedsSecureOrigin()).toBe(false);
    setSecure(false);
    expect(voiceNeedsSecureOrigin()).toBe(true);

    if (original) Object.defineProperty(window, 'isSecureContext', original);
  });
});
