// Word timing for the answer reveal.
//
// Sarvam TTS does not return word timestamps, but the server compiles the
// canonical `WordMarks` envelope from the clip it stored. When that envelope is
// present, the browser uses its starts directly; the PCM estimator below is
// only the fallback for a reveal whose clip was never compiled.

export interface WordMark {
  index: number;
  text: string;
  start_ms: number;
  end_ms: number;
}

export interface WordMarks {
  schema: number;
  unit: 'ms';
  epoch: 'clip';
  end: 'exclusive';
  duration_ms: number;
  text_sha256: string;
  token_count: number;
  words: WordMark[];
}

export function marksForWords(
  marks: WordMarks | null | undefined,
  words: string[],
): WordMarks | null {
  if (!marks) return null;
  if (
    marks.schema !== 2 ||
    marks.unit !== 'ms' ||
    marks.epoch !== 'clip' ||
    marks.end !== 'exclusive'
  ) {
    return null;
  }
  if (marks.token_count !== words.length || marks.words.length !== words.length) {
    return null;
  }
  for (let index = 0; index < words.length; index += 1) {
    const mark = marks.words[index];
    if (mark.index !== index || mark.text !== words[index]) return null;
    if (!Number.isFinite(mark.start_ms) || !Number.isFinite(mark.end_ms)) return null;
    if (mark.start_ms < 0 || mark.start_ms >= mark.end_ms) return null;
    if (mark.end_ms > marks.duration_ms) return null;
  }
  return marks;
}

export function wordStartsFromMarks(marks: WordMarks): number[] {
  return marks.words.map((word) => word.start_ms);
}

export type WordStartsSource = 'marks' | 'pcm' | 'estimate';

export interface ResolvedWordStarts {
  starts: number[];
  source: WordStartsSource;
  /** Server marks were present but did not validate against `words`. */
  marksInvalid: boolean;
}

/**
 * Resolve reveal word starts in fallback order: valid server marks, then
 * PCM-derived starts, then duration-weighted estimates. Invalid or missing
 * marks never disable underlining; `marksInvalid` lets the caller log the
 * diagnostic (once per reveal) while the fallback clock takes over.
 */
export function resolveWordStarts({
  words,
  marks,
  pcmSamples,
  sampleRate,
  durationMs,
}: {
  words: string[];
  marks?: WordMarks | null;
  pcmSamples?: Int16Array | null;
  sampleRate?: number;
  durationMs?: number;
}): ResolvedWordStarts {
  if (!words.length) return { starts: [], source: 'estimate', marksInvalid: false };
  const accepted = marksForWords(marks, words);
  if (accepted) {
    return { starts: wordStartsFromMarks(accepted), source: 'marks', marksInvalid: false };
  }
  const marksInvalid = Boolean(marks);
  if (pcmSamples && pcmSamples.length && sampleRate && sampleRate > 0) {
    const pcmStarts = wordStartsFromPcm(pcmSamples, sampleRate, words);
    if (pcmStarts && pcmStarts.length === words.length) {
      return { starts: pcmStarts, source: 'pcm', marksInvalid };
    }
  }
  const total =
    durationMs ??
    (pcmSamples && sampleRate && sampleRate > 0
      ? (pcmSamples.length / sampleRate) * 1000
      : Math.max(2000, words.length * 380));
  return { starts: estimateWordStarts(words, total), source: 'estimate', marksInvalid };
}

/** Index of the last word whose start has been reached, or -1. */
export function activeWordAt(starts: number[], elapsedMs: number): number {
  let active = -1;
  for (let index = 0; index < starts.length; index += 1) {
    if (elapsedMs < starts[index]) break;
    active = index;
  }
  return active;
}

/** Reading-pace total for a reveal with no clip duration of its own. */
export function fallbackDurationMs(
  words: string[],
  marks?: WordMarks | null,
  durationMs?: number,
): number {
  return durationMs ?? marks?.duration_ms ?? Math.max(2000, words.length * 380);
}

export function estimateWordStarts(words: string[], durationMs: number): number[] {
  if (!words.length) return [];
  const total = Math.max(240, durationMs);
  const weights = words.map((word) => speechWeight(word));
  const sum = weights.reduce((left, right) => left + right, 0) || 1;
  let elapsed = 0;
  return words.map((_, index) => {
    const start = (elapsed / sum) * total;
    elapsed += weights[index];
    return Math.round(start);
  });
}

