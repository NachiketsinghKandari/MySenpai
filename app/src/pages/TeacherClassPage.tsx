import { useEffect, useState } from 'react';
import {
  ArrowLeft,
  ArrowRight,
  CalendarDays,
  ClipboardCopy,
  Headphones,
} from 'lucide-react';
import {
  teacherClassRequest,
  type TeacherClassDetail,
} from '../lib/api';
import { Link } from '../lib/router';
import { StudioError, StudioLoading, SessionList } from '../components/StudioBits';
import { copyToClipboard } from '../lib/clipboard';
import { useToast } from '../components/Toast';
import { formatRelativeIST } from '../lib/time';

export function TeacherClassPage({ classId }: { classId: string }) {
  const toast = useToast();
  const [detail, setDetail] = useState<TeacherClassDetail | null>(null);
  const [error, setError] = useState('');
  const [showAll, setShowAll] = useState(false);

  useEffect(() => {
    let cancelled = false;
    teacherClassRequest(classId)
      .then((result) => {
        if (!cancelled) setDetail(result);
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : 'Could not open the class.');
        }
      });
    return () => {
      cancelled = true;
    };
  }, [classId]);

  async function copyCode(code: string) {
    const copied = await copyToClipboard(code);
    toast(
      copied ? `Join code ${code} copied.` : `Join code: ${code}`,
      copied ? 'success' : 'info',
    );
  }

  if (error) {
    return (
      <StudioError
        title="That class is not here"
        message={error}
        backTo="/teacher"
        backLabel="Back to studio"
      />
    );
  }

  if (!detail) return <StudioLoading label="Opening the class roster" />;

  const { classroom, students, assignments, recent_sessions } = detail;
  const latest =
    recent_sessions.find((session) => session.status === 'completed') ??
    recent_sessions[0];

  return (
    <div className="page studio-page">
      <Link to="/teacher" className="back-link">
        <ArrowLeft size={17} aria-hidden="true" /> Teacher studio
      </Link>

      <header className="studio-hero studio-class-hero">
        <div className="studio-hero-copy">
          <p className="eyebrow">
            {classroom.class_level}, {classroom.subject}
          </p>
          <h1>{classroom.name}</h1>
          <p className="studio-facts">
            {classroom.student_count} student
            {classroom.student_count === 1 ? '' : 's'},{' '}
            {classroom.sessions_total} recitation
            {classroom.sessions_total === 1 ? '' : 's'},{' '}
            {classroom.active_assignments} active assignment
            {classroom.active_assignments === 1 ? '' : 's'}
          </p>
          <button
            type="button"
            className="studio-join-code"
            onClick={() => void copyCode(classroom.join_code)}
          >
            <ClipboardCopy size={14} aria-hidden="true" />
            {classroom.join_code}
          </button>
        </div>
        {latest && (
          <Link
            to={`/teacher/sessions/${latest.session_id}`}
            className="button button-primary button-large studio-hero-action"
          >
            <Headphones size={19} aria-hidden="true" />
            Review latest recitation
            <ArrowRight size={18} aria-hidden="true" />
          </Link>
        )}
      </header>

      <section className="studio-section" aria-labelledby="roster-heading">
        <div className="studio-section-head">
          <h2 id="roster-heading">Students</h2>
          <span className="soft-note">
            {students.length} on the roster
          </span>
        </div>
        {students.length === 0 ? (
          <p className="studio-empty">
            No student has joined this class yet. Share the join code,{' '}
            {classroom.join_code}, when they sign in.
          </p>
        ) : (
          <div className="studio-roster-wrap">
            <table className="studio-roster-table">
              <thead>
                <tr>
                  <th scope="col">Student</th>
                  <th scope="col">Last recitation</th>
                  <th scope="col">Progress</th>
                  <th scope="col">
                    <span className="sr-only">Open student</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {students.map((student) => {
                  const last = student.last_session_at
                    ? formatRelativeIST(student.last_session_at)
                    : 'No recitation yet';
                  return (
                    <tr key={student.id}>
                      <td>
                        <div className="studio-student-cell">
                          <span
                            className={`avatar avatar-small avatar-${student.avatar_tone}`}
                            aria-hidden="true"
                          >
                            {student.name.slice(0, 1)}
                          </span>
                          <div>
                            <strong>{student.name}</strong>
                            <span>
                              {student.sessions_total} recitation
                              {student.sessions_total === 1 ? '' : 's'}
                            </span>
                          </div>
                        </div>
                      </td>
                      <td>
                        <span className="studio-cell-label">Last recitation</span>
                        <span className="studio-roster-date">{last}</span>
                      </td>
                      <td>
                        <span className="studio-cell-label">Progress</span>
                        {student.last_session_id ? (
                          student.last_session_status === 'active' ? (
                            <span className="studio-tag is-open">In progress</span>
                          ) : (
                            <span className="studio-roster-score">
                              <strong>
                                {student.completed_questions}/
                                {student.total_questions}
                              </strong>
                              <span>points in the last session</span>
                            </span>
                          )
                        ) : (
                          <span className="muted">Waiting for a session</span>
                        )}
                      </td>
                      <td>
                        <Link
                          to={`/teacher/students/${student.id}`}
                          className="studio-text-link"
                        >
                          View student
                        </Link>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section className="studio-section" aria-labelledby="work-heading">
        <div className="studio-section-head">
          <h2 id="work-heading">Assignments</h2>
        </div>
        {assignments.length === 0 ? (
          <p className="studio-empty">
            No assignment is set for this class yet.
          </p>
        ) : (
          <div className="studio-work-list">
            {assignments.map((assignment) => (
              <article key={assignment.id} className="studio-work-row">
                <div className="studio-work-copy">
                  <h3>{assignment.title}</h3>
                  <p>
                    {assignment.chapter_title},{' '}
                    {assignment.submitted_students} of {assignment.student_count}{' '}
                    submitted
                  </p>
                </div>
                <span
                  className={`studio-tag ${
                    assignment.active ? 'is-open' : 'is-closed'
                  }`}
                >
                  {assignment.active ? 'Open' : 'Closed'}
                </span>
                {assignment.due_at && (
                  <span className="studio-tag">
                    <CalendarDays size={14} aria-hidden="true" />
                    {formatRelativeIST(assignment.due_at)}
                  </span>
                )}
              </article>
            ))}
          </div>
        )}
      </section>

      <section className="studio-section" aria-labelledby="sessions-heading">
        <div className="studio-section-head">
          <h2 id="sessions-heading">Recitations</h2>
          <span className="soft-note">
            {recent_sessions.length} saved in this class
          </span>
        </div>
        <SessionList
          sessions={showAll ? recent_sessions : recent_sessions.slice(0, 10)}
          emptyCopy="No recitation has been saved in this class yet."
        />
        {recent_sessions.length > 10 && (
          <button
            type="button"
            className="studio-more"
            onClick={() => setShowAll((open) => !open)}
          >
            {showAll
              ? 'Show fewer'
              : `Show all ${recent_sessions.length} recitations`}
          </button>
        )}
      </section>
    </div>
  );
}
