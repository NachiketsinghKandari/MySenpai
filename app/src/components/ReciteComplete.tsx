import { useEffect, useRef } from 'react';
import { ArrowRight } from 'lucide-react';
import { Link } from '../lib/router';
import type { RecitationCopy } from '../lib/recitationCopy';
import type { RecitationSummary } from '../lib/api';

/**
 * The held completion card (D13, D22).
 *
 * It replaces the question shell rather than sitting on top of it: no rail, no
 * mic, no second gold. The child leaves through the one primary, so the last
 * frame of the session is read at their pace instead of flashing past in 700ms.
 * Focus moves to the heading when the card replaces the recitation shell, so
 * the completion is announced instead of dropping focus to the body.
 */
const COUNT_WORDS = [
  '', 'One', 'Two', 'Three', 'Four', 'Five', 'Six', 'Seven', 'Eight', 'Nine', 'Ten',
];

function joinSubjectNames(names: string[]): string {
  if (names.length <= 1) return names[0] ?? '';
  if (names.length === 2) return `${names[0]} and ${names[1]}`;
  return `${names.slice(0, -1).join(', ')} and ${names[names.length - 1]}`;
}

export function ReciteComplete({
  summary,
  chapterTitle = '',
  chapterMeta = '',
  sessionId,
  copy,
  variant = 'chapter',
}: {
  summary: RecitationSummary;
  chapterTitle?: string;
  chapterMeta?: string;
  sessionId?: string;
  copy: RecitationCopy;
  /** SR3 review card: review labels over the same held-card shape. */
  variant?: 'chapter' | 'review';
}) {
  const answered = summary.completed_questions;
  const count = summary.total_questions;
  const remaining = Math.max(0, count - answered);
  const isReview = variant === 'review';
  const headingRef = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    headingRef.current?.focus();
  }, []);

  const kicker = isReview
    ? remaining === 0
      ? 'Review complete'
      : copy.completePartialKicker
    : remaining === 0
      ? copy.completeKicker
      : copy.completePartialKicker;
  const headline = isReview && remaining === 0
    ? `${COUNT_WORDS[count] ?? count} ${count === 1 ? 'question' : 'questions'}. Said out loud.`
    : remaining === 0
      ? copy.completeAllLine
      : copy.completePartialLine(answered, count);
  const subjects = joinSubjectNames(summary.subject_names ?? []);
  const wordsSaid = summary.words_said ?? null;

  return (
    <div className="recite-live-page recite-complete-page">
      <main className="recite-complete-card">
        <p className="ink-kicker">{kicker}</p>
        <h1 className="ink-page-title" ref={headingRef} tabIndex={-1}>
          {headline}
        </h1>
        {isReview ? (
          <>
            <p className="ink-meta">
              Spaced review{subjects ? ` · ${subjects}` : ''}
            </p>
            {wordsSaid !== null && (
              <p className="recite-complete-words">
                {answered} of {count} answered · {wordsSaid} words said
              </p>
            )}
          </>
        ) : (
          <p className="ink-meta">{chapterTitle} · {chapterMeta}</p>
        )}

        <dl className="recite-complete-stats">
          <div>
            <dt>{copy.completeStatComplete}</dt>
            <dd>{answered} of {count}</dd>
          </div>
          <div>
            <dt>{copy.completeStatRemaining}</dt>
            <dd>{remaining}</dd>
          </div>
        </dl>

        <div className="recite-complete-actions">
          {sessionId && (
            <Link to={`/report/session/${sessionId}`} className="ink-primary">
              {copy.completeSeeSummary}
              <ArrowRight size={17} aria-hidden="true" />
            </Link>
          )}
          <Link to="/home" className="ink-quiet">{copy.completeBackHome}</Link>
        </div>
      </main>
    </div>
  );
}
