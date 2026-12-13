import { messageOf } from '../lib/errors';
import { CLASS_LEVELS, DEFAULT_CLASS_LEVEL } from '../lib/classes';
import { useCallback, useEffect, useState } from 'react';
import { ChevronDown, ClipboardCopy, Plus } from 'lucide-react';
import {
  createClassRequest,
  teacherChaptersRequest,
  teacherOverviewRequest,
  type ApiTeacherChapter,
  type TeacherOverview,
  type TeacherStudentCard,
} from '../lib/api';
import { navigate, Link } from '../lib/router';
import {
  StudioError,
  StudioLoading,
  SessionList,
} from '../components/StudioBits';
import { FormError } from '../components/FormError';
import { Modal } from '../components/Modal';
import { copyToClipboard } from '../lib/clipboard';
import { useToast } from '../components/Toast';
import { formatRelativeIST } from '../lib/time';
import { plural } from '../lib/plural';

type NeedTone = 'brick' | 'mustard' | 'jade';

interface StudentNeed {
  rank: number;
  reason: string;
  tone: NeedTone;
}

function needOf(student: TeacherStudentCard): StudentNeed {
  if (!student.last_session_id) {
    return { rank: 0, reason: 'Not started', tone: 'brick' };
  }
  if (student.last_session_status === 'active') {
    return { rank: 1, reason: 'In progress', tone: 'mustard' };
  }
  if (student.total_questions > 0 && student.completed_questions >= student.total_questions) {
    return {
      rank: 3,
      reason: `${student.completed_questions} of ${student.total_questions} complete`,
      tone: 'jade',
    };
  }
  if (student.total_questions > 0) {
    return {
      rank: 2,
      reason: `${student.completed_questions} of ${student.total_questions} questions`,
      tone: 'brick',
    };
  }
  return { rank: 2, reason: 'Not finished', tone: 'brick' };
}

function firstNameOf(name: string): string {
  return name.trim().split(/\s+/)[0] ?? name;
}

function FollowUpQueue({
  students,
  showClass,
}: {
  students: TeacherStudentCard[];
  // The class name only earns its space when the teacher runs more than one
  // class; in her own single class every row is obviously hers.
  showClass: boolean;
}) {
  const sorted = [...students]
    .map((student) => ({ student, need: needOf(student) }))
    .sort((a, b) => {
      if (a.need.rank !== b.need.rank) return a.need.rank - b.need.rank;
      const aAt = a.student.last_session_at ?? '';
      const bAt = b.student.last_session_at ?? '';
      return aAt < bAt ? -1 : aAt > bAt ? 1 : a.student.name < b.student.name ? -1 : 1;
    });
  const needy = sorted.filter((item) => item.need.rank < 3).length;
  const rows = sorted.slice(0, 4);

  return (
    <section className="studio-section" aria-labelledby="followup-heading">
      <div className="studio-section-head">
        <h2 id="followup-heading">
          Follow-up{' '}
          <span className="soft-note">
            {students.length === 0 ? '' : `${rows.length} ${plural(rows.length, 'student')}`}
          </span>
        </h2>
      </div>
      {students.length === 0 ? (
        <p className="studio-empty">
          No student has joined a class yet. Share a join code to start a roster.
        </p>
      ) : needy === 0 ? (
        <p className="studio-empty">Everyone has been heard this week.</p>
      ) : (
        <div className="studio-queue-list">
          {rows.map(({ student, need }) => (
            <Link
              key={student.id}
              to={`/teacher/students/${student.id}`}
              className="studio-queue-row"
            >
              <span className="studio-queue-copy">
                <strong>{student.name}</strong>
                <span className={`studio-queue-reason tone-${need.tone}`}>
                  {showClass ? `${student.class_name}, ` : ''}
                  {need.reason}
                </span>
              </span>
              {student.last_session_at && (
                <span className="studio-queue-age">
                  {formatRelativeIST(student.last_session_at)}
                </span>
              )}
            </Link>
          ))}
        </div>
      )}
    </section>
  );
}

