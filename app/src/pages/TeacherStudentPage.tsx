import { messageOf } from '../lib/errors';
import { useEffect, useState } from 'react';
import {
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  ChevronDown,
  Headphones,
} from 'lucide-react';
import {
  teacherStudentRequest,
  type TeacherStudentDetail,
} from '../lib/api';
import { Link } from '../lib/router';
import { StudioError, StudioLoading, SessionList } from '../components/StudioBits';
import { formatRelativeIST } from '../lib/time';
import { plural } from '../lib/plural';

export function TeacherStudentPage({ studentId }: { studentId: string }) {
  const [detail, setDetail] = useState<TeacherStudentDetail | null>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    let cancelled = false;
    teacherStudentRequest(studentId)
      .then((result) => {
        if (!cancelled) setDetail(result);
      })
      .catch((err) => {
        if (!cancelled) {
          setError(messageOf(err, 'Could not open the student.'));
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
  // The hero opens a readable recitation; a mixed review is list-only, so
  // the latest completed chapter session is the one the button opens.
  const chapterSessions = sessions.filter((session) => session.chapter_id);
  const latestSession =
    chapterSessions.find((session) => session.status === 'completed') ?? chapterSessions[0];

  return (
    <div className="page studio-page">
      <div className="studio-back-row">
        <Link
          to={classroom ? `/teacher/classes/${classroom.id}` : '/teacher'}
          className="back-link"
        >
          <ArrowLeft size={17} aria-hidden="true" />{' '}
          {classroom?.name ?? 'Teacher studio'}
        </Link>
        <Link to="/teacher" className="studio-text-link">
          All students
        </Link>
      </div>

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
              {detail.sessions_completed} completed {plural(detail.sessions_completed, 'recitation')},{' '}
              {detail.last_active
                ? `last spoke ${formatRelativeIST(detail.last_active)}`
                : 'no session yet'}
              {detail.review_due_count > 0 && (
                <span data-testid="student-review-due">
                  {', '}
                  {detail.review_due_count} {plural(detail.review_due_count, 'question')} to
                  review
                </span>
              )}
            </p>
          </div>
        </div>
        {latestSession && latestSession.chapter_id && (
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
        <details className="studio-fold studio-summary-fold">
          <summary className="studio-fold-summary">
            <span className="studio-fold-title">
              {latest.headline ?? 'Session summary'}
            </span>
            <span className="studio-fold-meta">
              {latest.chapter_title}, {latest.completed_questions} of{' '}
              {latest.question_count} questions
              <ChevronDown
                size={18}
                className="studio-fold-chevron"
                aria-hidden="true"
              />
            </span>
          </summary>
          <div className="studio-fold-body studio-fold-scroll" tabIndex={0}>
            <p className="studio-note-date">
              {formatRelativeIST(latest.completed_at ?? latest.started_at)}
            </p>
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
          </div>
        </details>
      ) : (
        <p className="studio-empty">
          {student.name} has not finished a recitation yet. The first completed
          session will appear here with the points that landed.
        </p>
      )}

      {chapters.length > 1 && (
        <details className="studio-fold">
          <summary className="studio-fold-summary">
            <span className="studio-fold-title">Chapters</span>
            <span className="studio-fold-meta">
              {chapters.length} chapters
              <ChevronDown
                size={18}
                className="studio-fold-chevron"
                aria-hidden="true"
              />
            </span>
          </summary>
          <div className="studio-fold-body studio-fold-scroll" tabIndex={0}>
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
                      questions,{' '}
                      {formatRelativeIST(
                        chapter.completed_at ?? chapter.started_at,
                      )}
                    </span>
                  </span>
                  <span className="studio-points">
                    <strong>{chapter.landed.length}</strong>
                    <span>points landed</span>
                  </span>
                </Link>
              ))}
            </div>
          </div>
        </details>
      )}

      <details className="studio-fold">
        <summary className="studio-fold-summary">
          <span className="studio-fold-title">Session history</span>
          <span className="studio-fold-meta">
            {detail.sessions_total} {plural(detail.sessions_total, 'session')}
            <ChevronDown
              size={18}
              className="studio-fold-chevron"
              aria-hidden="true"
            />
          </span>
        </summary>
        <div className="studio-fold-body studio-history-scroll" tabIndex={0}>
          <SessionList
            sessions={sessions}
            emptyCopy="No session has been saved for this student yet."
            showStudent={false}
          />
        </div>
      </details>
    </div>
  );
}
