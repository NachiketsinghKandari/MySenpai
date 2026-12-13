import { messageOf } from '../lib/errors';
import { useEffect, useState } from 'react';
import { ArrowRight, BookOpen, Star } from 'lucide-react';
import { Link } from '../lib/router';
import { useAuth } from '../lib/auth';
import { HOME_CACHE_KEY, homeRequest, readCached, type ApiHome } from '../lib/api';
import { languageLabel } from '../lib/languages';
import { TUTOR_NAME } from '../lib/tutor';
import { usePerfReady } from '../lib/usePerfReady';
import { useUiCopy } from '../lib/useUiCopy';
import { formatDateIST, hourIST } from '../lib/time';
import { InkRail, type InkRailItem } from '../components/InkRail';
import { plural } from '../lib/plural';
import { InkWeekStrip } from '../components/InkWeekStrip';

function greetingForHour(hour: number): string {
  if (hour < 12) return 'Good morning';
  if (hour < 17) return 'Good afternoon';
  return 'Good evening';
}

function longDateIST(): string {
  return new Intl.DateTimeFormat('en-IN', {
    timeZone: 'Asia/Kolkata',
    weekday: 'long',
    day: 'numeric',
    month: 'long',
  }).format(new Date());
}

function railFor(total: number, completed: number, current: number): InkRailItem[] {
  return Array.from({ length: total }, (_, index) => {
    const number = index + 1;
    return {
      number,
      state:
        index < completed
          ? 'complete'
          : number === current
            ? 'current'
            : 'unasked',
    };
  });
}

function XpLine({ xp, recentCount }: { xp: number; recentCount: number }) {
  const note =
    recentCount > 0
      ? `${recentCount} finished ${plural(recentCount, 'recitation')}`
      : xp > 0
        ? 'Points from earlier practice'
        : 'Your first recitation earns XP';
  return (
    <p className="ink-xp-line">
      <Star size={16} aria-hidden="true" />
      <span>
        <strong>{xp} XP</strong>
        <span className="ink-meta">{note}</span>
      </span>
    </p>
  );
}

