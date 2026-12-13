import { ArrowLeft, Headphones, Power, Volume2, VolumeX } from 'lucide-react';
import type { RecitationCopy } from '../lib/recitationCopy';

/**
 * The recitation's focus bar (D21).
 *
 * No logo and no wordmark while the child is reciting: the page's job is one
 * question, and the bar only carries the way out, the language, and the chime
 * toggle. The sound control is 44x44 per D7 and mutes the
 * cue, never the tutor. The one red control on the bar is End session
 * (D27): brick fill, Power icon, still opening the leave sheet.
 * Pause/play lives in the dock, not here. The arrow opens the same leave
 * sheet as End session — no exit from this bar bypasses it or abandons
 * the session unended.
 */
export function ReciteTopbar({
  chapterTitle,
  chapterMeta,
  language,
  muted,
  copy,
  onToggleSound,
  onEnd,
}: {
  chapterTitle: string;
  chapterMeta: string;
  language: string;
  muted: boolean;
  copy: RecitationCopy;
  onToggleSound: () => void;
  onEnd: () => void;
}) {
  return (
    <header className="exam-topbar recite-topbar">
      <div className="exam-title">
        <span>{chapterMeta}</span>
        <strong>{chapterTitle}</strong>
      </div>

      <div className="exam-top-actions">
        <button
          type="button"
          className="recite-home-link"
          aria-label={copy.endSession}
          onClick={onEnd}
        >
          <ArrowLeft size={18} aria-hidden="true" />
        </button>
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
          className="button button-quiet button-small recite-end-toggle"
          onClick={onEnd}
        >
          <Power size={15} aria-hidden="true" /> {copy.endSession}
        </button>
      </div>
    </header>
  );
}
