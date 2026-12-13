import { Eye, Layers } from 'lucide-react';

interface ReviewDeckProps {
  /** 1-based position of the current question in the deck. */
  position: number;
  total: number;
  prompt: string;
  tutorLine: string | null;
  /** The "N of M points said" line, or null while nothing has been said. */
  pointsSaidLabel: string | null;
  isSpeaking: boolean;
  speakingHint: string;
  /** Peek: the same honest help turn as saying "flip" - the tutor shows
   * the answer and the ledger marks the turn. */
  onPeek: () => void;
}

/**
 * The review deck: the question on a stacked card. The flip lives on the
 * tutor's side - tap or say "flip" and she shows the answer (assisted, so
 * the schedule stays honest); say "next" to move on. The voice zone below
 * stays live throughout.
 */
export function ReviewDeck({
  position,
  total,
  prompt,
  tutorLine,
  pointsSaidLabel,
  isSpeaking,
  speakingHint,
  onPeek,
}: ReviewDeckProps) {
  // Cards before the current one are said: the tutor only advances after a
  // question settles, so the position alone marks the filled dots.
  const said = Math.max(0, position - 1);
  return (
    <div className="review-deck" data-testid="review-deck">
      <p className="deck-position">
        <Layers size={14} aria-hidden="true" /> Card {position} of {total}
        <span
          className="deck-dots"
          data-testid="review-deck-dots"
          aria-label={`${said} of ${total} cards said`}
        >
          {Array.from({ length: total }, (_, index) => (
            <span
              key={index}
              className={`deck-dot ${index < said ? 'is-said' : ''} ${
                index === position - 1 ? 'is-current' : ''
              }`}
            />
          ))}
        </span>
      </p>
      <div className="deck-card">
        <div className="deck-face deck-front">
          <h1 className="exam-question-text">{prompt}</h1>
          {tutorLine && tutorLine.trim() !== prompt.trim() && (
            <p className="recite-tutor-line" aria-live="polite">{tutorLine}</p>
          )}
          {pointsSaidLabel && <p className="recite-points-count">{pointsSaidLabel}</p>}
          {isSpeaking && <p className="speaking-hint">{speakingHint}</p>}
          <button
            type="button"
            className="button button-secondary button-small"
            data-testid="review-deck-peek-button"
            onClick={onPeek}
          >
            <Eye size={15} aria-hidden="true" /> Show me the answer
          </button>
          <p className="deck-hint" data-testid="review-deck-hint">
            Say &ldquo;flip&rdquo; and the card turns over. Say &ldquo;next&rdquo; to move on.
          </p>
        </div>
      </div>
    </div>
  );
}
