import { Play, Power } from 'lucide-react';
import type { RecitationCopy } from '../lib/recitationCopy';

/**
 * Shown in place of the mic dock while the session is paused: the question
 * stays on screen above it, nothing is captured or graded, and resuming is
 * the one gold action. The square in the dock slot is the same play toggle
 * the dock carries unpaused — a real button, never a pause glyph.
 */
export function RecitePausedPanel({
  copy,
  onResume,
  onEnd,
}: {
  copy: RecitationCopy;
  onResume: () => void;
  onEnd: () => void;
}) {
  return (
    <div className="recite-paused-panel" role="status">
      <button
        type="button"
        className="recite-paused-icon"
        onClick={onResume}
        aria-label={copy.resumeSession}
      >
        <Play size={22} aria-hidden="true" />
      </button>
      <h2>{copy.sessionPausedTitle}</h2>
      <p>{copy.sessionPausedBody}</p>
      <button type="button" className="button button-primary" onClick={onResume}>
        <Play size={16} aria-hidden="true" /> {copy.resumeSession}
      </button>
      <button type="button" className="button button-quiet button-small" onClick={onEnd}>
        <Power size={15} aria-hidden="true" /> {copy.endSession}
      </button>
    </div>
  );
}
