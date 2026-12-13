// @vitest-environment happy-dom
import { describe, expect, it } from 'vitest';

import {
  base64ToPcm16,
  floatToPcm16,
  mergePcm,
  pcmToBase64,
  resampleToRate,
  StreamResampler,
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

  it('stream-resamples consecutive 128-frame buffers without rate drift', () => {
    // Worklet messages are 128 frames; at 48→16 kHz each buffer yields
    // 42.67 samples. Per-buffer flooring would drift to 15.75 kHz.
    const resampler = new StreamResampler(48000, 16000);
    const buffers = 30;
    let produced = 0;
    let value = 0;
    for (let round = 0; round < buffers; round += 1) {
      const input = new Float32Array(128);
      for (let index = 0; index < input.length; index += 1) {
        input[index] = value / 48000;
        value += 1;
      }
      produced += resampler.push(input).length;
    }

    const expected = (buffers * 128) / 3;
    expect(Math.abs(produced - expected)).toBeLessThan(1);
  });

  it('stream resampler preserves the signal phase order', () => {
    const resampler = new StreamResampler(48000, 16000);
    const first = resampler.push(new Float32Array([0, 0.3, 0.6, 0.9, 0.6, 0.3, 0, -0.3, -0.6]));
    const second = resampler.push(new Float32Array([-0.9, -0.6, -0.3, 0]));

    expect(first.length + second.length).toBeLessThanOrEqual(5);
    expect(first[0]).toBeCloseTo(0);
    expect(first[1]).toBeCloseTo(0.9);
  });

  it('drops an incomplete trailing byte instead of failing', () => {
    // "AQI=" is two bytes; "AQI" would decode to one full sample plus a byte.
    const decoded = base64ToPcm16('AQI=');

    expect(Array.from(decoded)).toEqual([513]);
  });
});
