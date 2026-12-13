import { messageOf } from '../lib/errors';
import { useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import {
  ArrowLeft,
  ArrowRight,
  CalendarDays,
  ChevronDown,
  ClipboardCopy,
  Headphones,
  UserPlus,
} from 'lucide-react';
import {
  addStudentRequest,
  createAssignmentRequest,
  createInviteRequest,
  removeStudentRequest,
  revokeInviteRequest,
  rotateCodeRequest,
  teacherChaptersRequest,
  updateAssignmentRequest,
  teacherClassRequest,
  type ApiTeacherChapter,
  type TeacherAssignmentSummary,
  type TeacherClassCard,
  type TeacherClassDetail,
} from '../lib/api';
import { Link } from '../lib/router';
import { StudioError, StudioLoading, SessionList } from '../components/StudioBits';
import { TeacherLeaderboard } from '../components/TeacherLeaderboard';
import { FormError } from '../components/FormError';
import { Modal } from '../components/Modal';
import { AssignmentEditModal } from '../components/AssignmentEditModal';
import { copyToClipboard } from '../lib/clipboard';
import { plural } from '../lib/plural';
import { absoluteInviteUrl } from '../lib/join';
import { useToast } from '../components/Toast';
import { formatDateIST, formatRelativeIST } from '../lib/time';

export function TeacherClassPage({ classId }: { classId: string }) {
  const toast = useToast();
  const [detail, setDetail] = useState<TeacherClassDetail | null>(null);
  const [error, setError] = useState('');

  const [inviting, setInviting] = useState(false); const [inviteBusy, setInviteBusy] = useState(false);
  const [inviteError, setInviteError] = useState('');
  const [confirmInvite, setConfirmInvite] = useState<'link' | 'code' | 'revoke' | null>(null);
  const [studentEmail, setStudentEmail] = useState('');

  const [assigning, setAssigning] = useState(false);
  const [assignBusy, setAssignBusy] = useState(false);
  const [assignError, setAssignError] = useState('');
  const [chapters, setChapters] = useState<ApiTeacherChapter[]>([]);
  const [chapterId, setChapterId] = useState('');
  const [assignTitle, setAssignTitle] = useState('');
  const [dueDate, setDueDate] = useState('');

  const [editingAssignment, setEditingAssignment] = useState<TeacherAssignmentSummary | null>(null); const [editTitle, setEditTitle] = useState('');
  const [editDueDate, setEditDueDate] = useState('');
  const [editActive, setEditActive] = useState(true);
  const [editBusy, setEditBusy] = useState(false);
  const [editError, setEditError] = useState('');

  const [confirmRemove, setConfirmRemove] = useState<string | null>(null);
  const [removing, setRemoving] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    teacherClassRequest(classId)
      .then((result) => {
        if (!cancelled) setDetail(result);
      })
      .catch((err) => {
        if (!cancelled) {
          setError(messageOf(err, 'Could not open the class.'));
        }
      });
    return () => {
      cancelled = true;
    };
  }, [classId]);

  async function refresh() {
    try {
      setDetail(await teacherClassRequest(classId));
    } catch {
      // The page keeps the last good payload; the next action will retry.
    }
  }

  function patchClassroom(patch: Partial<TeacherClassCard>) {
    setDetail((current) =>
      current
        ? { ...current, classroom: { ...current.classroom, ...patch } }
        : current,
    );
  }

  async function copyText(value: string, label: string) {
    const copied = await copyToClipboard(value);
    toast(copied ? `${label} copied.` : value, copied ? 'success' : 'info');
  }

  async function copyInviteLink() {
    if (!detail?.classroom.invite_path) return;
    await copyText(
      absoluteInviteUrl(detail.classroom.invite_path),
      'Invite link',
    );
  }

  async function newInvite() {
    setInviteBusy(true);
    setInviteError('');
    try {
      const result = await createInviteRequest(classId);
      patchClassroom({
        join_code: result.join_code,
        invite_path: result.invite_path,
        invite_expires_at: result.invite_expires_at,
      });
      toast('New invite link ready.');
    } catch (err) {
      setInviteError(
        messageOf(err, 'Could not make an invite link.'),
      );
    } finally {
      setInviteBusy(false);
    }
  }

  async function revokeInvite() {
    setInviteBusy(true);
    setInviteError('');
    try {
      const result = await revokeInviteRequest(classId);
      patchClassroom({
        join_code: result.join_code,
        invite_path: result.invite_path,
        invite_expires_at: result.invite_expires_at,
      });
      toast('Invite link revoked.', 'info');
    } catch (err) {
      setInviteError(
        messageOf(err, 'Could not revoke the link.'),
      );
    } finally {
      setInviteBusy(false);
    }
  }

  async function rotateCode() {
    setInviteBusy(true);
    setInviteError('');
    try {
      const result = await rotateCodeRequest(classId);
      patchClassroom({ join_code: result.join_code });
      toast('New class code ready.');
    } catch (err) {
      setInviteError(
        messageOf(err, 'Could not make a new code.'),
      );
    } finally {
      setInviteBusy(false);
    }
  }

  function runConfirmedInvite() {
    const action = confirmInvite;
    setConfirmInvite(null);
    if (action === 'link') void newInvite();
    else if (action === 'code') void rotateCode();
    else if (action === 'revoke') void revokeInvite();
  }

  async function addStudent(event: FormEvent) {
    event.preventDefault();
    setInviteBusy(true);
    setInviteError('');
    try {
      await addStudentRequest(classId, studentEmail.trim());
      setStudentEmail('');
      await refresh();
      toast('Student added to this class.');
    } catch (err) {
      setInviteError(
        messageOf(err, 'Could not add that student.'),
      );
    } finally {
      setInviteBusy(false);
    }
  }

  async function removeStudent(studentId: string) {
    setRemoving(studentId);
    try {
      await removeStudentRequest(classId, studentId);
      setConfirmRemove(null);
      await refresh();
      toast('Student removed from this class.', 'info');
    } catch (err) {
      toast(
        messageOf(err, 'Could not remove the student.'),
        'error',
      );
    } finally {
      setRemoving(null);
    }
  }

  async function openAssign() {
    setAssigning(true);
    setAssignError('');
    setAssignBusy(true);
    try {
      const list = await teacherChaptersRequest();
      setChapters(list);
      setChapterId((current) => current || list[0]?.id || '');
    } catch (err) {
      setAssignError(
        messageOf(err, 'Could not load your chapters.'),
      );
    } finally {
      setAssignBusy(false);
    }
  }

  async function setAssignment() {
    if (!chapterId) return;
    setAssignBusy(true);
    setAssignError('');
    try {
      await createAssignmentRequest(classId, {
        chapter_id: chapterId,
        title: assignTitle.trim() || null,
        due_at: dueDate ? `${dueDate}T23:59:00+05:30` : null,
      });
      setAssigning(false);
      setAssignTitle('');
      setDueDate('');
      await refresh();
      toast('Assignment set.');
    } catch (err) {
      setAssignError(
        messageOf(err, 'Could not set the assignment.'),
      );
    } finally {
      setAssignBusy(false);
    }
  }

  function openEditAssignment(assignment: TeacherAssignmentSummary) {
    setEditingAssignment(assignment);
    setEditTitle(assignment.title);
    setEditDueDate(
      assignment.due_at
        ? new Date(assignment.due_at).toLocaleDateString('en-CA', {
            timeZone: 'Asia/Kolkata',
          })
        : '',
    );
    setEditActive(assignment.active);
    setEditError('');
  }

  async function saveAssignmentEdit() {
    if (!editingAssignment) return;
    setEditBusy(true);
    setEditError('');
    try {
      await updateAssignmentRequest(editingAssignment.id, {
        title: editTitle.trim(),
        due_at: editDueDate ? `${editDueDate}T23:59:00+05:30` : null,
        active: editActive,
      });
      setEditingAssignment(null);
      await refresh();
      toast('Assignment saved.');
    } catch (err) {
      setEditError(messageOf(err, 'Could not save the assignment.'));
    } finally {
      setEditBusy(false);
    }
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
  const inviteUrl = classroom.invite_path
    ? absoluteInviteUrl(classroom.invite_path)
    : '';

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
            {classroom.student_count} {plural(classroom.student_count, 'student')},{' '}
            {classroom.sessions_total} {plural(classroom.sessions_total, 'recitation')},{' '}
            {classroom.active_assignments} active {plural(classroom.active_assignments, 'assignment')}
          </p>
          <div className="studio-hero-actions">
            <button
              type="button"
              className="studio-join-code"
              onClick={() => void copyText(classroom.join_code, 'Join code')}
            >
              <ClipboardCopy size={14} aria-hidden="true" />
              {classroom.join_code}
            </button>
            <button
              type="button"
              className="button button-ghost button-small"
              onClick={() => {
                setInviteError('');
                setInviting(true);
              }}
            >
              <UserPlus size={16} aria-hidden="true" />
              Invite students
            </button>
          </div>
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

      {students.length > 0 && <TeacherLeaderboard students={students} />}

      <section className="studio-section" aria-labelledby="roster-heading">
        <div className="studio-section-head">
          <h2 id="roster-heading">Students</h2>
          <span className="soft-note">{students.length} on the roster</span>
        </div>
        {students.length === 0 ? (
          <p className="studio-empty">
            No student has joined this class yet. Share the code,{' '}
            {classroom.join_code}, or the invite link when they sign in.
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
                  <th scope="col">
                    <span className="sr-only">Remove from class</span>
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
                              {student.sessions_total} {plural(student.sessions_total, 'recitation')}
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
                      <td>
                        {confirmRemove === student.id ? (
                          <span className="studio-confirm">
                            <button
                              type="button"
                              className="button button-danger button-small"
                              onClick={() => void removeStudent(student.id)}
                              disabled={removing === student.id}
                            >
                              {removing === student.id ? 'Removing…' : 'Remove'}
                            </button>
                            <button
                              type="button"
                              className="button button-ghost button-small"
                              onClick={() => setConfirmRemove(null)}
                              disabled={removing === student.id}
                            >
                              Keep
                            </button>
                          </span>
                        ) : (
                          <button
                            type="button"
                            className="button button-quiet button-small"
                            onClick={() => setConfirmRemove(student.id)}
                          >
                            Remove
                          </button>
                        )}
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
          <button
            type="button"
            className="button button-ghost button-small"
            onClick={() => void openAssign()}
          >
            Set an assignment
          </button>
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
                <button
                  type="button"
                  className="button button-quiet button-small"
                  onClick={() => openEditAssignment(assignment)}
                  aria-label={`Edit assignment ${assignment.title}`}
                >
                  Edit
                </button>
              </article>
            ))}
          </div>
        )}
      </section>

      <details className="studio-fold">
        <summary className="studio-fold-summary">
          <span className="studio-fold-title">Recitations</span>
          <span className="studio-fold-meta">
            {recent_sessions.length} most recent,{' '}
            {classroom.sessions_total} in this class
            <ChevronDown
              size={18}
              className="studio-fold-chevron"
              aria-hidden="true"
            />
          </span>
        </summary>
        <div className="studio-fold-body studio-history-scroll" tabIndex={0}>
          <SessionList
            sessions={recent_sessions}
            emptyCopy="No recitation has been saved in this class yet."
          />
        </div>
      </details>

      <Modal
        open={inviting}
        onClose={() => setInviting(false)}
        title="Invite students"
        footer={
          <button
            type="button"
            className="button button-ghost"
            onClick={() => setInviting(false)}
          >
            Done
          </button>
        }
      >
        <div className="modal-form">
          <p className="muted">
            A student can join with the code or the link. Both take them to this
            class.
          </p>

          <label className="field">
            <span>Class code</span>
            <div className="copy-row">
              <input readOnly value={classroom.join_code} />
              <button
                type="button"
                className="button button-secondary"
                onClick={() => void copyText(classroom.join_code, 'Class code')}
              >
                Copy
              </button>
            </div>
          </label>

          <label className="field">
            <span>Invite link</span>
            <div className="copy-row">
              <input
                readOnly
                value={inviteUrl}
                placeholder="No link right now"
                onFocus={(event) => event.currentTarget.select()}
              />
              <button
                type="button"
                className="button button-secondary"
                onClick={() => void copyInviteLink()}
                disabled={!inviteUrl}
              >
                Copy
              </button>
            </div>
          </label>

          <p className="muted small-note">
            {classroom.invite_expires_at
              ? `This link expires ${formatDateIST(classroom.invite_expires_at)}.`
              : 'This link does not expire. Revoke it if it spreads.'}
          </p>

          {confirmInvite && (
            <p className="muted small-note">
              {confirmInvite === 'code'
                ? 'The old class code stops working immediately.'
                : 'The current invite link stops working immediately.'}
            </p>
          )}

          <div className="modal-actions-row">
            {confirmInvite ? (
              <>
                <button
                  type="button"
                  className={`button button-small ${
                    confirmInvite === 'revoke' ? 'button-danger' : 'button-secondary'
                  }`}
                  onClick={runConfirmedInvite}
                  disabled={inviteBusy}
                >
                  {confirmInvite === 'code'
                    ? 'Make new code'
                    : confirmInvite === 'link'
                      ? 'Make new link'
                      : 'Revoke link'}
                </button>
                <button
                  type="button"
                  className="button button-ghost button-small"
                  onClick={() => setConfirmInvite(null)}
                  disabled={inviteBusy}
                >
                  Keep current
                </button>
              </>
            ) : (
              <>
                <button
                  type="button"
                  className="button button-ghost button-small"
                  onClick={() => setConfirmInvite('link')}
                  disabled={inviteBusy}
                >
                  New link
                </button>
                <button
                  type="button"
                  className="button button-ghost button-small"
                  onClick={() => setConfirmInvite('code')}
                  disabled={inviteBusy}
                >
                  New code
                </button>
                {classroom.invite_path && (
                  <button
                    type="button"
                    className="button button-danger button-small"
                    onClick={() => setConfirmInvite('revoke')}
                    disabled={inviteBusy}
                  >
                    Revoke link
                  </button>
                )}
              </>
            )}
          </div>

          <FormError live>{inviteError}</FormError>

          <hr className="modal-rule" />

          <form className="modal-form" onSubmit={(event) => void addStudent(event)}>
            <label className="field">
              <span>Add a student by email</span>
              <input
                type="email"
                value={studentEmail}
                onChange={(event) => setStudentEmail(event.target.value)}
                placeholder="student@example.com"
                autoComplete="off"
                required
              />
            </label>
            <button
              type="submit"
              className="button button-secondary"
              disabled={inviteBusy || !studentEmail.trim()}
            >
              Add student
            </button>
          </form>
        </div>
      </Modal>

      <Modal
        open={assigning}
        onClose={() => setAssigning(false)}
        title="Set an assignment"
        footer={
          <>
            <button
              type="button"
              className="button button-ghost"
              onClick={() => setAssigning(false)}
            >
              Cancel
            </button>
            <button
              type="button"
              className="button button-primary"
              onClick={() => void setAssignment()}
              disabled={assignBusy || !chapterId}
            >
              {assignBusy ? 'Setting…' : 'Set assignment'}
            </button>
          </>
        }
      >
        <div className="modal-form">
          <label className="field">
            <span>Chapter</span>
            <span className="ink-select-wrap">
              <select className="ink-select"
              value={chapterId}
              onChange={(event) => setChapterId(event.target.value)}
              disabled={assignBusy && chapters.length === 0}
            >
              {chapters.length === 0 && (
                <option value="">
                  {assignBusy ? 'Loading your chapters…' : 'No chapter available'}
                </option>
              )}
              {chapters.map((chapter) => (
                <option key={chapter.id} value={chapter.id}>
                  {chapter.title} ({chapter.question_count} questions)
                </option>
              ))}
            </select>
              <ChevronDown size={16} aria-hidden="true" className="ink-select-chevron" />
            </span>
          </label>

          {chapters.length === 0 && !assignBusy && (
            <p className="muted small-note">
              No chapter yet. <Link to="/teacher/upload" onClick={() => setAssigning(false)}>Add a chapter</Link>.
            </p>
          )}

          <label className="field">
            <span>Title (optional)</span>
            <input
              type="text"
              value={assignTitle}
              onChange={(event) => setAssignTitle(event.target.value)}
              placeholder="Use the chapter title"
              maxLength={180}
            />
          </label>

          <label className="field">
            <span>Due date (optional)</span>
            <input
              type="date"
              value={dueDate}
              onChange={(event) => setDueDate(event.target.value)}
            />
          </label>

          <FormError>{assignError}</FormError>
        </div>
      </Modal>

      <AssignmentEditModal
        assignment={editingAssignment}
        title={editTitle}
        dueDate={editDueDate}
        active={editActive}
        busy={editBusy}
        error={editError}
        onTitleChange={setEditTitle}
        onDueDateChange={setEditDueDate}
        onActiveChange={setEditActive}
        onClose={() => setEditingAssignment(null)}
        onSave={() => void saveAssignmentEdit()}
      />
    </div>
  );
}
