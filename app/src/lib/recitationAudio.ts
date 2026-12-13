/** PCM helpers and the one playback context shared by the recitation page. */

/** The rate server clips are synthesised at. */
export const PLAYBACK_SAMPLE_RATE = 24000;
/** The rate the mic capture graph opens at. */
export const CAPTURE_SAMPLE_RATE = 16000;

export function floatToPcm16(input: Float32Array): Int16Array {
  const output = new Int16Array(input.length);
  for (let index = 0; index < input.length; index += 1) {
    const sample = Math.max(-1, Math.min(1, input[index]));
    output[index] = sample < 0 ? sample * 0x8000 : sample * 0x7fff;
  }
  return output;
}

export function pcmToBase64(samples: Int16Array): string {
  const bytes = new Uint8Array(samples.buffer, samples.byteOffset, samples.byteLength);
  let binary = '';
  const chunk = 0x8000;
  for (let index = 0; index < bytes.length; index += chunk) {
    binary += String.fromCharCode(...bytes.subarray(index, index + chunk));
  }
  return btoa(binary);
}

export function mergePcm(buffers: Int16Array[]): Int16Array {
  const length = buffers.reduce((sum, buffer) => sum + buffer.length, 0);
  const merged = new Int16Array(length);
  let offset = 0;
  for (const buffer of buffers) {
    merged.set(buffer, offset);
    offset += buffer.length;
  }
  return merged;
}

export function base64ToPcm16(encoded: string): Int16Array {
  const binary = atob(encoded);
  const bytes = new Uint8Array(binary.length);
  for (let index = 0; index < binary.length; index += 1) {
    bytes[index] = binary.charCodeAt(index);
  }
  // The byte length can be odd only for a corrupt frame; drop the last byte
  // instead of throwing in the middle of playback.
  return new Int16Array(bytes.buffer, 0, Math.floor(bytes.byteLength / 2));
}

/**
 * Open the playback graph at the rate the clips are synthesised at.
 *
 * Some WebKit/Android builds reject a hardware-independent sample rate. The
 * graph resamples our 24 kHz buffers when it runs at 44.1/48 kHz, so the
 * default rate is a correct fallback and much better than a silent tutor.
 */
export function openPlaybackContext(rate = PLAYBACK_SAMPLE_RATE): AudioContext {
  try {
    return new AudioContext({ sampleRate: rate });
  } catch {
    return new AudioContext();
  }
}
