import { useState } from 'react';
import {
  isFeedbackMuted,
  playFeedbackCue,
  setFeedbackMuted,
  stopFeedbackCue,
  unlockFeedbackAudio,
} from './feedbackAudio';

/**
 * The chime's two controls, in one place (D7, D13).
 *
 * Cues are gesture-gated: unlocking happens on a click or key press, never on
 * load, because a context created on load is suspended on iOS and fails
 * silently. The visual state never depends on a cue playing.
 */
export function useFeedbackCues() {
  const [muted, setMuted] = useState(isFeedbackMuted);

  function toggleMuted() {
    const next = !muted;
    setMuted(next);
    setFeedbackMuted(next);
    if (next) stopFeedbackCue();
    else unlockFeedbackAudio();
  }

  function cueCorrect() {
    unlockFeedbackAudio();
    playFeedbackCue('correct');
  }

  function cueComplete() {
    unlockFeedbackAudio();
    playFeedbackCue('complete');
  }

  return { muted, toggleMuted, cueCorrect, cueComplete };
}
