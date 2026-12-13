import { messageOf } from '../lib/errors';
import { useEffect, useState } from 'react';
import {
  ArrowRight,
  BookOpen,
  CalendarDays,
  CheckCircle2,
  Clock3,
  Flame,
  Mic,
  Star,
  Sprout,
} from 'lucide-react';
import { Link } from '../lib/router';
import { useAuth } from '../lib/auth';
import { HOME_CACHE_KEY, homeRequest, readCached, type ApiHome } from '../lib/api';
import { languageLabel } from '../lib/languages';
import { TUTOR_NAME } from '../lib/tutor';
import { usePerfReady } from '../lib/usePerfReady';
import { useUiCopy } from '../lib/useUiCopy';
import { formatDateIST, hourIST } from '../lib/time';
import { plural } from '../lib/plural';
import { TaraAvatar } from '../components/TaraAvatar';

function greetingForHour(hour: number): string {
  if (hour < 12) return 'Good morning';
  if (hour < 17) return 'Good afternoon';
  return 'Good evening';
}

function friendlyDate(iso?: string | null): string {
  return formatDateIST(iso);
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
      <section className="page narrow-page centered-empty">
        <span className="empty-illustration" aria-hidden="true">
          <Sprout size={38} />
        </span>
        <h1>We could not open your space</h1>
        <p className="muted">{error}</p>
        <button type="button" className="button button-primary" onClick={() => window.location.reload()}>
          Try again
        </button>
      </section>
    );
  }

  if (!data || !user) {
    return (
      <div className="page home-page home-loading" aria-busy="true">
        <div className="skeleton skeleton-title" />
        <div className="skeleton skeleton-line" />
        <div className="skeleton-row">
          <div className="skeleton skeleton-card" />
          <div className="skeleton skeleton-card" />
          <div className="skeleton skeleton-card" />
        </div>
      </div>
    );
  }

  const focus = data.focus;
  if (!focus) {
    if (data.classrooms.length === 0) {
      return (
        <section className="page narrow-page centered-empty">
          <span className="empty-illustration" aria-hidden="true">
            <BookOpen size={38} />
          </span>
          <h1>Join your class</h1>
          <p className="muted">
            Your teacher will give you a class code or a link.
          </p>
          <div className="hero-actions">
            <Link to="/join" className="button button-primary button-large">
              Join a class
              <ArrowRight size={18} />
            </Link>
            <Link to="/upload" className="text-link">
              Add your own chapter
            </Link>
          </div>
        </section>
      );
    }
    return (
      <section className="page narrow-page centered-empty">
        <span className="empty-illustration" aria-hidden="true">
          <BookOpen size={38} />
        </span>
        <h1>Your chapters are being prepared</h1>
        <p className="muted">
          {data.classrooms.map((room) => room.name).join(', ')} has no chapter
          ready yet.
        </p>
        <div className="hero-actions">
          <button
            type="button"
            className="button button-primary"
            onClick={() => window.location.reload()}
          >
            Check again
          </button>
          <Link to="/upload" className="text-link">
            Add your own chapter
          </Link>
        </div>
      </section>
    );
  }

  const { chapter, subject, assignment, active_session_id: activeSessionId } = focus;
  const startHref = `/recite/${chapter.id}${activeSessionId ? `?session=${activeSessionId}` : ''}`;
  const trackLabel = user.primary_language
    ? languageLabel(user.primary_language)
    : null;
  const recent = data.recent_sessions[0];
  const recentComplete = recent?.summary?.completed_questions ?? 0;
  const recentTotal = recent?.summary?.total_questions ?? chapter.question_count;
  const assignmentRoom = assignment
    ? data.classrooms.find((room) => room.id === assignment.classroom_id)
    : undefined;

  return (
    <div className="page home-page">
      <section className="home-hero">
        <div className="hero-copy">
          <p className="eyebrow">
            <span className="eyebrow-dot" /> {greetingForHour(hourIST())}, {user.name}
          </p>
          <h1>
            Let&apos;s think <span className="highlighter">out loud.</span>
          </h1>
          <p className="hero-lead">
            One question at a time. Say what you remember, and I&apos;ll help with the rest.
          </p>
          <div className="hero-actions">
            <Link to={`/learn/${chapter.id}`} className="text-link">
              Read the answers first
            </Link>
          </div>
          <div className="hero-proof">
            <span>
              <CheckCircle2 size={16} /> Speak or type
            </span>
            {trackLabel && (
              <span>
                <CheckCircle2 size={16} /> Labels in {trackLabel}
              </span>
            )}
            <span>
              <CheckCircle2 size={16} /> No timer pressure
            </span>
          </div>
        </div>

        <div className="hero-illustration" aria-label={`${TUTOR_NAME}, your recitation tutor`}>
          <div className="tara-stage">
            <TaraAvatar size="large" />
            <div className="tara-bubble">
              <span className="bubble-speaker">{TUTOR_NAME}</span>
              <p>“There is no rush. Say what you remember, and we&apos;ll build from there.”</p>
              <div className="waveform" aria-hidden="true">
                <i />
                <i />
                <i />
                <i />
                <i />
              </div>
            </div>
          </div>
        </div>
      </section>

      <section className="stats-strip" aria-label="Your progress">
        <div className="stat-card">
          {data.user.streak_weeks > 0 && (
            <span className="stat-icon stat-flame">
              <Flame size={22} />
            </span>
          )}
          <div>
            <strong>
              {data.user.streak_weeks > 0
                ? `${data.user.streak_weeks} ${plural(data.user.streak_weeks, 'week')} in a row`
                : 'No weeks yet'}
            </strong>
            <p>
              This week: {data.user.this_week_days}{' '}
              {plural(data.user.this_week_days, 'day')}
            </p>
          </div>
        </div>
        <div className="stat-card">
          <span className="stat-icon stat-teal">
            <Star size={22} />
          </span>
          <div>
            <strong>{data.user.xp} XP</strong>
            <p>
              {data.recent_sessions.length
                ? `${data.recent_sessions.length} finished ${plural(data.recent_sessions.length, 'recitation')}`
                : data.user.xp > 0
                  ? 'Points from earlier practice'
                  : 'Your first recitation earns XP'}
            </p>
          </div>
        </div>
        <div className="stat-card stat-wide">
          <span className="stat-icon stat-sage">
            <Sprout size={22} />
          </span>
          <div>
            <strong>
              {data.classrooms.length
                ? data.classrooms.map((room) => room.name).join(' · ')
                : 'No class yet'}
            </strong>
            <p>
              {data.classrooms.length
                ? data.classrooms.map((room) => room.teacher_name).join(' · ')
                : 'Your teacher will give you a code or a link.'}
            </p>
            <Link to="/join" className="text-link">
              {data.classrooms.length ? 'Join another class' : 'Join a class'}
            </Link>
          </div>
        </div>
      </section>

      <div className="home-grid">
        <section className="home-main-column">
          {data.review && data.review.due_count > 0 && (
            <article className="review-card" data-testid="review-card">
              <div>
                <p className="eyebrow">Due for review</p>
                <h2>
                  {data.review.due_count}{' '}
                  {plural(data.review.due_count, 'question')} to say again
                  {data.review.language && data.review.language !== 'en' && (
                    <> in {languageLabel(data.review.language)}</>
                  )}
                </h2>
                <p className="muted">
                  {data.review.overdue_days >= 3
                    ? `Waiting ${data.review.overdue_days} ${plural(data.review.overdue_days, 'day')} now — one quick say each, and they hold.`
                    : 'Short answers, remembered longer. Say each one once.'}
                </p>
              </div>
              <Link
                to="/recite/review"
                className="button button-secondary button-small"
                data-testid="start-review-button"
              >
                Test your memory
                <ArrowRight size={16} />
              </Link>
            </article>
          )}
          {assignment ? (
            <article className="assignment-card">
              <div className="assignment-ribbon">
                <CalendarDays size={15} />
                {assignment.due_at ? `Due ${friendlyDate(assignment.due_at)}` : assignmentRoom ? `From ${assignmentRoom.teacher_name}` : "From your class"}
              </div>
              <div className="assignment-content">
                <div>
                  <p className="eyebrow">Today&apos;s recitation</p>
                  <h2>{assignment.title}</h2>
                  <p className="muted">{assignment.instructions}</p>
                  <div className="meta-row">
                    <span>
                      <Clock3 size={15} /> {chapter.question_count} questions
                    </span>
                    <span>
                      <Mic size={15} /> Voice-first
                    </span>
                    <span>{assignmentRoom?.class_level ?? chapter.class_level}</span>
                  </div>
                </div>
                <Link to={startHref} className="button button-amber">
                  {activeSessionId ? 'Continue practice' : `Start: Question 1 of ${chapter.question_count}`}
                  <ArrowRight size={17} />
                </Link>
              </div>
            </article>
          ) : (
            <article className="empty-assignment-card">
              <div>
                <h2>No assignment today</h2>
                <p className="muted">You can still practise {chapter.title} whenever you like.</p>
              </div>
              <Link to={startHref} className="button button-secondary button-small">
                Practise anyway
              </Link>
            </article>
          )}

          <section className="your-chapters" aria-labelledby="your-chapters-heading">
            <div className="your-chapters-head">
              <h2 id="your-chapters-heading">Your chapters</h2>
              <Link to="/upload" className="text-link">
                Add your own questions
              </Link>
            </div>
            <ul className="chapter-list">
              {data.chapters.map((item) => {
                const href = `/recite/${item.chapter.id}${
                  item.active_session_id ? `?session=${item.active_session_id}` : ''
                }`;
                return (
                  <li className="chapter-row" key={item.chapter.id}>
                    <div>
                      <span className="chapter-row-subject">
                        {item.subject.name} · {item.chapter.class_level}
                      </span>
                      <h3>{item.chapter.title}</h3>
                      <p className="muted">
                        {item.chapter.question_count} {plural(item.chapter.question_count, 'question')}
                      </p>
                    </div>
                    <div className="chapter-row-actions">
                      <Link
                        to={`/learn/${item.chapter.id}`}
                        className="text-link"
                        aria-label={`${uiCopy.readAnswers}: ${item.chapter.title}`}
                      >
                        {uiCopy.readAnswers}
                      </Link>
                      <Link to={href} className="button button-secondary button-small">
                        {item.active_session_id ? uiCopy.continue : uiCopy.start}
                      </Link>
                    </div>
                  </li>
                );
              })}
            </ul>
          </section>
        </section>

        <aside className="home-side-column">
          <article className="side-card">
            <div className="side-card-heading">
              <div>
                <p className="eyebrow">Recent recitation</p>
                <h2>{recent ? 'Your last answer story' : 'No sessions yet'}</h2>
              </div>
              {recent && <span className="report-dot" />}
            </div>
            {recent ? (
              <div className="recent-report">
                <div className="recent-report-top">
                  <span className="score-seal">
                    <strong>{recentComplete}</strong>
                    <span>/ {recentTotal}</span>
                  </span>
                  <div>
                    <h3>{recent.chapter.title}</h3>
                    <p className="muted">
                      {recent.summary?.headline ?? 'A good start'} ·{' '}
                      {recent.completed_at ? friendlyDate(recent.completed_at) : 'Just now'}
                    </p>
                  </div>
                </div>
                <p className="recent-next">
                  <span>Next:</span> {recent.summary?.next_step ?? 'Try one more round.'}
                </p>
                <Link
                  to={`/report/session/${recent.session_id}`}
                  className="button button-secondary button-small button-full"
                >
                  Open my summary <ArrowRight size={16} />
                </Link>
              </div>
            ) : (
              <div className="empty-report">
                <p>Your first summary will land here after one short recitation.</p>
                <Link to={startHref} className="button button-secondary button-small">
                  Begin now <ArrowRight size={16} />
                </Link>
              </div>
            )}
          </article>

        </aside>
      </div>
    </div>
  );
}