export function wordStartsFromPcm(
  samples: Int16Array,
  sampleRate: number,
  words: string[],
): number[] | null {
  if (!words.length || !samples.length || sampleRate <= 0) return null;
  const totalMs = (samples.length / sampleRate) * 1000;
  if (totalMs < 400) return null;

  const frameMs = 20;
  const frameSamples = Math.max(1, Math.round((sampleRate * frameMs) / 1000));
  const rms: number[] = [];
  for (let offset = 0; offset < samples.length; offset += frameSamples) {
    const end = Math.min(samples.length, offset + frameSamples);
    let sum = 0;
    for (let index = offset; index < end; index += 1) {
      const value = samples[index] / 32768;
      sum += value * value;
    }
    rms.push(Math.sqrt(sum / Math.max(1, end - offset)));
  }
  if (rms.length < 4) return null;

  const sorted = [...rms].sort((left, right) => left - right);
  const floor = sorted[Math.floor(sorted.length * 0.1)] ?? 0;
  const peak = sorted[Math.floor(sorted.length * 0.95)] ?? 0;
  if (peak < 0.004) return null;
  const threshold = Math.max(floor * 2.2, Math.min(peak * 0.14, 0.018), 0.0035);

  const regions: Array<{ start: number; end: number }> = [];
  let open = -1;
  for (let index = 0; index < rms.length; index += 1) {
    const voiced = rms[index] > threshold;
    if (voiced && open < 0) open = index;
    if (!voiced && open >= 0) {
      regions.push({ start: open * frameMs, end: index * frameMs });
      open = -1;
    }
  }
  if (open >= 0) regions.push({ start: open * frameMs, end: rms.length * frameMs });

  // Drop clicks and fuse pauses that are too short to be a breath.
  const merged: Array<{ start: number; end: number }> = [];
  for (const region of regions) {
    if (region.end - region.start < 60) continue;
    const previous = merged[merged.length - 1];
    if (previous && region.start - previous.end < 70) {
      previous.end = region.end;
    } else {
      merged.push({ ...region });
    }
  }
  if (!merged.length) return null;

  const firstStart = merged[0].start;
  const lastEnd = Math.min(totalMs, merged[merged.length - 1].end + 40);
  if (lastEnd - firstStart < 240) return null;

  const global = distributeRange(
    words,
    words.map((_, index) => index),
    firstStart,
    lastEnd,
    false,
  );

  // Each detected pause is a phrase boundary. Snap it to the nearest word
  // boundary from the even estimate, then distribute each phrase inside its
  // own audio run so the words cannot drift across a breath.
  const anchors: Array<{ word: number; time: number }> = [{ word: 0, time: firstStart }];
  for (const region of merged.slice(1)) {
    let best = -1;
    let bestDistance = Number.POSITIVE_INFINITY;
    for (let index = 1; index < words.length; index += 1) {
      const distance = Math.abs(global[index] - region.start);
      if (distance < bestDistance) {
        bestDistance = distance;
        best = index;
      }
    }
    if (best > anchors[anchors.length - 1].word && bestDistance < 650) {
      anchors.push({ word: best, time: Math.max(region.start, anchors[anchors.length - 1].time + 60) });
    }
  }
  if (anchors.length > 1) {
    anchors.push({ word: words.length, time: Math.max(lastEnd, anchors[anchors.length - 1].time + 120) });
  }

  const starts = new Array<number>(words.length).fill(0);
  if (anchors.length > 1) {
    for (let index = 0; index < anchors.length - 1; index += 1) {
      const from = anchors[index];
      const to = anchors[index + 1];
      const indices: number[] = [];
      for (let word = from.word; word < to.word; word += 1) indices.push(word);
      distributeRange(words, indices, from.time, to.time, false, starts);
    }
  } else {
    distributeRange(words, words.map((_, index) => index), firstStart, lastEnd, false, starts);
  }

  let previous = -1;
  for (let index = 0; index < starts.length; index += 1) {
    starts[index] = Math.max(starts[index], previous + 40);
    previous = starts[index];
  }
  return starts.map((value) => Math.round(value));
}

function distributeRange(
  words: string[],
  indices: number[],
  startMs: number,
  endMs: number,
  includePause: boolean,
  output: number[] = [],
): number[] {
  const span = Math.max(1, endMs - startMs);
  const weights = indices.map((index) => speechWeight(words[index]) + (includePause ? pauseWeight(words[index]) : 0));
  const total = weights.reduce((left, right) => left + right, 0) || 1;
  let elapsed = 0;
  indices.forEach((index, position) => {
    output[index] = Math.round(startMs + (elapsed / total) * span);
    elapsed += weights[position];
  });
  return output;
}

function speechWeight(word: string): number {
  const clean = word.toLowerCase().replace(/[^\p{L}\p{N}]/gu, '');
  if (!clean) return 0.6;
  const latin = clean.match(/[aeiouy]+/g)?.length ?? 0;
  const devanagari = clean.match(/[\u0900-\u097f]/g)?.length ?? 0;
  const syllables = Math.max(1, latin || Math.ceil(devanagari / 2) || Math.ceil(clean.length / 3));
  return Math.min(9, syllables) + 0.7;
}

function pauseWeight(word: string): number {
  if (/[.!?]$/.test(word)) return 2.4;
  if (/[,;:]$/.test(word)) return 1.2;
  return 0;
}
