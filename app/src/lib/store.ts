import { useSyncExternalStore } from 'react';
import { createSeedStore, AARAV_ID } from '../data/seed';
import type {
  AnswerLanguage,
  Assignment,
  Attempt,
  Classroom,
  ExamLanguage,
  Material,
  OralBuddyStore,
  Profile,
  Student,
} from '../types';

const STORAGE_KEY = 'oral-buddy:v1';
let state: OralBuddyStore = loadStore();
const listeners = new Set<() => void>();

function validStore(value: unknown): value is OralBuddyStore {
  if (!value || typeof value !== 'object') return false;
  const candidate = value as Partial<OralBuddyStore>;
  return (
    candidate.version === 1 &&
    Array.isArray(candidate.materials) &&
    Array.isArray(candidate.attempts) &&
    Array.isArray(candidate.classrooms) &&
    Array.isArray(candidate.assignments) &&
    Array.isArray(candidate.students) &&
    Boolean(candidate.profile)
  );
}

function loadStore(): OralBuddyStore {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (raw) {
      const parsed: unknown = JSON.parse(raw);
      if (validStore(parsed)) return parsed;
    }
  } catch {
    // A corrupted or blocked store should never dead-end the app.
  }
  const seeded = createSeedStore();
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(seeded));
  } catch {
    // The in-memory demo still works when storage is blocked.
  }
  return seeded;
}

function publish(next: OralBuddyStore) {
  state = next;
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
  } catch {
    // Keep the current session usable even if storage quota is exhausted.
  }
  listeners.forEach((listener) => listener());
}

export function getStore(): OralBuddyStore {
  return state;
}

