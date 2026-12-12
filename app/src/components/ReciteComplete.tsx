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
export function ReciteComplete({
  summary,
  chapterTitle,
  chapterMeta,
  sessionId,
  copy,
}: {
  summary: RecitationSummary;
  chapterTitle: string;
  chapterMeta: string;
  sessionId?: string;
  copy: RecitationCopy;
}) {
  const answered = summary.completed_questions;
  const count = summary.total_questions;
  const remaining = Math.max(0, count - answered);
  const headingRef = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    headingRef.current?.focus();
  }, []);

  return (
    <div className="recite-live-page recite-complete-page">
      <main className="recite-complete-card">
        <p className="ink-kicker">
          {remaining === 0 ? copy.completeKicker : copy.completePartialKicker}
        </p>
        <h1 className="ink-page-title" ref={headingRef} tabIndex={-1}>
          {remaining === 0 ? copy.completeAllLine : copy.completePartialLine(answered, count)}
        </h1>
        <p className="ink-meta">{chapterTitle} · {chapterMeta}</p>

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
          <Link to="/" className="ink-quiet">{copy.completeBackHome}</Link>
        </div>
      </main>
    </div>
  );
}
