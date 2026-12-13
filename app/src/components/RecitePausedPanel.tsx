import { Pause, Play, Power } from 'lucide-react';
import type { RecitationCopy } from '../lib/recitationCopy';

/**
 * Shown in place of the mic dock while the session is paused (D26): the
 * question stays on screen above it, nothing is captured or graded, and
 * resuming is the one gold action.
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
      <span className="recite-paused-icon" aria-hidden="true">
        <Pause size={22} />
      </span>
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
