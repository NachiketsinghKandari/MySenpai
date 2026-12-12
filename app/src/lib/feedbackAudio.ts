/**
 * Positive feedback cues, synthesised — no samples, no network.
 *
 * The register (D13) allows a chime, not a sound effect library: one cue at a
 * time, gesture-gated, muteable, and never negative. `feedback-motion.md` fixes
 * the two cues:
 *
 *   correct     C5 then G5, 150ms apart, 450ms total
 *   completion  C5, E5, G5 arpeggio, 720ms total
 *
 * Timbre is a triangle oscillator through a 2600Hz lowpass, per note a 0.28
 * gain envelope, then a 0.12 master gain. The audio context is created only from
 * a user gesture (the mic tap), because a context made on load is suspended on
 * iOS and would fail silently.
 */

export type CueKind = 'correct' | 'complete';

export interface CueNote {
  frequency: number;
  /** Milliseconds from the start of the cue. */
  at: number;
}

export interface Cue {
  notes: CueNote[];
  /** Milliseconds; the cue is considered finished after this. */
  duration: number;
}

const C5 = 523.25;
const E5 = 659.25;
const G5 = 783.99;

export const CUES: Record<CueKind, Cue> = {
  correct: {
    notes: [
      { frequency: C5, at: 0 },
      { frequency: G5, at: 150 },
    ],
    duration: 450,
  },
  complete: {
    notes: [
      { frequency: C5, at: 0 },
      { frequency: E5, at: 240 },
      { frequency: G5, at: 480 },
    ],
    duration: 720,
  },
};

const NOTE_SECONDS = 0.32;
const NOTE_PEAK = 0.28;
const MASTER_GAIN = 0.12;
const LOWPASS_HZ = 2600;

let context: AudioContext | null = null;
let muted = false;
let inFlight: { stop: () => void; endsAt: number } | null = null;

function audioContextCtor(): typeof AudioContext | null {
  if (typeof window === 'undefined') return null;
  const w = window as unknown as {
    AudioContext?: typeof AudioContext;
    webkitAudioContext?: typeof AudioContext;
  };
  return w.AudioContext ?? w.webkitAudioContext ?? null;
}

/**
 * Create or resume the feedback context. Call inside a click or key handler.
 * Returns false when the environment has no Web Audio (tests, old browsers).
 */
export function unlockFeedbackAudio(): boolean {
  const Ctor = audioContextCtor();
  if (!Ctor) return false;
  try {
    if (!context) context = new Ctor();
    if (context.state === 'suspended') void context.resume();
    return true;
  } catch {
    return false;
  }
}

export function setFeedbackMuted(next: boolean): void {
  muted = next;
  if (muted) stopFeedbackCue();
}

export function isFeedbackMuted(): boolean {
  return muted;
}

/** Stop any cue still sounding. Visual state is never affected. */
export function stopFeedbackCue(): void {
  if (!inFlight) return;
  try {
    inFlight.stop();
  } catch {
    // A node that already ended throws; that is not an error worth surfacing.
  }
  inFlight = null;
}

/**
 * Play one cue. Returns false when muted, un-unlocked, or another cue is still
 * sounding ("one cue at a time"). A false return is not an error: the visual
 * feedback always proceeds.
 */
export function playFeedbackCue(kind: CueKind): boolean {
  if (muted) return false;
  const cue = CUES[kind];
  if (!context || context.state !== 'running') return false;
  if (inFlight && context.currentTime * 1000 < inFlight.endsAt) return false;

  const start = context.currentTime;
  const master = context.createGain();
  master.gain.value = MASTER_GAIN;
  master.connect(context.destination);

  const sources: OscillatorNode[] = [];
  for (const note of cue.notes) {
    const at = start + note.at / 1000;
    const osc = context.createOscillator();
    const filter = context.createBiquadFilter();
    const gain = context.createGain();

    osc.type = 'triangle';
    osc.frequency.value = note.frequency;
    filter.type = 'lowpass';
    filter.frequency.value = LOWPASS_HZ;
    gain.gain.setValueAtTime(0.0001, at);
    gain.gain.linearRampToValueAtTime(NOTE_PEAK, at + 0.012);
    gain.gain.exponentialRampToValueAtTime(0.0001, at + NOTE_SECONDS);

    osc.connect(filter);
    filter.connect(gain);
    gain.connect(master);
    osc.start(at);
    osc.stop(at + NOTE_SECONDS + 0.02);
    sources.push(osc);
  }

  const endsAt = start * 1000 + cue.duration;
  inFlight = {
    endsAt,
    stop: () => {
      for (const osc of sources) {
        try {
          osc.stop();
        } catch {
          // Already stopped.
        }
      }
      master.disconnect();
    },
  };
  return true;
}

/** Exposed for tests and for the UI's reduced-motion/no-audio path. */
export function cueNotes(kind: CueKind): CueNote[] {
  return CUES[kind].notes.map((note) => ({ ...note }));
}
