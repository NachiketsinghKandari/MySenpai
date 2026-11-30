import { useState } from 'react';
import {
  ArrowLeft,
  ArrowRight,
  BarChart3,
  BookOpenCheck,
  CalendarDays,
  CheckCircle2,
  ClipboardCopy,
  Clock3,
  FileText,
  GraduationCap,
  Plus,
  Sparkles,
  UserPlus,
  Users,
} from 'lucide-react';
import { Link } from '../lib/router';
import {
  activeAssignmentsForClassroom,
  classAverage,
  getStore,
  percent,
  sortedAttempts,
  toggleAssignment,
  useStore,
} from '../lib/store';
import { AddStudentModal, AssignTestModal } from '../components/TeacherModals';
import { useToast } from '../components/Toast';
import { copyToClipboard } from '../lib/clipboard';

function dateLabel(iso?: string): string {
  if (!iso) return '—';
  return new Intl.DateTimeFormat('en-IN', { day: 'numeric', month: 'short', timeZone: 'Asia/Kolkata' }).format(new Date(iso));
}

export function TeacherClassPage({ classId }: { classId: string }) {
  const store = useStore();
  const toast = useToast();
  const classroom = store.classrooms.find((candidate) => candidate.id === classId);
  const [addStudentOpen, setAddStudentOpen] = useState(false);
  const [assignOpen, setAssignOpen] = useState(false);

  if (!classroom) {
    return (
      <section className="page narrow-page centered-empty">
        <span className="empty-illustration">🏫</span>
        <h1>That class is not here</h1>
        <p className="muted">It may have been reset. Your other classes are still safe.</p>
        <Link to="/teacher" className="button button-primary">
          Back to teacher studio
        </Link>
      </section>
    );
  }

  const students = classroom.studentIds
    .map((id) => store.students.find((student) => student.id === id))
    .filter((student): student is NonNullable<typeof student> => Boolean(student));
  const classAssignments = store.assignments.filter(
    (assignment) => assignment.classroomId === classroom.id,
  );
  const activeAssignments = activeAssignmentsForClassroom(classroom.id);
  const assignmentIds = new Set(classAssignments.map((assignment) => assignment.id));
  const classSubmissions = sortedAttempts(
    store.attempts.filter(
      (attempt) =>
        attempt.status === 'completed' &&
        Boolean(attempt.assignmentId) &&
        assignmentIds.has(attempt.assignmentId ?? '') &&
        classroom.studentIds.includes(attempt.studentId),
    ),
  );
  const average = classAverage(classSubmissions);
  const submittedStudentIds = new Set(classSubmissions.map((attempt) => attempt.studentId));
  const latestByStudent = new Map<string, (typeof classSubmissions)[number]>();
  classSubmissions.forEach((attempt) => {
    if (!latestByStudent.has(attempt.studentId)) latestByStudent.set(attempt.studentId, attempt);
  });
  const materialById = new Map(store.materials.map((material) => [material.id, material]));
  const nextAssignment = activeAssignments[0];

  async function copyCode() {
    const copied = await copyToClipboard(classroom!.joinCode);
    toast(copied ? 'Join code copied. Share it with your class.' : `Join code: ${classroom!.joinCode}`, copied ? 'success' : 'info');
  }

  return (
    <div className="page teacher-class-page">
      <Link to="/teacher" className="back-link">
        <ArrowLeft size={17} /> All classes
      </Link>

      <section className="class-detail-hero">
        <div className="class-detail-title">
          <span className="class-detail-avatar">{classroom.name.slice(0, 1)}</span>
          <div>
            <p className="eyebrow">
              <GraduationCap size={15} /> {classroom.className} · {classroom.subject}
            </p>
            <h1>{classroom.name}</h1>
            <p className="muted">
              {students.length} students · {activeAssignments.length} active oral test
              {activeAssignments.length === 1 ? '' : 's'} · Teacher: {classroom.teacherName}
            </p>
          </div>
        </div>
        <div className="class-detail-actions">
          <button type="button" className="join-code-button" onClick={() => void copyCode()}>
            <span>
              <small>Join code</small>
              <strong>{classroom.joinCode}</strong>
            </span>
            <ClipboardCopy size={17} />
          </button>
          <button type="button" className="button button-secondary button-small" onClick={() => setAddStudentOpen(true)}>
            <UserPlus size={16} /> Add student
          </button>
          <button type="button" className="button button-primary button-small" onClick={() => setAssignOpen(true)}>
            <Plus size={16} /> Assign test
          </button>
        </div>
      </section>

      <section className="class-summary-grid" aria-label="Class summary">
        <div className="class-summary-card">
          <span className="summary-icon stat-teal">
            <Users size={21} />
          </span>
          <div>
            <strong>{students.length}</strong>
            <span>Students on roster</span>
          </div>
        </div>
        <div className="class-summary-card">
          <span className="summary-icon stat-amber">
            <BookOpenCheck size={21} />
          </span>
          <div>
            <strong>{activeAssignments.length}</strong>
            <span>Active oral tests</span>
          </div>
        </div>
        <div className="class-summary-card">
          <span className="summary-icon stat-sage">
            <CheckCircle2 size={21} />
          </span>
          <div>
            <strong>{submittedStudentIds.size}/{students.length}</strong>
            <span>Have submitted</span>
          </div>
        </div>
        <div className="class-summary-card">
          <span className="summary-icon stat-coral">
            <BarChart3 size={21} />
          </span>
          <div>
            <strong>{average === null ? '—' : `${average}%`}</strong>
            <span>Class average</span>
          </div>
        </div>
      </section>

      <div className="class-detail-grid">
        <section className="class-detail-main">
          <section className="teacher-section" aria-labelledby="class-assignments">
            <div className="teacher-section-head">
              <div>
                <p className="eyebrow">Assigned work</p>
                <h2 id="class-assignments">Oral tests</h2>
              </div>
              <button type="button" className="button button-ghost button-small" onClick={() => setAssignOpen(true)}>
                <Plus size={16} /> New
              </button>
            </div>
            {classAssignments.length === 0 ? (
              <div className="teacher-empty">
                <CalendarDays size={25} />
                <div>
                  <h3>No oral tests assigned</h3>
                  <p>Assign Nutrition in Plants or one of your saved study cards.</p>
                </div>
                <button type="button" className="button button-secondary button-small" onClick={() => setAssignOpen(true)}>
                  Assign first test
                </button>
              </div>
            ) : (
              <div className="class-assignment-cards">
                {classAssignments.map((assignment) => {
                  const material = materialById.get(assignment.materialId);
                  const assignmentSubmissions = classSubmissions.filter(
                    (attempt) => attempt.assignmentId === assignment.id,
                  );
                  const submitted = new Set(assignmentSubmissions.map((attempt) => attempt.studentId)).size;
                  const assignmentAverage = classAverage(assignmentSubmissions);
                  return (
                    <article key={assignment.id} className={`class-assignment-card ${assignment.active ? 'is-active' : 'is-closed'}`}>
                      <div className="class-assignment-top">
                        <span className={`status-pill ${assignment.active ? 'status-active' : 'status-closed'}`}>
                          {assignment.active ? 'Active' : 'Closed'}
                        </span>
                        <span className="soft-note">
                          <CalendarDays size={14} /> {dateLabel(assignment.createdAt)}
                        </span>
                      </div>
                      <h3>{assignment.title}</h3>
                      <p className="muted">
                        {material?.classLevel} · {material?.subject} · {material?.questions.length ?? 0} questions ·{' '}
                        {(material?.questions.length ?? 0) * 10} marks
                      </p>
                      <div className="class-assignment-progress">
                        <div className="progress-label">
                          <span>{submitted} of {students.length} submitted</span>
                          <strong>{assignmentAverage === null ? 'No marks' : `${assignmentAverage}% avg`}</strong>
                        </div>
                        <div className="average-track">
                          <span style={{ width: `${students.length ? (submitted / students.length) * 100 : 0}%` }} />
                        </div>
                      </div>
                      <div className="class-assignment-actions">
                        <button
                          type="button"
                          className="button button-ghost button-small"
                          onClick={() => {
                            toggleAssignment(assignment.id);
                            toast(
                              assignment.active ? 'Test closed. Submissions remain.' : 'Test reopened.',
                              'info',
                            );
                          }}
                        >
                          {assignment.active ? 'Close test' : 'Reopen test'}
                        </button>
                        {assignmentSubmissions.slice(0, 1).map((attempt) => (
                          <Link key={attempt.id} to={`/report/${attempt.id}`} className="text-link">
                            Latest report <ArrowRight size={14} />
                          </Link>
                        ))}
                      </div>
                    </article>
                  );
                })}
              </div>
            )}
          </section>

          <section className="teacher-section" aria-labelledby="roster-heading">
            <div className="teacher-section-head">
              <div>
                <p className="eyebrow">Roster</p>
                <h2 id="roster-heading">{students.length} students</h2>
              </div>
              <button type="button" className="button button-ghost button-small" onClick={() => setAddStudentOpen(true)}>
                <UserPlus size={16} /> Add
              </button>
            </div>
            {students.length === 0 ? (
              <div className="teacher-empty">
                <Users size={25} />
                <div>
                  <h3>An empty room</h3>
                  <p>Add your first student to make the class usable.</p>
                </div>
                <button type="button" className="button button-secondary button-small" onClick={() => setAddStudentOpen(true)}>
                  Add student
                </button>
              </div>
            ) : (
              <div className="roster-table-wrap">
                <table className="roster-table">
                  <thead>
                    <tr>
                      <th>Student</th>
                      <th>{nextAssignment ? 'Latest submission' : 'Status'}</th>
                      <th>Last score</th>
                      <th>Report</th>
                    </tr>
                  </thead>
                  <tbody>
                    {students.map((student) => {
                      const latest = latestByStudent.get(student.id);
                      const hasSubmitted = submittedStudentIds.has(student.id);
                      return (
                        <tr key={student.id}>
                          <td>
                            <div className="student-cell">
                              <span className={`avatar avatar-small avatar-${student.avatarTone}`}>
                                {student.name.slice(0, 1)}
                              </span>
                              <div>
                                <strong>{student.name}</strong>
                                <small>{student.id === store.profile.studentId ? 'Student view on this browser' : 'Demo roster'}</small>
                              </div>
                            </div>
                          </td>
                          <td>
                            {latest ? (
                              <span className="submitted-label">
                                <CheckCircle2 size={15} /> Submitted {dateLabel(latest.completedAt)}
                              </span>
                            ) : nextAssignment ? (
                              <span className="waiting-label">
                                <Clock3 size={15} /> Waiting
                              </span>
                            ) : (
                              <span className="muted">No active test</span>
                            )}
                          </td>
                          <td>
                            {latest ? (
                              <span className="score-text">
                                {latest.score}/{latest.total}{' '}
                                <small>{percent(latest.score, latest.total)}%</small>
                              </span>
                            ) : (
                              <span className="muted">—</span>
                            )}
                          </td>
                          <td>
                            {latest ? (
                              <Link to={`/report/${latest.id}`} className="table-link">
                                View <ArrowRight size={14} />
                              </Link>
                            ) : (
                              <span className="muted">—</span>
                            )}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
            {!hasAnyActive(nextAssignment) && students.length > 0 && (
              <p className="table-footnote">
                Students submit through the same browser. There are no real accounts or passwords.
              </p>
            )}
          </section>

          <section className="teacher-section" aria-labelledby="class-submissions">
            <div className="teacher-section-head">
              <div>
                <p className="eyebrow">Reports</p>
                <h2 id="class-submissions">Submissions for this class</h2>
              </div>
              <span className="soft-note">{classSubmissions.length} total</span>
            </div>
            {classSubmissions.length === 0 ? (
              <div className="teacher-empty">
                <FileText size={25} />
                <div>
                  <h3>No reports yet</h3>
                  <p>Submissions appear the moment a student finishes an assigned test.</p>
                </div>
              </div>
            ) : (
              <div className="class-submission-list">
                {classSubmissions.slice(0, 10).map((attempt) => {
                  const student = store.students.find((candidate) => candidate.id === attempt.studentId);
                  const material = materialById.get(attempt.materialId);
                  const pct = percent(attempt.score, attempt.total);
                  return (
                    <article key={attempt.id} className="class-submission-row">
                      <span className={`avatar avatar-small avatar-${student?.avatarTone ?? 'teal'}`}>
                        {student?.name.slice(0, 1) ?? '?'}
                      </span>
                      <div className="submission-name">
                        <strong>{student?.name ?? 'Student'}</strong>
                        <p>
                          {material?.title ?? 'Oral test'} · {dateLabel(attempt.completedAt)}
                        </p>
                      </div>
                      <span className="score-text">
                        {attempt.score}/{attempt.total} <small>{pct}%</small>
                      </span>
                      <Link to={`/report/${attempt.id}`} className="button button-ghost button-small">
                        Open report <ArrowRight size={14} />
                      </Link>
                    </article>
                  );
                })}
              </div>
            )}
          </section>
        </section>

        <aside className="teacher-side">
          <section className="class-average-card">
            <p className="eyebrow">Class average</p>
            <div className="big-average">
              <strong>{average === null ? '—' : `${average}%`}</strong>
              <span>{classSubmissions.length ? `${classSubmissions.length} marked report${classSubmissions.length === 1 ? '' : 's'}` : 'No marked reports yet'}</span>
            </div>
            <div className="average-track large">
              <span style={{ width: `${average ?? 0}%` }} />
            </div>
            <p className="muted">
              Based only on assigned submissions in this browser. Not a standardised score.
            </p>
          </section>

          <section className="teacher-side-card">
            <p className="eyebrow">Join code</p>
            <h2>{classroom.joinCode}</h2>
            <p className="muted">
              A code for the prototype. There is no real login behind it.
            </p>
            <button type="button" className="button button-secondary button-full button-small" onClick={() => void copyCode()}>
              <ClipboardCopy size={16} /> Copy code
            </button>
          </section>

          <section className="teacher-side-card">
            <p className="eyebrow">What to do next</p>
            <h2>{nextAssignment ? 'Watch for the quiet students' : 'Assign a short oral check'}</h2>
            <p className="muted">
              {nextAssignment
                ? `${students.length - submittedStudentIds.size} student${students.length - submittedStudentIds.size === 1 ? '' : 's'} have not submitted yet. A short reminder is enough.`
                : 'Four or five questions is a gentle way to hear what students really understand.'}
            </p>
            {nextAssignment ? (
              <Link to={`/teacher/classes/${classroom.id}`} className="text-link">
                Stay on this roster <ArrowRight size={14} />
              </Link>
            ) : (
              <button type="button" className="button button-primary button-small" onClick={() => setAssignOpen(true)}>
                <Sparkles size={16} /> Assign a test
              </button>
            )}
          </section>
        </aside>
      </div>

      <AddStudentModal
        open={addStudentOpen}
        onClose={() => setAddStudentOpen(false)}
        presetClassId={classroom.id}
      />
      <AssignTestModal
        open={assignOpen}
        onClose={() => setAssignOpen(false)}
        presetClassId={classroom.id}
      />
    </div>
  );
}

function hasAnyActive(assignment: { active: boolean } | undefined): boolean {
  return Boolean(assignment?.active);
}
