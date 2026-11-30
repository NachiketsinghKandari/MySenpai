import { useEffect, useState } from 'react';
import { ArrowLeft, ArrowRight, CheckCircle2, Flame, Headphones } from 'lucide-react';
import {
  teacherStudentRequest,
  type TeacherStudentDetail,
} from '../lib/api';
import { Link } from '../lib/router';
import { StudioError, StudioLoading, SessionList } from '../components/StudioBits';
import { formatRelativeIST } from '../lib/time';

export function TeacherStudentPage({ studentId }: { studentId: string }) {
  const [detail, setDetail] = useState<TeacherStudentDetail | null>(null);
  const [error, setError] = useState('');
  const [showAll, setShowAll] = useState(false);

  useEffect(() => {
    let cancelled = false;
    teacherStudentRequest(studentId)
      .then((result) => {
        if (!cancelled) setDetail(result);
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : 'Could not open the student.');
        }
      });
    return () => {
      cancelled = true;
    };
  }, [studentId]);

  if (error) {
    return (
      <StudioError
        title="That student is not here"
        message={error}
        backTo="/teacher"
        backLabel="Back to studio"
      />
    );
  }

  if (!detail) return <StudioLoading label="Opening the student record" />;

  const { student, classroom, chapters, sessions } = detail;
  const latest = chapters[0];
  const latestSession =
    sessions.find((session) => session.status === 'completed') ?? sessions[0];

  return (
    <div className="page studio-page">
      <Link
        to={classroom ? `/teacher/classes/${classroom.id}` : '/teacher'}
        className="back-link"
      >
        <ArrowLeft size={17} aria-hidden="true" />{' '}
        {classroom?.name ?? 'Teacher studio'}
      </Link>

      <header className="studio-hero studio-student-hero">
        <div className="studio-student-title">
          <span
            className={`avatar avatar-large avatar-${student.avatar_tone}`}
            aria-hidden="true"
          >
            {student.name.slice(0, 1)}
          </span>
          <div>
            <p className="eyebrow">
              {student.class_level ?? 'Student'}
              {classroom ? `, ${classroom.name}` : ''}
            </p>
            <h1>{student.name}</h1>
            <p className="studio-facts">
              {detail.sessions_completed} completed recitation
              {detail.sessions_completed === 1 ? '' : 's'},{' '}
              {detail.last_active
                ? `last spoke ${formatRelativeIST(detail.last_active)}`
                : 'no session yet'}
            </p>
            <p className="studio-student-badges">
              <span>
                <Flame size={15} aria-hidden="true" /> {student.streak} day streak
              </span>
              <span>{student.xp} XP</span>
            </p>
          </div>
        </div>
        {latestSession && (
          <Link
            to={`/teacher/sessions/${latestSession.session_id}`}
            className="button button-primary button-large studio-hero-action"
          >
            <Headphones size={19} aria-hidden="true" />
            Open latest recitation
            <ArrowRight size={18} aria-hidden="true" />
          </Link>
        )}
      </header>

      {latest ? (
        <section className="studio-section" aria-labelledby="latest-heading">
          <div className="studio-section-head">
            <h2 id="latest-heading">Latest chapter</h2>
            <span className="soft-note">{latest.chapter_title}</span>
          </div>
          <article className="studio-note-sheet">
            <p className="studio-note-date">
              {formatRelativeIST(latest.completed_at ?? latest.started_at)}
            </p>
            <h3>{latest.headline ?? 'Session summary'}</h3>
            <p className="studio-note-fraction">
              <strong>{latest.completed_questions}</strong> of{' '}
              {latest.question_count} questions answered
            </p>
            <div className="studio-note-grid">
              <div>
                <p className="studio-mini-heading">Landed</p>
                {latest.landed.length ? (
                  <div className="studio-chip-row">
                    {latest.landed.slice(0, 12).map((item) => (
                      <span key={item} className="studio-chip is-landed">
                        <CheckCircle2 size={13} aria-hidden="true" /> {item}
                      </span>
                    ))}
                  </div>
                ) : (
                  <p className="muted">No point landed in this session yet.</p>
                )}
              </div>
              <div>
                <p className="studio-mini-heading">To revisit</p>
                {latest.grow.length ? (
                  <div className="studio-chip-row">
                    {latest.grow.slice(0, 12).map((item) => (
                      <span key={item} className="studio-chip">
                        {item}
                      </span>
                    ))}
                  </div>
                ) : (
                  <p className="muted">Nothing left open in this chapter.</p>
                )}
              </div>
            </div>
          </article>
        </section>
      ) : (
        <p className="studio-empty">
          {student.name} has not finished a recitation yet. The first completed
          session will appear here with the points that landed.
        </p>
      )}

      {chapters.length > 1 && (
        <section className="studio-section" aria-labelledby="chapters-heading">
          <div className="studio-section-head">
            <h2 id="chapters-heading">Chapters</h2>
          </div>
          <div className="studio-chapter-list">
            {chapters.map((chapter) => (
              <Link
                key={chapter.chapter_id}
                to={`/teacher/sessions/${chapter.session_id}`}
                className="studio-chapter-row"
              >
                <span className="studio-chapter-copy">
                  <strong>{chapter.chapter_title}</strong>
                  <span>
                    {chapter.completed_questions} of {chapter.question_count}{' '}
                    questions, {formatRelativeIST(chapter.completed_at ?? chapter.started_at)}
                  </span>
                </span>
                <span className="studio-points">
                  <strong>{chapter.landed.length}</strong>
                  <span>points landed</span>
                </span>
              </Link>
            ))}
          </div>
        </section>
      )}

      <section className="studio-section" aria-labelledby="history-heading">
        <div className="studio-section-head">
          <h2 id="history-heading">Session history</h2>
          <span className="soft-note">
            {detail.sessions_total} session{detail.sessions_total === 1 ? '' : 's'}
          </span>
        </div>
        <SessionList
          sessions={showAll ? sessions : sessions.slice(0, 12)}
          emptyCopy="No session has been saved for this student yet."
          showStudent={false}
        />
        {sessions.length > 12 && (
          <button
            type="button"
            className="studio-more"
            onClick={() => setShowAll((open) => !open)}
          >
            {showAll ? 'Show fewer' : `Show all ${sessions.length} sessions`}
          </button>
        )}
      </section>
    </div>
  );
}