function ChapterRows({ chapters }: { chapters: ApiTeacherChapter[] }) {
  return (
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
      {chapters.length === 0 ? (
        <p className="studio-empty">
          No chapter of your own yet. Add one from your notes and it appears here.
        </p>
      ) : (
        <div className="studio-work-list">
          {chapters.map((chapter) => (
            <Link
              key={chapter.id}
              to={`/teacher/chapters/${encodeURIComponent(chapter.id)}`}
              className="studio-work-row"
            >
              <div className="studio-work-copy">
                <h3>{chapter.title}</h3>
                <p>
                  {chapter.question_count} {plural(chapter.question_count, 'question')},{' '}
                  {chapter.assignment_count} {plural(chapter.assignment_count, 'assignment')},{' '}
                  {chapter.recital_count} {plural(chapter.recital_count, 'recitation')}
                </p>
              </div>
              {chapter.assignment_count === 0 ? (
                <span className="studio-tag need-tag">Not assigned</span>
              ) : (
                <span className="studio-text-link">Open chapter</span>
              )}
            </Link>
          ))}
        </div>
      )}
    </section>
  );
}

export function TeacherStudioPage() {
  const toast = useToast();
  const [overview, setOverview] = useState<TeacherOverview | null>(null);
  const [chapters, setChapters] = useState<ApiTeacherChapter[]>([]);
  const [error, setError] = useState(false);

  const [creating, setCreating] = useState(false);
  const [className, setClassName] = useState('');
  const [classSubject, setClassSubject] = useState('Science');
  const [classLevel, setClassLevel] = useState(DEFAULT_CLASS_LEVEL);
  const [formError, setFormError] = useState('');
  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    setError(false);
    try {
      const [nextOverview, nextChapters] = await Promise.all([
        teacherOverviewRequest(),
        teacherChaptersRequest(),
      ]);
      setOverview(nextOverview);
      setChapters(nextChapters);
    } catch {
      setError(true);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  async function copyCode(code: string) {
    const copied = await copyToClipboard(code);
    toast(copied ? `Join code ${code} copied.` : `Join code: ${code}`, copied ? 'success' : 'info');
  }

  function openCreate() {
    setFormError('');
    setCreating(true);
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
      setFormError(messageOf(err, 'Could not create the class.'));
    } finally {
      setSaving(false);
    }
  }

  if (error) {
    return (
      <StudioError
        title="The studio did not open"
        message="The studio did not load. Try again."
        backTo="/login"
        backLabel="Sign in again"
        onRetry={() => void load()}
      />
    );
  }

  if (!overview) return <StudioLoading label="Opening the studio" />;

  const firstRun = overview.classes.length === 0;
  const ownedChapters = chapters.filter((chapter) => chapter.owned);
  const queueHead = [...overview.students]
    .map((student) => ({ student, need: needOf(student) }))
    .sort((a, b) => a.need.rank - b.need.rank)[0];
  const latest =
    overview.recent_sessions.find((session) => session.status === 'completed') ??
    overview.recent_sessions[0];

  const primaryAction = firstRun
    ? { label: 'Create your first class', onClick: openCreate }
    : queueHead && queueHead.need.rank < 3
      ? {
          label: `Review ${firstNameOf(queueHead.student.name)} first`,
          onClick: () => navigate(`/teacher/students/${queueHead.student.id}`),
        }
      : overview.students.length === 0 && overview.classes[0]
        ? {
            label: `Open ${overview.classes[0].name}`,
            onClick: () => navigate(`/teacher/classes/${overview.classes[0].id}`),
          }
        : overview.students.length > 0
          ? { label: 'Assign the next chapter', onClick: () => navigate('/teacher/upload') }
          : latest
            ? {
                label: 'Open latest recitation',
                onClick: () => navigate(`/teacher/sessions/${latest.session_id}`),
              }
            : { label: 'Assign the next chapter', onClick: () => navigate('/teacher/upload') };

  return (
    <div className={`page studio-page ${firstRun ? 'studio-first-run' : 'studio-working'}`}>
      <header className="studio-hero">
        <div className="studio-hero-copy">
          <p className="learn-kicker">Teacher studio</p>
          {firstRun ? (
            <>
              <h1>Start with one class.</h1>
              <p className="studio-first-run-body">
                A class takes a name, a grade, a medium, and a board. You get a join code
                the moment it exists.
              </p>
            </>
          ) : (
            <>
              <h1>What the class said.</h1>
              <p className="studio-facts">
                <span>
                  {overview.classes.length} {plural(overview.classes.length, 'class', 'classes')}
                </span>
                <span>
                  {overview.student_count} {plural(overview.student_count, 'student')}
                </span>
                <span>
                  {overview.sessions_this_week} {plural(overview.sessions_this_week, 'recitation')}{' '}
                  this week
                </span>
              </p>
            </>
          )}
        </div>
        <div className="studio-primary-bar">
          <button
            type="button"
            className="button button-primary studio-primary-action"
            onClick={primaryAction.onClick}
          >
            {primaryAction.label}
          </button>
          {firstRun && (
            <Link to="/teacher/upload" className="studio-quiet-link">
              Add a chapter without a class
            </Link>
          )}
        </div>
      </header>

      {firstRun ? (
        ownedChapters.length > 0 ? (
          <ChapterRows chapters={ownedChapters} />
        ) : null
      ) : (
        <div className="studio-working-grid">
          <div className="studio-main-col">
            <FollowUpQueue
              students={overview.students}
              showClass={overview.classes.length > 1}
            />

            <section className="studio-section" aria-labelledby="classes-heading">
              <div className="studio-section-head">
                <h2 id="classes-heading">Classes</h2>
                <button
                  type="button"
                  className="button button-ghost button-small"
                  onClick={openCreate}
                >
                  <Plus size={16} aria-hidden="true" />
                  New class
                </button>
              </div>
              <div className="studio-class-list">
                {overview.classes.map((classroom) => (
                  <article key={classroom.id} className="studio-class-sheet">
                    <div className="studio-class-title">
                      <h3>{classroom.name}</h3>
                      <p>
                        {classroom.class_level}, {classroom.subject}
                      </p>
                    </div>
                    <p className="studio-class-facts">
                      <span>
                        {classroom.student_count} {plural(classroom.student_count, 'student')}
                      </span>
                      <span>
                        {classroom.sessions_total} {plural(classroom.sessions_total, 'recitation')}
                      </span>
                      <span>
                        {classroom.active_assignments} active{' '}
                        {plural(classroom.active_assignments, 'assignment')}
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
                      <Link to={`/teacher/classes/${classroom.id}`} className="studio-text-link">
                        Open
                      </Link>
                    </div>
                  </article>
                ))}
              </div>
            </section>

            <ChapterRows chapters={ownedChapters} />
          </div>

          <div className="studio-side-col">
            <section className="studio-section" aria-labelledby="recent-heading">
              <div className="studio-section-head">
                <h2 id="recent-heading">Recent recitations</h2>
              </div>
              <SessionList
                sessions={overview.recent_sessions.slice(0, 3)}
                emptyCopy="No recitation has been saved yet. When a student finishes a chapter, it appears here with the recording and transcript."
              />
            </section>
          </div>
        </div>
      )}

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
              <span className="ink-select-wrap">
                <select className="ink-select"
                value={classLevel}
                onChange={(event) => setClassLevel(event.target.value)}
              >
                {CLASS_LEVELS.map((level) => (
                  <option key={level} value={level}>
                    {level}
                  </option>
                ))}
              </select>
                <ChevronDown size={16} aria-hidden="true" className="ink-select-chevron" />
              </span>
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
          <FormError>{formError}</FormError>
          <p className="muted small-note">
            We make a code and a link as soon as the class exists. You can share either one.
          </p>
        </div>
      </Modal>
    </div>
  );
}