export function subscribeStore(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export function useStore(): OralBuddyStore {
  return useSyncExternalStore(subscribeStore, getStore, getStore);
}

export function makeId(prefix: string): string {
  const suffix =
    typeof crypto !== 'undefined' && 'randomUUID' in crypto
      ? crypto.randomUUID()
      : `${Date.now()}-${Math.random().toString(16).slice(2)}`;
  return `${prefix}-${suffix}`;
}

export function getMaterial(materialId: string | undefined): Material | undefined {
  return state.materials.find((material) => material.id === materialId);
}

export function addMaterial(material: Material): void {
  publish({ ...state, materials: [material, ...state.materials] });
}

export function getAttempt(attemptId: string | undefined): Attempt | undefined {
  return state.attempts.find((attempt) => attempt.id === attemptId);
}

export function getActiveAttempt(materialId: string): Attempt | undefined {
  return state.attempts.find(
    (attempt) =>
      attempt.materialId === materialId &&
      attempt.studentId === state.profile.studentId &&
      attempt.status === 'active',
  );
}

export function getStudent(studentId: string): Student | undefined {
  return state.students.find((student) => student.id === studentId);
}

export function getCurrentStudent(): Student {
  return getStudent(state.profile.studentId) ?? state.students.find((student) => student.id === AARAV_ID) ?? state.students[0];
}

export function getCurrentClassroom(): Classroom | undefined {
  return state.classrooms.find((classroom) => classroom.id === getCurrentStudent().classroomId);
}

export function createAttempt(
  material: Material,
  questionIds: string[],
  language: ExamLanguage,
  answerLanguage: AnswerLanguage,
  assignmentId?: string | null,
): Attempt {
  const attempt: Attempt = {
    id: makeId('attempt'),
    studentId: state.profile.studentId,
    materialId: material.id,
    assignmentId: assignmentId ?? null,
    status: 'active',
    startedAt: new Date().toISOString(),
    answers: [],
    questionIds,
    currentIndex: 0,
    language,
    answerLanguage,
    score: 0,
    total: questionIds.length * 10,
  };
  publish({ ...state, attempts: [attempt, ...state.attempts] });
  return attempt;
}

export function updateAttempt(attempt: Attempt): void {
  publish({
    ...state,
    attempts: state.attempts.map((candidate) => (candidate.id === attempt.id ? attempt : candidate)),
  });
}

export function completeAttempt(attempt: Attempt): void {
  const score = attempt.answers.reduce((sum, answer) => sum + answer.score, 0);
  const completed: Attempt = {
    ...attempt,
    status: 'completed',
    completedAt: new Date().toISOString(),
    score,
    total: attempt.questionIds.length * 10,
  };
  publish({
    ...state,
    attempts: state.attempts.map((candidate) => (candidate.id === attempt.id ? completed : candidate)),
    profile: { ...state.profile, xp: state.profile.xp + Math.max(10, score * 2) },
  });
}

export function updateProfile(patch: Partial<Profile>): void {
  publish({ ...state, profile: { ...state.profile, ...patch } });
}

export function addClassroom(name: string, className: string, subject: string): Classroom {
  const letters = subject.replace(/[^a-z]/gi, '').slice(0, 3).toUpperCase() || 'CLS';
  const number = state.classrooms.length + 1;
  const classroom: Classroom = {
    id: makeId('class'),
    name,
    className,
    subject,
    joinCode: `${letters}-${className.replace(/\D/g, '') || number}-${String(number).padStart(2, '0')}`,
    studentIds: [],
    teacherName: state.profile.teacherName,
  };
  publish({ ...state, classrooms: [...state.classrooms, classroom] });
  return classroom;
}

export function addStudent(classroomId: string, name: string): Student | null {
  if (!name.trim()) return null;
  const tones = ['teal', 'amber', 'coral', 'sage'];
  const student: Student = {
    id: makeId('student'),
    name: name.trim(),
    classroomId,
    avatarTone: tones[state.students.length % tones.length],
  };
  const classrooms = state.classrooms.map((classroom) =>
    classroom.id === classroomId
      ? { ...classroom, studentIds: [...classroom.studentIds, student.id] }
      : classroom,
  );
  publish({ ...state, students: [...state.students, student], classrooms });
  return student;
}

export function assignMaterial(
  classroomId: string,
  materialId: string,
  title: string,
  instructions: string,
): Assignment | null {
  const material = getMaterial(materialId);
  const classroom = state.classrooms.find((candidate) => candidate.id === classroomId);
  if (!material || !classroom) return null;
  const assignment: Assignment = {
    id: makeId('assignment'),
    classroomId,
    materialId,
    title: title.trim() || `${material.title} · oral check`,
    instructions:
      instructions.trim() || 'Answer in your own words. You can use the hint or type your answer.',
    createdAt: new Date().toISOString(),
    active: true,
  };
  publish({ ...state, assignments: [assignment, ...state.assignments] });
  return assignment;
}

export function toggleAssignment(assignmentId: string): void {
  publish({
    ...state,
    assignments: state.assignments.map((assignment) =>
      assignment.id === assignmentId ? { ...assignment, active: !assignment.active } : assignment,
    ),
  });
}

export function resetDemo(): void {
  const next = createSeedStore();
  publish(next);
}

export function sortedAttempts(attempts: Attempt[] = state.attempts): Attempt[] {
  return [...attempts].sort((a, b) => {
    const aTime = a.completedAt ?? a.startedAt;
    const bTime = b.completedAt ?? b.startedAt;
    return bTime.localeCompare(aTime);
  });
}

export function attemptsForClassroom(classroom: Classroom): Attempt[] {
  const assignmentIds = new Set(
    state.assignments.filter((assignment) => assignment.classroomId === classroom.id).map((assignment) => assignment.id),
  );
  const studentIds = new Set(classroom.studentIds);
  return sortedAttempts(
    state.attempts.filter(
      (attempt) =>
        attempt.status === 'completed' &&
        studentIds.has(attempt.studentId) &&
        Boolean(attempt.assignmentId && assignmentIds.has(attempt.assignmentId)),
    ),
  );
}

export function classAverage(attempts: Attempt[]): number | null {
  const completed = attempts.filter((attempt) => attempt.status === 'completed' && attempt.total > 0);
  if (!completed.length) return null;
  const percent =
    completed.reduce((sum, attempt) => sum + (attempt.score / attempt.total) * 100, 0) / completed.length;
  return Math.round(percent);
}

export function activeAssignmentsForClassroom(classroomId: string): Assignment[] {
  return state.assignments.filter(
    (assignment) => assignment.classroomId === classroomId && assignment.active,
  );
}

export function classForAssignment(assignment: Assignment): Classroom | undefined {
  return state.classrooms.find((classroom) => classroom.id === assignment.classroomId);
}

export function materialForAssignment(assignment: Assignment): Material | undefined {
  return state.materials.find((material) => material.id === assignment.materialId);
}

export function currentStudentAttempts(studentId = state.profile.studentId): Attempt[] {
  return sortedAttempts(state.attempts.filter((attempt) => attempt.studentId === studentId));
}

export function recentStudentReport(): Attempt | undefined {
  return currentStudentAttempts(state.profile.studentId).find((attempt) => attempt.status === 'completed');
}

export function percent(score: number, total: number): number {
  if (total <= 0) return 0;
  return Math.round((score / total) * 100);
}
