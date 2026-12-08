import { messageOf } from '../lib/errors';
import { CLASS_LEVELS, DEFAULT_CLASS_LEVEL } from '../lib/classes';
import { useEffect, useState } from 'react';
import { ArrowRight, ClipboardCopy, Headphones, Plus, Users } from 'lucide-react';
import {
  createClassRequest,
  teacherChaptersRequest,
  teacherOverviewRequest,
  type ApiTeacherChapter,
  type TeacherOverview,
} from '../lib/api';
import { navigate, Link } from '../lib/router';
import {
  StudioError,
  StudioLoading,
  SessionList,
  Points,
} from '../components/StudioBits';
import { Modal } from '../components/Modal';
import { copyToClipboard } from '../lib/clipboard';
import { useToast } from '../components/Toast';
import { formatRelativeIST } from '../lib/time';

export function TeacherStudioPage() {
  const toast = useToast();
  const [overview, setOverview] = useState<TeacherOverview | null>(null);
  const [chapters, setChapters] = useState<ApiTeacherChapter[]>([]);
  const [error, setError] = useState('');

  const [creating, setCreating] = useState(false);
  const [className, setClassName] = useState('');
  const [classSubject, setClassSubject] = useState('Science');
  const [classLevel, setClassLevel] = useState(DEFAULT_CLASS_LEVEL);
  const [formError, setFormError] = useState('');
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    let cancelled = false;
    Promise.all([teacherOverviewRequest(), teacherChaptersRequest()])
      .then(([nextOverview, nextChapters]) => {
        if (!cancelled) {
          setOverview(nextOverview);
          setChapters(nextChapters);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setError(messageOf(err, 'Could not open the studio.'));
        }
      });
    return () => {
      cancelled = true;
    };
  }, []);

  async function copyCode(code: string) {
    const copied = await copyToClipboard(code);
    toast(
      copied ? `Join code ${code} copied.` : `Join code: ${code}`,
      copied ? 'success' : 'info',
    );
  }

  async function createClass() {
    setSaving(true);
    setFormError('');
    try {
      const created = await createClassRequest({
        name: className,
        class_level: classLevel,
        subject: classSubject,
      });
      setCreating(false);
      setClassName('');
      navigate(`/teacher/classes/${created.classroom.id}`);
    } catch (err) {
      setFormError(
        messageOf(err, 'Could not create the class.'),
      );
    } finally {
      setSaving(false);
    }
  }

  if (error) {
    return (
      <StudioError
        title="The studio did not open"
        message={error}
        backTo="/login"
        backLabel="Sign in again"
      />
    );
  }

  if (!overview) return <StudioLoading label="Opening the teacher studio" />;

  const latest =
    overview.recent_sessions.find((session) => session.status === 'completed') ??
    overview.recent_sessions[0];
  const ownedChapters = chapters.filter((chapter) => chapter.owned);

  return (
    <div className="page studio-page">
      <header className="studio-hero">
        <div className="studio-hero-copy">
          <h1>
            What the class actually <span className="highlighter">said.</span>
          </h1>
          <p className="studio-facts">
            {overview.classes.length} class
            {overview.classes.length === 1 ? '' : 'es'},{' '}
            {overview.student_count} student
            {overview.student_count === 1 ? '' : 's'},{' '}
            {overview.sessions_this_week} recitation
            {overview.sessions_this_week === 1 ? '' : 's'} this week
          </p>
        </div>
        {latest && (
          <Link
            to={`/teacher/sessions/${latest.session_id}`}
            className="button button-primary button-large studio-hero-action"
          >
            <Headphones size={19} aria-hidden="true" />
            Open latest recitation
            <ArrowRight size={18} aria-hidden="true" />
          </Link>
        )}
      </header>

      <section className="studio-section" aria-labelledby="classes-heading">
        <div className="studio-section-head">
          <h2 id="classes-heading">Classes</h2>
          <div className="studio-section-actions">
            {overview.classes.length > 0 && (
              <span className="soft-note">
                {overview.classes[0].last_activity
                  ? `Last recitation ${formatRelativeIST(overview.classes[0].last_activity)}`
                  : 'No recitations yet'}
              </span>
            )}
            <button
              type="button"
              className="button button-ghost button-small"
              onClick={() => {
                setFormError('');
                setCreating(true);
              }}
            >
              <Plus size={16} aria-hidden="true" />
              New class
            </button>
          </div>
        </div>
        {overview.classes.length === 0 ? (
          <p className="studio-empty">
            No class yet. Make one, then share its code or link with your
            students.
          </p>
        ) : (
          <div className="studio-class-list">
            {overview.classes.map((classroom) => (
              <article key={classroom.id} className="studio-class-sheet">
                <div className="studio-class-head">
                  <span className="studio-class-mark" aria-hidden="true">
                    {classroom.name.slice(0, 1)}
                  </span>
                  <div className="studio-class-title">
                    <h3>{classroom.name}</h3>
                    <p>
                      {classroom.class_level}, {classroom.subject}
                    </p>
                  </div>
                </div>
                <p className="studio-class-facts">
                  <span>
                    <Users size={15} aria-hidden="true" /> {classroom.student_count}{' '}
                    student{classroom.student_count === 1 ? '' : 's'}
                  </span>
                  <span>
                    {classroom.sessions_total} recitation
                    {classroom.sessions_total === 1 ? '' : 's'}
                  </span>
                  <span>
                    {classroom.active_assignments} active assignment
                    {classroom.active_assignments === 1 ? '' : 's'}
                  </span>
                </p>
                <div className="studio-class-foot">
                  <button
                    type="button"
                    className="studio-join-code"
                    onClick={() => void copyCode(classroom.join_code)}
                  >
                    <ClipboardCopy size={14} aria-hidden="true" />
                    {classroom.join_code}
                  </button>
                  <Link
                    to={`/teacher/classes/${classroom.id}`}
                    className="studio-text-link"
                  >
                    Open class
                  </Link>
                </div>
              </article>
            ))}
          </div>
        )}
      </section>

      <section className="studio-section" aria-labelledby="chapters-heading">
        <div className="studio-section-head">
          <h2 id="chapters-heading">Your chapters</h2>
          <button
            type="button"
            className="button button-ghost button-small"
            onClick={() => navigate('/teacher/upload')}
          >
            <Plus size={16} aria-hidden="true" />
            Add a chapter
          </button>
        </div>
        {ownedChapters.length === 0 ? (
          <p className="studio-empty">
            No chapter of your own yet. Add one from your notes and it appears
            here.
          </p>
        ) : (
          <div className="studio-work-list">
            {ownedChapters.map((chapter) => (
              <Link
                key={chapter.id}
                to={`/teacher/chapters/${encodeURIComponent(chapter.id)}`}
                className="studio-work-row"
              >
                <div className="studio-work-copy">
                  <h3>{chapter.title}</h3>
                  <p>
                    {chapter.question_count} question
                    {chapter.question_count === 1 ? '' : 's'},{' '}
                    {chapter.assignment_count} assignment
                    {chapter.assignment_count === 1 ? '' : 's'},{' '}
                    {chapter.recital_count} recitation
                    {chapter.recital_count === 1 ? '' : 's'}
                  </p>
                </div>
                <span className="studio-text-link">Open chapter</span>
              </Link>
            ))}
          </div>
        )}
      </section>

      <section className="studio-section" aria-labelledby="students-heading">
        <div className="studio-section-head">
          <h2 id="students-heading">Students</h2>
          <span className="soft-note">
            {overview.students.length} across your classes
          </span>
        </div>
        {overview.students.length === 0 ? (
          <div className="studio-empty">
            <p>
              No student has joined a class yet. Share a join code to start a
              roster.
            </p>
            {overview.classes[0] ? (
              <Link
                to={`/teacher/classes/${overview.classes[0].id}`}
                className="button button-secondary button-small"
              >
                Open a class
              </Link>
            ) : (
              <button
                type="button"
                className="button button-secondary button-small"
                onClick={() => setCreating(true)}
              >
                Create a class
              </button>
            )}
          </div>
        ) : (
          <div className="studio-student-list">
            {overview.students.map((student) => (
              <Link
                key={student.id}
                to={`/teacher/students/${student.id}`}
                className="studio-student-row"
              >
                <span
                  className={`avatar avatar-small avatar-${student.avatar_tone}`}
                  aria-hidden="true"
                >
                  {student.name.slice(0, 1)}
                </span>
                <span className="studio-student-copy">
                  <strong>{student.name}</strong>
                  <span>
                    {student.class_name}, {student.class_level}
                  </span>
                </span>
                <span className="studio-student-meta">
                  {student.last_session_status === 'active' ? (
                    <span className="studio-tag is-open">In progress</span>
                  ) : student.last_session_id ? (
                    <Points
                      done={student.completed_questions}
                      total={student.total_questions}
                    />
                  ) : (
                    <span className="muted">No recitation yet</span>
                  )}
                  <span className="studio-tag">
                    {student.sessions_total} recitation
                    {student.sessions_total === 1 ? '' : 's'}
                  </span>
                </span>
              </Link>
            ))}
          </div>
        )}
      </section>

      <section className="studio-section" aria-labelledby="recent-heading">
        <div className="studio-section-head">
          <h2 id="recent-heading">Recent recitations</h2>
          <span className="soft-note">
            {overview.recent_sessions.length} most recent
          </span>
        </div>
        <SessionList
          sessions={overview.recent_sessions}
          emptyCopy="No recitation has been saved yet. When a student finishes a chapter, it appears here with the recording and transcript."
        />
      </section>

      <Modal
        open={creating}
        onClose={() => setCreating(false)}
        title="New class"
        footer={
          <>
            <button
              type="button"
              className="button button-ghost"
              onClick={() => setCreating(false)}
            >
              Cancel
            </button>
            <button
              type="button"
              className="button button-primary"
              onClick={() => void createClass()}
              disabled={saving || !className.trim() || !classSubject.trim()}
            >
              {saving ? 'Making the class…' : 'Create class'}
            </button>
          </>
        }
      >
        <div className="modal-form">
          <label className="field">
            <span>Class name</span>
            <input
              type="text"
              value={className}
              onChange={(event) => setClassName(event.target.value)}
              placeholder="Class 7 Science"
              maxLength={120}
              required
            />
          </label>
          <div className="field-row">
            <label className="field">
              <span>Class</span>
              <select
                value={classLevel}
                onChange={(event) => setClassLevel(event.target.value)}
              >
                {CLASS_LEVELS.map((level) => (
                  <option key={level} value={level}>
                    {level}
                  </option>
                ))}
              </select>
            </label>
            <label className="field">
              <span>Subject</span>
              <input
                type="text"
                value={classSubject}
                onChange={(event) => setClassSubject(event.target.value)}
                placeholder="Science"
                maxLength={80}
                required
              />
            </label>
          </div>
          {formError && (
            <p className="form-error" role="alert">
              {formError}
            </p>
          )}
          <p className="muted small-note">
            We make a code and a link as soon as the class exists. You can share
            either one.
          </p>
        </div>
      </Modal>
    </div>
  );
}
