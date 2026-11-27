import { useEffect, useState } from 'react';
import {
  ArrowRight,
  BookOpen,
  CalendarDays,
  CheckCircle2,
  Clock3,
  Flame,
  Mic,
  Play,
  Sparkles,
  Sprout,
} from 'lucide-react';
import { Link } from '../lib/router';
import { useAuth } from '../lib/auth';
import { homeRequest, type ApiHome } from '../lib/api';
import { TaraAvatar } from '../components/TaraAvatar';

function greetingForHour(hour: number): string {
  if (hour < 12) return 'Good morning';
  if (hour < 17) return 'Good afternoon';
  return 'Good evening';
}

function friendlyDate(iso?: string | null): string {
  if (!iso) return '';
  return new Intl.DateTimeFormat('en-IN', { day: 'numeric', month: 'short' }).format(new Date(iso));
}

export function StudentHomePage() {
  const { user, signOut } = useAuth();
  const [data, setData] = useState<ApiHome | null>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    let cancelled = false;
    homeRequest()
      .then((result) => {
        if (!cancelled) setData(result);
      })
      .catch((err) => {
        if (!cancelled) setError(err instanceof Error ? err.message : 'Could not load your space.');
      });
    return () => {
      cancelled = true;
    };
  }, []);

  if (error) {
    return (
      <section className="page narrow-page centered-empty">
        <span className="empty-illustration">🌱</span>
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
    return (
      <section className="page narrow-page centered-empty">
        <span className="empty-illustration">📚</span>
        <h1>Your chapters are being prepared</h1>
        <p className="muted">Meera has not assigned a chapter yet. Check back in a moment.</p>
      </section>
    );
  }

  const { chapter, subject, assignment, active_session_id: activeSessionId } = focus;
  const startHref = `/recite/${chapter.id}${activeSessionId ? `?session=${activeSessionId}` : ''}`;
  const recent = data.recent_sessions[0];
  const recentComplete = recent?.summary?.completed_questions ?? 0;
  const recentTotal = recent?.summary?.total_questions ?? chapter.question_count;

  return (
    <div className="page home-page">
      <section className="home-hero">
        <div className="hero-copy">
          <p className="eyebrow">
            <span className="eyebrow-dot" /> {greetingForHour(new Date().getHours())}, {user.name}
          </p>
          <h1>
            Let&apos;s think <span className="highlighter">out loud.</span>
          </h1>
          <p className="hero-lead">
            I&apos;m your MySenpai tutor. We&apos;ll take one idea at a time. Say what you remember,
            and I&apos;ll help you build the rest.
          </p>
          <div className="hero-actions">
            <Link to={startHref} className="button button-primary button-large">
              {activeSessionId ? <Play size={20} /> : <Mic size={20} />}
              {activeSessionId ? 'Continue reciting' : 'Start reciting'}
              <ArrowRight size={18} />
            </Link>
            <button type="button" className="button button-secondary button-large" onClick={signOut}>
              Sign out
            </button>
          </div>
          <div className="hero-proof">
            <span>
              <CheckCircle2 size={16} /> Speak or type
            </span>
            <span>
              <CheckCircle2 size={16} /> English, Hindi, Hinglish
            </span>
            <span>
              <CheckCircle2 size={16} /> No timer pressure
            </span>
          </div>
        </div>

        <div className="hero-illustration" aria-label="Your MySenpai tutor">
          <span className="blob blob-amber" aria-hidden="true" />
          <span className="blob blob-teal" aria-hidden="true" />
          <div className="tara-stage">
            <TaraAvatar size="large" />
            <div className="tara-bubble">
              <span className="bubble-speaker">MySenpai</span>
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
          <span className="doodle doodle-star">✦</span>
          <span className="doodle doodle-leaf">🌿</span>
        </div>
      </section>

      <section className="stats-strip" aria-label="Your progress">
        <div className="stat-card">
          <span className="stat-icon stat-flame">
            <Flame size={22} />
          </span>
          <div>
            <strong>{user.streak} day streak</strong>
            <p>Small steps every day</p>
          </div>
        </div>
        <div className="stat-card">
          <span className="stat-icon stat-teal">
            <Sparkles size={22} />
          </span>
          <div>
            <strong>{user.xp} XP</strong>
            <p>{data.recent_sessions.length ? `${data.recent_sessions.length} finished recitation${data.recent_sessions.length === 1 ? '' : 's'}` : 'Your first recitation earns XP'}</p>
          </div>
        </div>
        <div className="stat-card stat-wide">
          <span className="stat-icon stat-sage">
            <Sprout size={22} />
          </span>
          <div>
            <strong>You&apos;re in {data.classroom?.name ?? 'your class'}</strong>
            <p>
              {data.classroom?.subject ?? subject.name} · progress saved across your devices
            </p>
          </div>
        </div>
      </section>

      <div className="home-grid">
        <section className="home-main-column">
          {assignment ? (
            <article className="assignment-card">
              <div className="assignment-ribbon">
                <CalendarDays size={15} />
                {assignment.due_at ? `Due ${friendlyDate(assignment.due_at)}` : 'From Meera'}
              </div>
              <div className="assignment-content">
                <div>
                  <p className="eyebrow">Today&apos;s recitation</p>
                  <h2>{assignment.title}</h2>
                  <p className="muted">{assignment.instructions}</p>
                  <div className="meta-row">
                    <span>
                      <Clock3 size={15} /> {chapter.question_count} ideas
                    </span>
                    <span>
                      <Mic size={15} /> Voice-first
                    </span>
                    <span>{data.classroom?.name ?? 'Class 7'}</span>
                  </div>
                </div>
                <Link to={startHref} className="button button-amber">
                  {activeSessionId ? 'Continue' : 'Start reciting'} <ArrowRight size={17} />
                </Link>
              </div>
            </article>
          ) : (
            <article className="empty-assignment-card">
              <span className="mini-illustration">🌤️</span>
              <div>
                <h2>No assignment today</h2>
                <p className="muted">You can still practise {chapter.title} whenever you like.</p>
              </div>
              <Link to={startHref} className="button button-secondary button-small">
                Practise anyway
              </Link>
            </article>
          )}

          <article className="chapter-card">
            <div className="chapter-art" aria-hidden="true">
              <span className="chapter-emoji">{chapter.emoji}</span>
              <span className="chapter-ring" />
              <span className="chapter-leaf">☀️</span>
            </div>
            <div className="chapter-body">
              <div className="card-kicker">
                <span>{chapter.class_level}</span>
                <span className="dot" />
                <span>{subject.name}</span>
                <span className="chapter-pill">Voice-first</span>
              </div>
              <h2>{chapter.title}</h2>
              <p className="muted">{chapter.summary}</p>
              <div className="chapter-footer">
                <div className="meta-row">
                  <span>
                    <BookOpen size={15} /> {chapter.question_count} ideas
                  </span>
                  <span>
                    <Clock3 size={15} /> About 10 minutes
                  </span>
                  <span>
                    <Mic size={15} /> Say it out loud
                  </span>
                </div>
                <Link to={startHref} className="button button-primary">
                  {activeSessionId ? 'Continue' : 'Start reciting'} <ArrowRight size={17} />
                </Link>
              </div>
            </div>
          </article>

          <div className="practice-tiles">
            <Link to={startHref} className="practice-tile">
              <span className="tile-icon tile-teal">
                <Mic size={22} />
              </span>
              <div>
                <h3>Recite it again</h3>
                <p>Repeat the chapter. Your tutor will help with the parts that feel shaky.</p>
              </div>
              <ArrowRight size={19} />
            </Link>
            <Link to={recent ? `/report/session/${recent.session_id}` : startHref} className="practice-tile">
              <span className="tile-icon tile-amber">
                <Sparkles size={22} />
              </span>
              <div>
                <h3>See what landed</h3>
                <p>Your last session shows the ideas you explained and the ones to revisit.</p>
              </div>
              <ArrowRight size={19} />
            </Link>
          </div>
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
                <span className="empty-illustration small" aria-hidden="true">
                  🌼
                </span>
                <p>Your first summary will land here after one short recitation.</p>
                <Link to={startHref} className="button button-secondary button-small">
                  Begin now <ArrowRight size={16} />
                </Link>
              </div>
            )}
          </article>

          <article className="safe-card">
            <span className="safe-icon">
              <Sprout size={21} />
            </span>
            <div>
              <h3>A safe place to try</h3>
              <p>
                Your tutor listens to the idea, not your accent. If the words are misheard, you can
                fix them before anything is recorded.
              </p>
            </div>
          </article>

          <article className="note-card">
            <p className="eyebrow">For Meera</p>
            <h3>The classroom is next</h3>
            <p className="muted">
              Teacher assignments, class rosters and session review are being wired to the same
              database. Your practice already saves across devices.
            </p>
          </article>
        </aside>
      </div>
    </div>
  );
}
