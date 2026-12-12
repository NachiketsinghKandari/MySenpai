import { useEffect, useState } from 'react';
import {
  isFeedbackMuted,
  playFeedbackCue,
  resumeFeedbackAudio,
  setFeedbackMuted,
  stopFeedbackCue,
} from './feedbackAudio';

/**
 * The chime's two controls, in one place (D7, D13).
 *
 * Cues are gesture-gated: the context is created on a click or key press,
 * never on load, because a context created on load is suspended on iOS and
 * fails silently. A cue awaits the context's resume before playing, so an
 * interruption does not swallow the first chime. The visual state never
 * depends on a cue playing. Toggling sound never creates a context.
 */
export function useFeedbackCues() {
  const [muted, setMuted] = useState(isFeedbackMuted);

  useEffect(() => () => stopFeedbackCue(), []);

  function toggleMuted() {
    const next = !muted;
    setMuted(next);
    setFeedbackMuted(next);
  }

  async function cueCorrect() {
    if (await resumeFeedbackAudio()) playFeedbackCue('correct');
  }

  async function cueComplete() {
    // The fanfare replaces a just-landed correct cue rather than being
    // swallowed by the one-cue-at-a-time guard on the final question.
    stopFeedbackCue();
    if (await resumeFeedbackAudio()) playFeedbackCue('complete');
  }

  return { muted, toggleMuted, cueCorrect, cueComplete };
}