export function StudentHomePage() {
  const { user } = useAuth();
  const uiCopy = useUiCopy();
  const [data, setData] = useState<ApiHome | null>(() => readCached<ApiHome>(HOME_CACHE_KEY));
  const [error, setError] = useState('');

  useEffect(() => {
    let cancelled = false;
    homeRequest()
      .then((result) => {
        if (!cancelled) setData(result);
      })
      .catch((err) => {
        if (!cancelled) setError(messageOf(err, 'Could not load your space.'));
      });
    return () => {
      cancelled = true;
    };
  }, []);
  usePerfReady('home', Boolean(data || error));

  if (error) {
    return (
      <div className="ink-page">
        <article className="ink-card ink-focus-card">
          <h1 className="ink-page-title">We could not open your space</h1>
          <p className="ink-meta">{error}</p>
          <button type="button" className="ink-primary" onClick={() => window.location.reload()}>
            Try again
          </button>
        </article>
      </div>
    );
  }

  if (!data || !user) {
    return (
      <div className="ink-page" aria-busy="true">
        <div className="skeleton skeleton-title" />
        <div className="skeleton skeleton-line" />
        <div className="skeleton skeleton-card" />
      </div>
    );
  }

  const firstName = user.name.split(' ')[0] || user.name;
  const focus = data.focus;
  const recent = data.recent_sessions[0];

  if (!focus) {
    const hasClass = data.classrooms.length > 0;
    return (
      <div className="ink-page">
        <header className="ink-home-head">
          <div>
            <h1>
              {greetingForHour(hourIST())}, {firstName}.
            </h1>
            <p className="ink-date">{longDateIST()}</p>
          </div>
        </header>
        <div className="ink-home-grid">
          <div className="ink-main-column">
            <article className="ink-card ink-focus-card">
              <h2>{hasClass ? 'No chapter assigned yet.' : 'Join your class'}</h2>
              <p className="ink-meta">
                {hasClass
                  ? 'Upload your question answers and practise them now. Your teacher can see what you upload.'
                  : 'Your teacher will give you a class code or a link.'}
              </p>
              {hasClass ? (
                <>
                  <Link to="/upload" className="ink-primary">
                    Upload your question answers <ArrowRight size={17} aria-hidden="true" />
                  </Link>
                  <Link to="/join" className="ink-link">
                    Join a class
                  </Link>
                </>
              ) : (
                <>
                  <Link to="/join" className="ink-primary">
                    Join a class <ArrowRight size={17} aria-hidden="true" />
                  </Link>
                  <Link to="/upload" className="ink-link">
                    Upload your question answers
                  </Link>
                </>
              )}
            </article>
            <Link to="/review" className="ink-quiet">
              Spaced review
            </Link>
          </div>
          <aside className="ink-side-column">
            <article className="ink-card ink-week-card">
              <InkWeekStrip thisWeekDays={user.this_week_days ?? 0} streakWeeks={user.streak_weeks ?? 0} />
              <XpLine xp={user.xp ?? 0} recentCount={data.recent_sessions.length} />
            </article>
          </aside>
        </div>
      </div>
    );
  }

  const { chapter, subject, assignment, active_session_id: activeSessionId } = focus;
  const total = Math.max(chapter.question_count, 1);
  const focusSession =
    (activeSessionId
      ? data.recent_sessions.find((session) => session.session_id === activeSessionId)
      : undefined) ??
    data.recent_sessions.find((session) => session.chapter?.id === chapter.id) ??
    null;
  // Exact position comes from the payload's current_question_index (one int
  // already stored on the session row). The summary count is the fallback
  // for a completed recent session, which has no open position.
  const completed = Math.min(focusSession?.summary?.completed_questions ?? 0, total);
  const openIndex =
    focusSession?.status === 'active' ? focusSession.current_question_index : undefined;
  const current =
    openIndex != null && completed < total
      ? Math.min(openIndex + 1, total)
      : completed >= total || !focusSession?.summary
        ? 0
        : completed + 1;
  const startHref = `/recite/${chapter.id}${activeSessionId ? `?session=${activeSessionId}` : ''}`;
  const actionLabel =
    completed >= total
      ? 'Practise again'
      : activeSessionId
        ? current > 0
          ? `Continue: Question ${current} of ${total}`
          : 'Continue'
        : `Start: Question 1 of ${total}`;
  const assignmentRoom = assignment
    ? data.classrooms.find((room) => room.id === assignment.classroom_id)
    : undefined;
  const dueLabel = assignment?.due_at
    ? `Due ${formatDateIST(assignment.due_at)}`
    : assignmentRoom
      ? `From ${assignmentRoom.teacher_name}`
      : '';
  const otherChapters = data.chapters.filter((item) => item.chapter.id !== chapter.id);

  return (
    <div className="ink-page">
      <header className="ink-home-head">
        <div>
          <h1>
            {greetingForHour(hourIST())}, {firstName}.
          </h1>
          <p className="ink-date">{longDateIST()}</p>
        </div>
      </header>

      <div className="ink-home-grid">
        <div className="ink-main-column">
          <article className="ink-card ink-focus-card">
            <p className="ink-kicker">
              {chapter.class_level} {subject.name}
              {dueLabel ? ` · ${dueLabel}` : ''}
            </p>
            <h2>{chapter.title}</h2>
            <p className="ink-meta">
              {chapter.question_count} question{chapter.question_count === 1 ? '' : 's'}
            </p>
            <InkRail items={railFor(total, completed, current)} label="Chapter progress" />
            <p className="ink-progress-line">
              {completed} of {total} answered
            </p>
            <Link to={startHref} className="ink-primary">
              {actionLabel} <ArrowRight size={17} aria-hidden="true" />
            </Link>
            <Link to={`/learn/${chapter.id}`} className="ink-link">
              Read the answers first
            </Link>
          </article>

          <section className="ink-section">
            <div className="ink-section-head">
              <h2>Other chapters</h2>
              <Link to="/upload" className="ink-link">
                Add your own questions
              </Link>
            </div>
            {otherChapters.length > 0 ? (
              <ul className="ink-chapter-list">
                {otherChapters.map((item) => {
                  const href = `/recite/${item.chapter.id}${
                    item.active_session_id ? `?session=${item.active_session_id}` : ''
                  }`;
                  return (
                    <li className="ink-chapter-row" key={item.chapter.id}>
                      <div>
                        <p className="ink-meta">
                          {item.subject.name} · {item.chapter.class_level}
                        </p>
                        <h3>{item.chapter.title}</h3>
                        <p>
                          {item.chapter.question_count} question
                          {item.chapter.question_count === 1 ? '' : 's'}
                        </p>
                      </div>
                      <div className="ink-chapter-actions">
                        <Link
                          to={`/learn/${item.chapter.id}`}
                          className="ink-link"
                          aria-label={`Read the questions and answers for ${item.chapter.title}`}
                        >
                          Read answers
                        </Link>
                        <Link to={href} className="ink-quiet">
                          {item.active_session_id ? 'Continue' : 'Start'}
                        </Link>
                      </div>
                    </li>
                  );
                })}
              </ul>
            ) : (
              <p className="ink-meta">No other chapters yet.</p>
            )}
          </section>
        </div>

        <aside className="ink-side-column">
          <article className="ink-card ink-week-card">
            <InkWeekStrip thisWeekDays={user.this_week_days ?? 0} streakWeeks={user.streak_weeks ?? 0} />
            <XpLine xp={user.xp ?? 0} recentCount={data.recent_sessions.length} />
          </article>

          {recent ? (
            <Link to={`/report/session/${recent.session_id}`} className="ink-row">
              <span className="ink-row-copy">
                <strong>Recent recitation</strong>
                <span>
                  {recent.chapter?.title ?? (recent.kind === 'review' ? 'Spaced review' : '')} ·{' '}
                  {recent.summary?.completed_questions ?? 0} of{' '}
                  {recent.summary?.total_questions ?? recent.chapter?.question_count ?? 0}
                </span>
              </span>
              <ArrowRight size={17} aria-hidden="true" />
            </Link>
          ) : (
            <div className="ink-row">
              <span className="ink-row-copy">
                <strong>No recitation yet</strong>
                <span>Your first summary will land here.</span>
              </span>
              <BookOpen size={17} aria-hidden="true" />
            </div>
          )}
          <Link to="/review" className="ink-quiet">
            Spaced review
          </Link>
          <Link to="/join" className="ink-link">
            Join another class
          </Link>
        </aside>
      </div>
    </div>
  );
}
