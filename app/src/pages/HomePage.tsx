import {
  ArrowRight,
  BookOpen,
  CalendarDays,
  Camera,
  CheckCircle2,
  Clock3,
  Flame,
  Mic,
  Play,
  Sparkles,
  Sprout,
  UploadCloud,
} from 'lucide-react';
import { Link } from '../lib/router';
import {
  activeAssignmentsForClassroom,
  currentStudentAttempts,
  getActiveAttempt,
  getCurrentClassroom,
  getCurrentStudent,
  getMaterial,
  percent,
  useStore,
} from '../lib/store';
import { SEED_MATERIAL_ID } from '../data/seed';
import { TaraAvatar } from '../components/TaraAvatar';

interface HomePageProps {
  onOpenProfile: () => void;
}

function greetingForHour(hour: number): string {
  if (hour < 12) return 'Good morning';
  if (hour < 17) return 'Good afternoon';
  return 'Good evening';
}

function friendlyDate(iso?: string): string {
  if (!iso) return '';
  return new Intl.DateTimeFormat('en-IN', { day: 'numeric', month: 'short', timeZone: 'Asia/Kolkata' }).format(new Date(iso));
}

export function HomePage({ onOpenProfile }: HomePageProps) {
  const store = useStore();
  const student = getCurrentStudent();
  const classroom = getCurrentClassroom();
  const material = getMaterial(SEED_MATERIAL_ID);
  const activeAttempt = material ? getActiveAttempt(material.id) : undefined;
  const activeAssignment = classroom ? activeAssignmentsForClassroom(classroom.id)[0] : undefined;
  const recentAttempt = currentStudentAttempts().find((attempt) => attempt.status === 'completed');
  const recentMaterial = recentAttempt ? getMaterial(recentAttempt.materialId) : undefined;
  const seedAttempts = currentStudentAttempts().filter(
    (attempt) => attempt.materialId === SEED_MATERIAL_ID && attempt.status === 'completed',
  );

  if (!material) {
    return (
      <section className="page narrow-page centered-empty">
        <h1>The demo chapter is missing</h1>
        <p className="muted">Reset the demo from your profile to bring the seeded chapter back.</p>
        <button type="button" className="button button-primary" onClick={onOpenProfile}>
          Open profile
        </button>
      </section>
    );
  }

  const startHref = activeAttempt
    ? `/exam/${material.id}`
    : activeAssignment
      ? `/practice?material=${material.id}&assignment=${activeAssignment.id}`
      : `/practice?material=${material.id}`;

  return (
    <div className="page home-page">
      <section className="home-hero">
        <div className="hero-copy">
          <p className="eyebrow">
            <span className="eyebrow-dot" /> {greetingForHour(new Date().getHours())}, {student.name}
          </p>
          <h1>
            Let&apos;s think <span className="highlighter">out loud.</span>
          </h1>
          <p className="hero-lead">
            I&apos;m Tara, your oral buddy. We&apos;ll take one question at a time — mistakes are
            just clues about what to learn next.
          </p>
          <div className="hero-actions">
            <Link to={startHref} className="button button-primary button-large">
              {activeAttempt ? <Play size={20} /> : <Mic size={20} />}
              {activeAttempt ? 'Continue my test' : 'Start an oral test'}
              <ArrowRight size={18} />
            </Link>
            <Link to="/upload" className="button button-secondary button-large">
              <Camera size={19} /> Snap or upload notes
            </Link>
          </div>
          <div className="hero-proof">
            <span>
              <CheckCircle2 size={16} /> Speak or type
            </span>
            <span>
              <CheckCircle2 size={16} /> English, Hindi, Hinglish & more
            </span>
            <span>
              <CheckCircle2 size={16} /> No timer pressure
            </span>
          </div>
        </div>

        <div className="hero-illustration" aria-label="Tara, your friendly oral examiner">
          <span className="blob blob-amber" aria-hidden="true" />
          <span className="blob blob-teal" aria-hidden="true" />
          <div className="tara-stage">
            <TaraAvatar size="large" />
            <div className="tara-bubble">
              <span className="bubble-speaker">Tara</span>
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
            <strong>{store.profile.streak} day streak</strong>
            <p>Small steps every day</p>
          </div>
        </div>
        <div className="stat-card">
          <span className="stat-icon stat-teal">
            <Sparkles size={22} />
          </span>
          <div>
            <strong>{store.profile.xp} XP</strong>
            <p>{seedAttempts.length ? `${seedAttempts.length} finished test${seedAttempts.length === 1 ? '' : 's'}` : 'Your first test earns XP'}</p>
          </div>
        </div>
        <div className="stat-card stat-wide">
          <span className="stat-icon stat-sage">
            <Sprout size={22} />
          </span>
          <div>
            <strong>You&apos;re in {classroom?.name ?? '7B Sunflowers'}</strong>
            <p>{classroom?.subject ?? 'Science'} · answers stay in this browser</p>
          </div>
        </div>
      </section>

      <div className="home-grid">
        <section className="home-main-column">
          {activeAssignment ? (
            <article className="assignment-card">
              <div className="assignment-ribbon">
                <CalendarDays size={15} />
                {activeAssignment.dueAt ? `Due ${friendlyDate(activeAssignment.dueAt)}` : 'From Meera'}
              </div>
              <div className="assignment-content">
                <div>
                  <p className="eyebrow">Active assignment</p>
                  <h2>{activeAssignment.title}</h2>
                  <p className="muted">{activeAssignment.instructions}</p>
                  <div className="meta-row">
                    <span>
                      <Clock3 size={15} /> {material.questions.length} questions
                    </span>
                    <span>
                      <Sparkles size={15} /> {material.questions.length * 10} marks
                    </span>
                    <span>7B Sunflowers</span>
                  </div>
                </div>
                <Link
                  to={`/practice?material=${material.id}&assignment=${activeAssignment.id}`}
                  className="button button-amber"
                >
                  {activeAttempt ? 'Continue' : 'Start assignment'} <ArrowRight size={17} />
                </Link>
              </div>
            </article>
          ) : (
            <article className="empty-assignment-card">
              <span className="mini-illustration">🌤️</span>
              <div>
                <h2>No active assignment today</h2>
                <p className="muted">
                  You can still practise the Nutrition in Plants chapter whenever you like.
                </p>
              </div>
              <Link to={startHref} className="button button-secondary button-small">
                Practise anyway
              </Link>
            </article>
          )}

          <article className="chapter-card">
            <div className="chapter-art" aria-hidden="true">
              <span className="chapter-emoji">{material.emoji}</span>
              <span className="chapter-ring" />
              <span className="chapter-leaf">☀️</span>
            </div>
            <div className="chapter-body">
              <div className="card-kicker">
                <span>{material.classLevel}</span>
                <span className="dot" />
                <span>{material.subject}</span>
                <span className="chapter-pill">Demo chapter</span>
              </div>
              <h2>{material.title}</h2>
              <p className="muted">{material.summary}</p>
              <div className="chapter-footer">
                <div className="meta-row">
                  <span>
                    <BookOpen size={15} /> 6 questions
                  </span>
                  <span>
                    <Sparkles size={15} /> 60 marks
                  </span>
                  <span>
                    <Mic size={15} /> Voice-first
                  </span>
                </div>
                <Link to={startHref} className="button button-primary">
                  {activeAttempt ? 'Continue' : 'Start an oral test'} <ArrowRight size={17} />
                </Link>
              </div>
            </div>
          </article>

          <div className="practice-tiles">
            <Link to="/upload" className="practice-tile">
              <span className="tile-icon tile-amber">
                <Camera size={22} />
              </span>
              <div>
                <h3>Snap or upload notes</h3>
                <p>Turn a PDF, up to 3 photos, or pasted notes into a study card.</p>
              </div>
              <ArrowRight size={19} />
            </Link>
            <Link to="/practice?material=nutrition-in-plants" className="practice-tile">
              <span className="tile-icon tile-teal">
                <Mic size={22} />
              </span>
              <div>
                <h3>Quick practice</h3>
                <p>Choose 4, 5 or all 6 questions. A hint is always one tap away.</p>
              </div>
              <ArrowRight size={19} />
            </Link>
          </div>
        </section>

        <aside className="home-side-column">
          <article className="side-card">
            <div className="side-card-heading">
              <div>
                <p className="eyebrow">Recent report</p>
                <h2>{recentAttempt ? 'Your last answer story' : 'No reports yet'}</h2>
              </div>
              {recentAttempt && <span className="report-dot" />}
            </div>
            {recentAttempt && recentMaterial ? (
              <div className="recent-report">
                <div className="recent-report-top">
                  <span className="score-seal">
                    <strong>{recentAttempt.score}</strong>
                    <span>/ {recentAttempt.total}</span>
                  </span>
                  <div>
                    <h3>{recentMaterial.title}</h3>
                    <p className="muted">
                      {percent(recentAttempt.score, recentAttempt.total)}% ·{' '}
                      {recentAttempt.completedAt
                        ? new Intl.DateTimeFormat('en-IN', { day: 'numeric', month: 'short', timeZone: 'Asia/Kolkata' }).format(
                            new Date(recentAttempt.completedAt),
                          )
                        : ''}
                    </p>
                  </div>
                </div>
                <p className="recent-next">
                  <span>Next:</span>{' '}
                  {recentAttempt.answers.some((answer) => answer.missedPointIds.length)
                    ? 'Revisit the ideas you missed, then retake just those.'
                    : 'Keep explaining in your own words.'}
                </p>
                <Link to={`/report/${recentAttempt.id}`} className="button button-secondary button-small button-full">
                  Open my report <ArrowRight size={16} />
                </Link>
              </div>
            ) : (
              <div className="empty-report">
                <span className="empty-illustration small" aria-hidden="true">
                  🌼
                </span>
                <p>Your first report will land here after one short oral test.</p>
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
                Tara grades the idea, not your accent. If the words are misheard, you can fix them
                before anything is marked.
              </p>
            </div>
          </article>

          <article className="note-card">
            <p className="eyebrow">For Meera</p>
            <h3>Submissions appear here too</h3>
            <p className="muted">
              The teacher studio reads the same saved browser. No real notification is sent.
            </p>
            <Link to="/teacher" className="text-link">
              Open teacher studio <ArrowRight size={15} />
            </Link>
          </article>
        </aside>
      </div>
    </div>
  );
}
