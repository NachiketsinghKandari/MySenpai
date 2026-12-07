// @vitest-environment happy-dom
import { describe, expect, it } from 'vitest';

import {
  base64ToPcm16,
  floatToPcm16,
  mergePcm,
  pcmToBase64,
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

  it('drops an incomplete trailing byte instead of failing', () => {
    // "AQI=" is two bytes; "AQI" would decode to one full sample plus a byte.
    const decoded = base64ToPcm16('AQI=');

    expect(Array.from(decoded)).toEqual([513]);
  });
});
