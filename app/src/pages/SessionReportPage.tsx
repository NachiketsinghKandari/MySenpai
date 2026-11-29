import { useEffect, useState } from 'react';
import {
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  CircleHelp,
  Clock3,
  Mic,
  Sparkles,
  Sprout,
  Target,
} from 'lucide-react';
import { Link } from '../lib/router';
import { sessionRequest, type ApiSession } from '../lib/api';
import { TUTOR_NAME } from '../lib/tutor';

function friendlyDate(iso?: string | null): string {
  if (!iso) return '';
  return new Intl.DateTimeFormat('en-IN', {
    day: 'numeric',
    month: 'short',
    hour: 'numeric',
    minute: '2-digit',
  }).format(new Date(iso));
}

export function SessionReportPage({ sessionId }: { sessionId: string }) {
  const [session, setSession] = useState<ApiSession | null>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    let cancelled = false;
    sessionRequest(sessionId)
      .then((result) => {
        if (!cancelled) setSession(result);
      })
      .catch((err) => {
        if (!cancelled) setError(err instanceof Error ? err.message : 'Could not open the summary.');
      });
    return () => {
      cancelled = true;
    };
  }, [sessionId]);

  if (error) {
    return (
      <section className="page narrow-page centered-empty">
        <span className="empty-illustration">🌱</span>
        <h1>We could not open that summary</h1>
        <p className="muted">{error}</p>
        <Link to="/" className="button button-primary">
          Back home
        </Link>
      </section>
    );
  }

  if (!session) {
    return (
      <div className="page summary-page summary-loading">
        <div className="skeleton skeleton-title" />
        <div className="skeleton skeleton-line" />
        <div className="skeleton skeleton-card" />
      </div>
    );
  }

  const summary = session.summary;
  if (!summary) {
    return (
      <section className="page narrow-page centered-empty">
        <span className="empty-illustration">🎙️</span>
        <h1>This recitation is still open</h1>
        <p className="muted">
          Finish the conversation with {TUTOR_NAME} and the summary will appear here.
        </p>
        <Link to={`/recite/${session.chapter.id}?session=${session.session_id}`} className="button button-primary">
          Continue reciting <ArrowRight size={17} />
        </Link>
        <Link to="/" className="text-link">
          <ArrowLeft size={15} /> Back home
        </Link>
      </section>
    );
  }

  return (
    <div className="page summary-page">
      <Link to="/" className="back-link">
        <ArrowLeft size={17} /> Back home
      </Link>

      <section className="summary-hero">
        <div className="summary-hero-copy">
          <p className="eyebrow">
            <Sparkles size={15} /> Recitation summary · {friendlyDate(session.completed_at)}
          </p>
          <h1>
            {summary.completed_questions > 0 ? (
              <>
                You made the chapter <span className="highlighter">yours.</span>
              </>
            ) : (
              <>
                You made a <span className="highlighter">start.</span>
              </>
            )}
          </h1>
          <p className="page-lead">{summary.headline} Here is what landed and what to try next.</p>
          <div className="summary-meta">
            <span>
              <CheckCircle2 size={16} /> {summary.completed_questions} of {summary.total_questions} questions answered
            </span>
            <span>
              <Clock3 size={16} /> {session.xp_earned} XP
            </span>
            <span>
              <Mic size={16} /> {session.chapter.title}
            </span>
          </div>
        </div>
        <div
          className="summary-badge"
          aria-label={`${summary.completed_questions} of ${summary.total_questions} questions answered`}
        >
          <span className="summary-badge-ring" aria-hidden="true" />
          <span className="summary-badge-emoji" aria-hidden="true">{session.chapter.emoji}</span>
          <span className="summary-badge-score">
            <strong>{summary.completed_questions}</strong>
            <span>of {summary.total_questions}</span>
          </span>
          <small>questions answered</small>
        </div>
      </section>

      <section className="summary-next-card">
        <div className="summary-next-icon">
          <Target size={24} />
        </div>
        <div>
          <p className="eyebrow">Your one next step</p>
          <h2>{summary.next_step}</h2>
          <p className="muted">
            Do not try to fix everything in one go. One answer, said out loud, is enough for today.
          </p>
        </div>
        <Link to={`/recite/${session.chapter.id}`} className="button button-primary">
          Practise this next <ArrowRight size={17} />
        </Link>
      </section>

      <div className="summary-grid">
        <section className="summary-card">
          <div className="summary-card-head">
            <span className="summary-icon tone-teal">
              <CheckCircle2 size={20} />
            </span>
            <div>
              <p className="eyebrow">What landed</p>
              <h2>{summary.strengths.length} point{summary.strengths.length === 1 ? '' : 's'} in your own words</h2>
            </div>
          </div>
          {summary.strengths.length ? (
            <div className="summary-chips">
              {summary.strengths.map((item) => (
                <span key={item} className="summary-chip is-landed">
                  <CheckCircle2 size={14} /> {item}
                </span>
              ))}
            </div>
          ) : (
            <p className="muted">You started the conversation. That is the first real step.</p>
          )}
        </section>

        <section className="summary-card">
          <div className="summary-card-head">
            <span className="summary-icon tone-amber">
              <Sprout size={20} />
            </span>
            <div>
              <p className="eyebrow">To grow next</p>
              <h2>{summary.grow.length ? 'One gentle focus' : 'Keep the momentum'}</h2>
            </div>
          </div>
          {summary.grow.length ? (
            <div className="summary-chips">
              {summary.grow.slice(0, 6).map((item) => (
                <span key={item} className="summary-chip">
                  {item}
                </span>
              ))}
            </div>
          ) : (
            <p className="muted">Try a full retell without hints. That is how the points become yours.</p>
          )}
        </section>
      </div>

      <section className="summary-question-list">
        <div className="summary-section-head">
          <div>
            <p className="eyebrow">Question by question</p>
            <h2>What you explained</h2>
          </div>
          <span className="soft-note">No marks. Just the answers.</span>
        </div>
        {summary.questions.map((question, index) => (
          <article key={question.question_id} className={`summary-question ${question.complete ? 'is-complete' : ''}`}>
            <span className="summary-question-number">{question.complete ? <CheckCircle2 size={18} /> : index + 1}</span>
            <div className="summary-question-body">
              <h3>{question.prompt}</h3>
              <div className="summary-question-grid">
                <div>
                  <p className="eyebrow">Landed</p>
                  {question.landed.length ? (
                    <div className="summary-chips">
                      {question.landed.map((item) => (
                        <span key={item} className="summary-chip is-landed">
                          {item}
                        </span>
                      ))}
                    </div>
                  ) : (
                    <p className="muted small-copy">Nothing yet. That is okay.</p>
                  )}
                </div>
                <div>
                  <p className="eyebrow">Next time</p>
                  {question.missing.length ? (
                    <div className="summary-chips">
                      {question.missing.map((item) => (
                        <span key={item} className="summary-chip">
                          {item}
                        </span>
                      ))}
                    </div>
                  ) : (
                    <p className="muted small-copy">You covered this question.</p>
                  )}
                </div>
              </div>
              {question.follow_up && (
                <p className="summary-followup">
                  <CircleHelp size={15} /> Try this follow-up next time: {question.follow_up}
                </p>
              )}
            </div>
          </article>
        ))}
      </section>

      <div className="summary-actions">
        <Link to={`/recite/${session.chapter.id}`} className="button button-primary button-large">
          <Mic size={19} /> Recite it again <ArrowRight size={18} />
        </Link>
        <Link to="/" className="button button-secondary button-large">
          Back to home
        </Link>
      </div>
    </div>
  );
}
