import { describe, expect, it } from 'vitest';
import {
  CUES,
  cueNotes,
  isFeedbackMuted,
  playFeedbackCue,
  setFeedbackMuted,
  stopFeedbackCue,
  unlockFeedbackAudio,
} from '../lib/feedbackAudio';

describe('feedback cues', () => {
  it('uses the registered two-note correct cue', () => {
    expect(CUES.correct.duration).toBe(450);
    expect(CUES.correct.notes.map((n) => Math.round(n.frequency))).toEqual([523, 784]);
    expect(CUES.correct.notes.map((n) => n.at)).toEqual([0, 150]);
  });

  it('uses the registered three-note completion arpeggio', () => {
    expect(CUES.complete.duration).toBe(720);
    expect(CUES.complete.notes.map((n) => Math.round(n.frequency))).toEqual([523, 659, 784]);
    expect(CUES.complete.notes.map((n) => n.at)).toEqual([0, 240, 480]);
  });

  it('returns copies so callers cannot mutate the cue table', () => {
    const notes = cueNotes('correct');
    notes[0].frequency = 1;
    expect(CUES.correct.notes[0].frequency).toBe(523.25);
  });

  it('never throws when Web Audio is absent', () => {
    expect(unlockFeedbackAudio()).toBe(false);
    expect(playFeedbackCue('correct')).toBe(false);
    expect(playFeedbackCue('complete')).toBe(false);
    expect(() => stopFeedbackCue()).not.toThrow();
  });

  it('stays silent while muted and recovers when unmuted', () => {
    setFeedbackMuted(true);
    expect(isFeedbackMuted()).toBe(true);
    expect(playFeedbackCue('correct')).toBe(false);
    setFeedbackMuted(false);
    expect(isFeedbackMuted()).toBe(false);
  });
});
