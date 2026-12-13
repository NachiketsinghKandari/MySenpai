import { FileText, Headphones, Sprout } from 'lucide-react';
import type { TeacherSessionSummary } from '../lib/api';
import { Link } from '../lib/router';
import { formatDuration, formatRelativeIST } from '../lib/time';

export function StudioLoading({ label }: { label: string }) {
  return (
    <div className="page studio-page" aria-busy="true">
      <div className="skeleton skeleton-title" />
      <div className="skeleton skeleton-line" />
      <div className="skeleton skeleton-card" />
      <p className="sr-only">{label}</p>
    </div>
  );
}

export function StudioError({
  title,
  message,
  backTo,
  backLabel,
}: {
  title: string;
  message: string;
  backTo: string;
  backLabel: string;
}) {
  return (
    <section className="page narrow-page centered-empty">
      <span className="empty-illustration" aria-hidden="true">
        <Sprout size={38} />
      </span>
      <h1>{title}</h1>
      <p className="muted">{message}</p>
      <Link to={backTo} className="button button-primary">
        {backLabel}
      </Link>
    </section>
  );
}

export function Points({ done, total }: { done: number; total: number }) {
  return (
    <span className="studio-points">
      <strong>{done}</strong>
      <span>of {total}</span>
    </span>
  );
}

export function SessionList({
  sessions,
  emptyCopy,
  showStudent = true,
}: {
  sessions: TeacherSessionSummary[];
  emptyCopy: string;
  showStudent?: boolean;
}) {
  if (!sessions.length) {
    return <p className="studio-empty">{emptyCopy}</p>;
  }
  return (
    <div className="studio-session-list">
      {sessions.map((session) => {
        const row = (
          <>
            {showStudent && (
              <span
                className={`avatar avatar-small avatar-${session.student_avatar_tone}`}
                aria-hidden="true"
              >
                {session.student_name.slice(0, 1)}
              </span>
            )}
            <span className="studio-session-copy">
              <strong>
                {showStudent ? session.student_name : session.chapter_title}
              </strong>
              <span>
                {showStudent ? `${session.chapter_title}, ` : ''}
                {formatRelativeIST(session.started_at)}
              </span>
            </span>
            <span className="studio-session-tags">
              {session.status === 'active' ? (
                <span className="studio-tag is-open">In progress</span>
              ) : (
                <Points
                  done={session.completed_questions}
                  total={session.total_questions}
                />
              )}
              {session.has_audio && (
                <span className="studio-tag">
                  <Headphones size={14} aria-hidden="true" />
                  {formatDuration(session.duration_ms)}
                </span>
              )}
              {session.turn_count > 0 && (
                <span className="studio-tag">
                  <FileText size={14} aria-hidden="true" />
                  Transcript
                </span>
              )}
            </span>
          </>
        );
        // A mixed review (no chapter) is list metadata for teachers: the
        // detail and audio routes stay the student's own, so the row is
        // shown, never linked.
        return session.chapter_id ? (
          <Link
            key={session.session_id}
            to={`/teacher/sessions/${session.session_id}`}
            className="studio-session-row"
          >
            {row}
          </Link>
        ) : (
          <div key={session.session_id} className="studio-session-row is-static">
            {row}
          </div>
        );
      })}
    </div>
  );
}
