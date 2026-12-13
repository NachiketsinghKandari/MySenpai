import { useEffect, useState } from 'react';
import { Eye, Layers, RotateCcw } from 'lucide-react';

interface ReviewDeckProps {
  /** 1-based position of the current question in the deck. */
  position: number;
  total: number;
  prompt: string;
  tutorLine: string | null;
  /** The points still owed on this question, from the session progress. */
  missing: string[];
  /** The "N of M points said" line, or null while nothing has been said. */
  pointsSaidLabel: string | null;
  isSpeaking: boolean;
  speakingHint: string;
}

/**
 * The review deck: the question on the front of a stacked card, the points
 * still owed on the back. Flipping is a peek, not an answer - the tutor still
 * grades what the child says, and the voice zone below stays live throughout.
 */
export function ReviewDeck({
  position,
  total,
  prompt,
  tutorLine,
  missing,
  pointsSaidLabel,
  isSpeaking,
  speakingHint,
}: ReviewDeckProps) {
  const [flipped, setFlipped] = useState(false);

  // A new card arrives face up; the peek never survives a question change.
  useEffect(() => {
    setFlipped(false);
  }, [prompt]);

  return (
    <div className="review-deck" data-testid="review-deck">
      <p className="deck-position">
        <Layers size={14} aria-hidden="true" /> Card {position} of {total}
      </p>
      <div className={`deck-card ${flipped ? 'is-flipped' : ''}`}>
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
            data-testid="review-deck-flip-button"
            onClick={() => setFlipped(true)}
          >
            <Eye size={15} aria-hidden="true" /> Peek at the answer
          </button>
        </div>
        <div className="deck-face deck-back" data-testid="review-deck-back">
          <p className="eyebrow">Points still owed</p>
          {missing.length ? (
            <ul className="deck-owed">
              {missing.map((label) => (
                <li key={label}>{label}</li>
              ))}
            </ul>
          ) : (
            <p className="muted">You have said every point of it.</p>
          )}
          <button
            type="button"
            className="button button-secondary button-small"
            onClick={() => setFlipped(false)}
          >
            <RotateCcw size={15} aria-hidden="true" /> Flip back
          </button>
        </div>
      </div>
    </div>
  );
}
