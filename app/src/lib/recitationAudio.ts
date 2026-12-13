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

/** The AudioContext constructor, with the pre-14.1 Safari prefix aliased. */
export function audioContextCtor(): typeof AudioContext {
  const prefixed = (
    window as Window & { webkitAudioContext?: typeof AudioContext }
  ).webkitAudioContext;
  return window.AudioContext ?? prefixed;
}

/**
 * Open a context at the requested rate, falling back to the hardware rate.
 *
 * Some WebKit/Android builds reject a hardware-independent sample rate. For
 * playback the graph resamples our buffers, so the default rate is a correct
 * fallback. For capture the caller must check `context.sampleRate` and
 * resample to the rate the server expects (see resampleToRate).
 */
export function createAudioContext(options?: AudioContextOptions): AudioContext {
  const Ctor = audioContextCtor();
  try {
    return new Ctor(options);
  } catch {
    return new Ctor();
  }
}

/** Open the playback graph at the rate the clips are synthesised at. */
export function openPlaybackContext(rate = PLAYBACK_SAMPLE_RATE): AudioContext {
  return createAudioContext({ sampleRate: rate });
}

/** Open the capture graph at the rate the server expects (16 kHz PCM). */
export function openCaptureContext(): AudioContext {
  return createAudioContext({ sampleRate: CAPTURE_SAMPLE_RATE });
}

/**
 * Linear-interpolation resample. Speech STT tolerates this easily; it exists
 * for builds (notably Safari) that silently run the capture context at the
 * hardware rate instead of the requested 16 kHz.
 */
export function resampleToRate(
  input: Float32Array,
  fromRate: number,
  toRate: number,
): Float32Array {
  if (fromRate === toRate || input.length === 0) return input;
  const ratio = fromRate / toRate;
  const outputLength = Math.max(1, Math.floor(input.length / ratio));
  const output = new Float32Array(outputLength);
  for (let index = 0; index < outputLength; index += 1) {
    const position = index * ratio;
    const base = Math.floor(position);
    const fraction = position - base;
    const next = Math.min(base + 1, input.length - 1);
    output[index] = input[base] * (1 - fraction) + input[next] * fraction;
  }
  return output;
}

/**
 * Streaming resampler for capture buffers. Worklet messages arrive in small
 * chunks (128 frames); resampling each independently floors every chunk and
 * drifts the stream rate (42 of 42.67 samples at 48→16 kHz = 15.75 kHz sent
 * as 16 kHz). This carries the fractional read position and the unconsumed
 * tail across pushes so the output rate is exact over time.
 */
export class StreamResampler {
  private leftover: Float32Array = new Float32Array(0);
  private fraction = 0;

  constructor(
    private readonly fromRate: number,
    private readonly toRate: number,
  ) {}

  push(input: Float32Array): Float32Array {
    if (this.fromRate === this.toRate) return input;
    const ratio = this.fromRate / this.toRate;
    const buffer = new Float32Array(this.leftover.length + input.length);
    buffer.set(this.leftover);
    buffer.set(input, this.leftover.length);
    const output: number[] = [];
    let position = this.fraction;
    while (Math.floor(position) + 1 < buffer.length) {
      const base = Math.floor(position);
      const part = position - base;
      output.push(buffer[base] * (1 - part) + buffer[base + 1] * part);
      position += ratio;
    }
    // The next read position can overshoot this buffer by up to one step;
    // carry the overshoot as the fraction into the next buffer instead of
    // dropping it, which would drift the output rate.
    const start = Math.min(Math.floor(position), buffer.length);
    this.leftover = buffer.slice(start);
    this.fraction = position - start;
    return Float32Array.from(output);
  }
}
