// @vitest-environment happy-dom
import { describe, expect, it } from 'vitest';

import {
  base64ToPcm16,
  floatToPcm16,
  mergePcm,
  pcmToBase64,
  resampleToRate,
} from '../lib/recitationAudio';

describe('recitation PCM helpers', () => {
  it('clamps float samples into the signed 16-bit range', () => {
    const pcm = floatToPcm16(new Float32Array([0, 0.5, -0.5, 1.5, -1.5]));

    expect(Array.from(pcm)).toEqual([0, 16383, -16384, 32767, -32768]);
  });

  it('round-trips signed 16-bit samples through base64', () => {
    const original = new Int16Array([0, 1, -1, 1234, -1234, 32767, -32768]);

    expect(Array.from(base64ToPcm16(pcmToBase64(original)))).toEqual(
      Array.from(original),
    );
  });

  it('merges chunks in the order they were spoken', () => {
    const merged = mergePcm([new Int16Array([1, 2]), new Int16Array([]), new Int16Array([3])]);

    expect(Array.from(merged)).toEqual([1, 2, 3]);
  });

  it('resamples a 48 kHz capture stream down to 16 kHz', () => {
    const input = new Float32Array([0, 0.3, 0.6, 0.9, 0.6, 0.3, 0, -0.3, -0.6]);

    const output = resampleToRate(input, 48000, 16000);

    expect(output.length).toBe(3);
    expect(output[0]).toBeCloseTo(0);
    expect(output[1]).toBeCloseTo(0.9);
    expect(output[2]).toBeCloseTo(0);
  });

  it('passes samples through untouched when the rates already match', () => {
    const input = new Float32Array([0.1, -0.2, 0.3]);

    expect(resampleToRate(input, 16000, 16000)).toBe(input);
    expect(resampleToRate(new Float32Array([]), 48000, 16000)).toEqual(
      new Float32Array([]),
    );
  });

  it('drops an incomplete trailing byte instead of failing', () => {
    // "AQI=" is two bytes; "AQI" would decode to one full sample plus a byte.
    const decoded = base64ToPcm16('AQI=');

    expect(Array.from(decoded)).toEqual([513]);
  });
});
