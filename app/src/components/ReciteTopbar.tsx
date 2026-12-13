import { ArrowLeft, Headphones, Pause, Play, Power, Volume2, VolumeX } from 'lucide-react';
import { Link } from '../lib/router';
import type { RecitationCopy } from '../lib/recitationCopy';

/**
 * The recitation's focus bar (D21).
 *
 * No logo and no wordmark while the child is reciting: the page's job is one
 * question, and the bar only carries the way out, the language, and the chime
 * toggle. The sound control is 44x44 per D7 and mutes the
 * cue, never the tutor. The brick button pauses or resumes the whole
 * session (D26); ending stays its own quiet control beside it.
 */
export function ReciteTopbar({
  chapterTitle,
  chapterMeta,
  language,
  muted,
  paused,
  copy,
  onToggleSound,
  onTogglePause,
  onEnd,
}: {
  chapterTitle: string;
  chapterMeta: string;
  language: string;
  muted: boolean;
  paused: boolean;
  copy: RecitationCopy;
  onToggleSound: () => void;
  onTogglePause: () => void;
  onEnd: () => void;
}) {
  return (
    <header className="exam-topbar recite-topbar">
      <div className="exam-title">
        <span>{chapterMeta}</span>
        <strong>{chapterTitle}</strong>
      </div>

      <div className="exam-top-actions">
        <Link to="/" className="recite-home-link" aria-label={copy.completeBackHome}>
          <ArrowLeft size={18} aria-hidden="true" />
        </Link>
        <span className="soft-note">
          <Headphones size={14} aria-hidden="true" /> {language}
        </span>
        <button
          type="button"
          className="recite-sound-toggle"
          aria-pressed={!muted}
          aria-label={muted ? copy.unmuteSound : copy.muteSound}
          onClick={onToggleSound}
        >
          {muted ? <VolumeX size={18} aria-hidden="true" /> : <Volume2 size={18} aria-hidden="true" />}
        </button>
        <button
          type="button"
          className="recite-pause-toggle"
          aria-pressed={paused}
          aria-label={paused ? copy.resumeSession : copy.pauseSession}
          onClick={onTogglePause}
        >
          {paused ? (
            <Play size={18} aria-hidden="true" />
          ) : (
            <Pause size={18} aria-hidden="true" />
          )}
        </button>
        <button type="button" className="button button-quiet button-small" onClick={onEnd}>
          <Power size={15} aria-hidden="true" /> {copy.endSession}
        </button>
      </div>
    </header>
  );
}
