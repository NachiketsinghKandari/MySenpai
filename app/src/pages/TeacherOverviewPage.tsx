import { useMemo, useState } from 'react';
import {
  ArrowRight,
  BarChart3,
  BookOpenCheck,
  CalendarDays,
  Check,
  CheckCircle2,
  ClipboardCopy,
  Clock3,
  FileText,
  GraduationCap,
  Plus,
  Settings2,
  Sparkles,
  UserPlus,
  Users,
} from 'lucide-react';
import { Link } from '../lib/router';
import {
  classAverage,
  getStore,
  percent,
  sortedAttempts,
  toggleAssignment,
  useStore,
} from '../lib/store';
import { useToast } from '../components/Toast';
import { CreateClassModal, AddStudentModal, AssignTestModal } from '../components/TeacherModals';
import { copyToClipboard } from '../lib/clipboard';

interface TeacherOverviewPageProps {
  onOpenProfile: () => void;
}

function dateLabel(iso: string): string {
  return new Intl.DateTimeFormat('en-IN', { day: 'numeric', month: 'short', timeZone: 'Asia/Kolkata' }).format(new Date(iso));
}

function classInitial(name: string): string {
  return name.trim().slice(0, 1).toUpperCase();
}

export function TeacherOverviewPage({ onOpenProfile }: TeacherOverviewPageProps) {
  const store = useStore();
  const toast = useToast();
  const [createClassOpen, setCreateClassOpen] = useState(false);
  const [addStudentOpen, setAddStudentOpen] = useState(false);
  const [assignOpen, setAssignOpen] = useState(false);
  const [presetMaterialId, setPresetMaterialId] = useState<string | undefined>(undefined);

  const assignmentIds = useMemo(() => new Set(store.assignments.map((assignment) => assignment.id)), [store.assignments]);
  const studentIds = useMemo(() => new Set(store.students.map((student) => student.id)), [store.students]);
  const submissions = useMemo(
    () =>
      sortedAttempts(
        store.attempts.filter(
          (attempt) =>
            attempt.status === 'completed' &&
            Boolean(attempt.assignmentId) &&
            assignmentIds.has(attempt.assignmentId ?? '') &&
            studentIds.has(attempt.studentId),
        ),
      ),
    [store.attempts, assignmentIds, studentIds],
  );
  const activeAssignments = store.assignments.filter((assignment) => assignment.active);
  const uniqueSubmitters = new Set(submissions.map((attempt) => attempt.studentId)).size;
  const markedAverage = submissions.length
    ? Math.round(
        submissions.reduce((sum, attempt) => sum + percent(attempt.score, attempt.total), 0) /
          submissions.length,
      )
    : null;

  const materialById = new Map(store.materials.map((material) => [material.id, material]));
  const classroomById = new Map(store.classrooms.map((classroom) => [classroom.id, classroom]));
  const studentById = new Map(store.students.map((student) => [student.id, student]));
  const thisWeek = submissions.filter((attempt) => {
    if (!attempt.completedAt) return false;
    return Date.now() - new Date(attempt.completedAt).getTime() < 7 * 86400000;
  }).length;

  function openAssign(materialId?: string) {
    setPresetMaterialId(materialId);
    setAssignOpen(true);
  }

  async function copyCode(code: string) {
    const copied = await copyToClipboard(code);
    toast(copied ? `Join code ${code} copied.` : `Join code: ${code}`, copied ? 'success' : 'info');
  }

  return (
    <div className="page teacher-page">
      <section className="teacher-hero">
        <div>
          <p className="eyebrow">
            <GraduationCap size={16} /> Meera&apos;s teacher studio
          </p>
          <h1>
            Calm oversight, <span className="highlighter">real listening.</span>
          </h1>
          <p className="teacher-lead">
            See who spoke, how the ideas landed, and which class needs a nudge. Everything here is
            local to this browser.
          </p>
          <div className="teacher-hero-actions">
            <button type="button" className="button button-primary" onClick={() => setCreateClassOpen(true)}>
              <Plus size={18} /> Create class
            </button>
            <button type="button" className="button button-secondary" onClick={() => openAssign()}>
              <BookOpenCheck size={18} /> Assign oral test
            </button>
            <button type="button" className="button button-ghost" onClick={() => setAddStudentOpen(true)}>
              <UserPlus size={18} /> Add student
            </button>
          </div>
        </div>
        <div className="teacher-date-card">
          <span className="teacher-date-day">
            {new Intl.DateTimeFormat('en-IN', { weekday: 'long', timeZone: 'Asia/Kolkata' }).format(new Date())}
          </span>
          <strong>{new Intl.DateTimeFormat('en-IN', { day: 'numeric', month: 'long', timeZone: 'Asia/Kolkata' }).format(new Date())}</strong>
          <p>{activeAssignments.length} active oral test{activeAssignments.length === 1 ? '' : 's'}</p>
          <div className="teacher-date-mark" aria-hidden="true">
            📚
          </div>
        </div>
      </section>

      <div className="browser-honesty-note">
        <Sparkles size={17} />
        <p>
          <strong>Single-browser prototype.</strong> Aarav&apos;s submissions appear here instantly
          because you share this saved browser. No real notification is sent to a teacher.
        </p>
        <button type="button" className="text-button" onClick={onOpenProfile}>
          <Settings2 size={15} /> Profile & settings
        </button>
      </div>

      <section className="teacher-stats" aria-label="Studio summary">
        <div className="teacher-stat">
          <span className="teacher-stat-icon stat-teal">
            <GraduationCap size={21} />
          </span>
          <div>
            <strong>{store.classrooms.length}</strong>
            <span>Classes</span>
          </div>
        </div>
        <div className="teacher-stat">
          <span className="teacher-stat-icon stat-amber">
            <Users size={21} />
          </span>
          <div>
            <strong>{store.students.length}</strong>
            <span>Students</span>
          </div>
        </div>
        <div className="teacher-stat">
          <span className="teacher-stat-icon stat-sage">
            <BookOpenCheck size={21} />
          </span>
          <div>
            <strong>{activeAssignments.length}</strong>
            <span>Active tests</span>
          </div>
        </div>
        <div className="teacher-stat">
          <span className="teacher-stat-icon stat-coral">
            <CheckCircle2 size={21} />
          </span>
          <div>
            <strong>{uniqueSubmitters}</strong>
            <span>Recent submitters</span>
          </div>
        </div>
        <div className="teacher-stat">
          <span className="teacher-stat-icon stat-teal">
            <BarChart3 size={21} />
          </span>
          <div>
            <strong>{markedAverage === null ? '—' : `${markedAverage}%`}</strong>
            <span>Average mark</span>
          </div>
        </div>
      </section>

      <div className="teacher-grid">
        <section className="teacher-main">
          <section className="teacher-section" aria-labelledby="classes-heading">
            <div className="teacher-section-head">
              <div>
                <p className="eyebrow">Your rooms</p>
                <h2 id="classes-heading">Classes</h2>
              </div>
              <button type="button" className="button button-ghost button-small" onClick={() => setCreateClassOpen(true)}>
                <Plus size={16} /> New class
              </button>
            </div>
            <div className="class-grid">
              {store.classrooms.map((classroom, index) => {
                const average = classAverage(
                  sortedAttempts(
                    store.attempts.filter((attempt) => {
                      const assignment = store.assignments.find(
                        (candidate) => candidate.id === attempt.assignmentId,
                      );
                      return (
                        attempt.status === 'completed' &&
                        assignment?.classroomId === classroom.id &&
                        classroom.studentIds.includes(attempt.studentId)
                      );
                    }),
                  ),
                );
                const activeCount = activeAssignments.filter(
                  (assignment) => assignment.classroomId === classroom.id,
                ).length;
                return (
                  <article key={classroom.id} className={`class-card tone-card-${index % 4}`}>
                    <div className="class-card-top">
                      <span className="class-avatar">{classInitial(classroom.name)}</span>
                      <div className="class-name">
                        <h3>{classroom.name}</h3>
                        <p>
                          {classroom.className} · {classroom.subject}
                        </p>
                      </div>
                      <Link to={`/teacher/classes/${classroom.id}`} className="round-link" aria-label={`Open ${classroom.name}`}>
                        <ArrowRight size={17} />
                      </Link>
                    </div>
                    <div className="class-card-stats">
                      <span>
                        <Users size={15} /> {classroom.studentIds.length} students
                      </span>
                      <span>
                        <BookOpenCheck size={15} /> {activeCount} active
                      </span>
                    </div>
                    <div className="class-average-row">
                      <span>Class average</span>
                      <strong>{average === null ? 'No marked work yet' : `${average}%`}</strong>
                    </div>
                    <div className="average-track">
                      <span style={{ width: `${average ?? 0}%` }} />
                    </div>
                    <div className="class-card-footer">
                      <button type="button" className="join-code" onClick={() => void copyCode(classroom.joinCode)}>
                        <ClipboardCopy size={14} />
                        {classroom.joinCode}
                      </button>
                      <Link to={`/teacher/classes/${classroom.id}`} className="text-link">
                        Open class <ArrowRight size={14} />
                      </Link>
                    </div>
                  </article>
                );
              })}
            </div>
          </section>

          <section className="teacher-section" aria-labelledby="assignments-heading">
            <div className="teacher-section-head">
              <div>
                <p className="eyebrow">Assignments</p>
                <h2 id="assignments-heading">Oral tests</h2>
              </div>
              <button type="button" className="button button-primary button-small" onClick={() => openAssign()}>
                <Plus size={16} /> Assign test
              </button>
            </div>
            {store.assignments.length === 0 ? (
              <div className="teacher-empty">
                <CalendarDays size={25} />
                <div>
                  <h3>No oral tests yet</h3>
                  <p>Assign the seeded Nutrition in Plants chapter to start the demo loop.</p>
                </div>
                <button type="button" className="button button-secondary button-small" onClick={() => openAssign()}>
                  Assign a test
                </button>
              </div>
            ) : (
              <div className="assignment-list">
                {store.assignments.map((assignment) => {
                  const classroom = classroomById.get(assignment.classroomId);
                  const material = materialById.get(assignment.materialId);
                  if (!classroom || !material) return null;
                  const assignmentSubmissions = submissions.filter(
                    (attempt) => attempt.assignmentId === assignment.id,
                  );
                  const submittedStudents = new Set(assignmentSubmissions.map((attempt) => attempt.studentId)).size;
                  const average = classAverage(assignmentSubmissions);
                  return (
                    <article
                      key={assignment.id}
                      className={`teacher-assignment-row ${assignment.active ? 'is-active' : 'is-closed'}`}
                    >
                      <span className={`assignment-status-dot ${assignment.active ? 'is-active' : ''}`} />
                      <div className="teacher-assignment-copy">
                        <div className="teacher-assignment-title">
                          <h3>{assignment.title}</h3>
                          <span className={`status-pill ${assignment.active ? 'status-active' : 'status-closed'}`}>
                            {assignment.active ? 'Active' : 'Closed'}
                          </span>
                        </div>
                        <p>
                          {classroom.name} · {material.questions.length} questions · {material.questions.length * 10} marks
                        </p>
                        <div className="assignment-metrics">
                          <span>
                            <Users size={14} /> {submittedStudents}/{classroom.studentIds.length} submitted
                          </span>
                          <span>
                            <BarChart3 size={14} /> {average === null ? 'No marks yet' : `${average}% average`}
                          </span>
                          <span>
                            <CalendarDays size={14} /> Assigned {dateLabel(assignment.createdAt)}
                          </span>
                        </div>
                      </div>
                      <div className="teacher-assignment-actions">
                        <Link to={`/teacher/classes/${classroom.id}`} className="button button-ghost button-small">
                          View class
                        </Link>
                        <button
                          type="button"
                          className="button button-secondary button-small"
                          onClick={() => {
                            toggleAssignment(assignment.id);
                            toast(
                              assignment.active
                                ? 'Assignment closed. Existing submissions stay visible.'
                                : 'Assignment reopened for submissions.',
                              'info',
                            );
                          }}
                        >
                          {assignment.active ? 'Close test' : 'Reopen'}
                        </button>
                      </div>
                    </article>
                  );
                })}
              </div>
            )}
          </section>

          <section className="teacher-section" aria-labelledby="materials-heading">
            <div className="teacher-section-head">
              <div>
                <p className="eyebrow">Materials</p>
                <h2 id="materials-heading">Question sets</h2>
              </div>
              <span className="soft-note">{store.materials.length} saved</span>
            </div>
            <div className="materials-list">
              {store.materials.map((material) => (
                <article key={material.id} className="material-row">
                  <span className="material-emoji">{material.emoji}</span>
                  <div>
                    <h3>{material.title}</h3>
                    <p>
                      {material.classLevel} · {material.subject} · {material.questions.length} questions ·{' '}
                      {material.source === 'seed' ? 'Demo chapter' : 'From notes'}
                    </p>
                  </div>
                  <button
                    type="button"
                    className="button button-secondary button-small"
                    onClick={() => openAssign(material.id)}
                  >
                    Assign
                  </button>
                </article>
              ))}
            </div>
          </section>

          <section className="teacher-section" aria-labelledby="submissions-heading">
            <div className="teacher-section-head">
              <div>
                <p className="eyebrow">Reports</p>
                <h2 id="submissions-heading">Recent submissions</h2>
              </div>
              <span className="soft-note">{thisWeek} this week</span>
            </div>
            {submissions.length === 0 ? (
              <div className="teacher-empty">
                <FileText size={25} />
                <div>
                  <h3>No submissions yet</h3>
                  <p>When Aarav finishes an assigned oral test, it appears here immediately.</p>
                </div>
              </div>
            ) : (
              <div className="submissions-table-wrap">
                <table className="submissions-table">
                  <thead>
                    <tr>
                      <th>Student</th>
                      <th>Class</th>
                      <th>Test</th>
                      <th>Score</th>
                      <th>Submitted</th>
                      <th aria-label="Actions" />
                    </tr>
                  </thead>
                  <tbody>
                    {submissions.slice(0, 8).map((attempt) => {
                      const student = studentById.get(attempt.studentId);
                      const classroom = classroomById.get(
                        store.assignments.find((assignment) => assignment.id === attempt.assignmentId)?.classroomId ?? '',
                      );
                      const material = materialById.get(attempt.materialId);
                      if (!student || !material) return null;
                      const pct = percent(attempt.score, attempt.total);
                      return (
                        <tr key={attempt.id}>
                          <td>
                            <div className="student-cell">
                              <span className={`avatar avatar-tiny avatar-${student.avatarTone}`}>
                                {student.name.slice(0, 1)}
                              </span>
                              <strong>{student.name}</strong>
                            </div>
                          </td>
                          <td>{classroom?.name ?? '—'}</td>
                          <td className="table-test-name">{material.title}</td>
                          <td>
                            <span className={`score-chip ${pct >= 75 ? 'score-good' : pct >= 50 ? 'score-mid' : 'score-low'}`}>
                              {attempt.score}/{attempt.total}
                            </span>
                          </td>
                          <td>
                            <span className="muted">
                              {attempt.completedAt ? dateLabel(attempt.completedAt) : '—'}
                            </span>
                          </td>
                          <td>
                            <Link to={`/report/${attempt.id}`} className="table-link">
                              View <ArrowRight size={14} />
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
        </section>

        <aside className="teacher-side">
          <section className="teacher-side-card quick-actions-card">
            <div className="teacher-section-head">
              <div>
                <p className="eyebrow">Quick actions</p>
                <h2>Start here</h2>
              </div>
              <Clock3 size={19} className="muted" />
            </div>
            <button type="button" className="quick-action" onClick={() => setCreateClassOpen(true)}>
              <span className="quick-icon quick-teal">
                <Plus size={19} />
              </span>
              <span>
                <strong>Create a class</strong>
                <small>Generate a join code and roster</small>
              </span>
              <ArrowRight size={17} />
            </button>
            <button type="button" className="quick-action" onClick={() => openAssign()}>
              <span className="quick-icon quick-amber">
                <BookOpenCheck size={19} />
              </span>
              <span>
                <strong>Assign a chapter</strong>
                <small>Send an oral test to a class</small>
              </span>
              <ArrowRight size={17} />
            </button>
            <button type="button" className="quick-action" onClick={() => setAddStudentOpen(true)}>
              <span className="quick-icon quick-sage">
                <UserPlus size={19} />
              </span>
              <span>
                <strong>Add a student</strong>
                <small>Grow the roster in this browser</small>
              </span>
              <ArrowRight size={17} />
            </button>
          </section>

          <section className="teacher-side-card">
            <p className="eyebrow">Class pulse</p>
            <h2>Where to look next</h2>
            {store.classrooms.map((classroom) => {
              const classSubmissions = submissions.filter((attempt) => {
                const assignment = store.assignments.find(
                  (candidate) => candidate.id === attempt.assignmentId,
                );
                return assignment?.classroomId === classroom.id;
              });
              const average = classAverage(classSubmissions);
              const waiting = classroom.studentIds.length - new Set(classSubmissions.map((attempt) => attempt.studentId)).size;
              return (
                <div key={classroom.id} className="pulse-row">
                  <div className="pulse-row-head">
                    <strong>{classroom.name}</strong>
                    <span>{average === null ? '—' : `${average}%`}</span>
                  </div>
                  <div className="pulse-track">
                    <span style={{ width: `${average ?? 0}%` }} />
                  </div>
                  <p>{waiting > 0 ? `${waiting} student${waiting === 1 ? '' : 's'} yet to submit` : 'Everyone has submitted'}</p>
                </div>
              );
            })}
          </section>

          <section className="teacher-side-card teacher-note-card">
            <span className="teacher-note-emoji" aria-hidden="true">
              🍵
            </span>
            <p className="eyebrow">Small reminder</p>
            <p>
              A low score is a map, not a label. Start feedback with what the child did get right;
              the report already does this.
            </p>
          </section>
        </aside>
      </div>

      <CreateClassModal open={createClassOpen} onClose={() => setCreateClassOpen(false)} />
      <AddStudentModal open={addStudentOpen} onClose={() => setAddStudentOpen(false)} />
      <AssignTestModal
        open={assignOpen}
        onClose={() => {
          setAssignOpen(false);
          setPresetMaterialId(undefined);
        }}
        presetMaterialId={presetMaterialId}
      />
    </div>
  );
}
