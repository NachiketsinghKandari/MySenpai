import { api } from './client';
import type {
  ApiAssignment,
  ApiClassroom,
  ApiInvite,
  ApiJoinResult,
  ApiMyClass,
} from './types';

export function myClassesRequest() {
  return api<ApiMyClass[]>('/api/classes/mine');
}

export function joinClassRequest(input: { code?: string; token?: string }) {
  return api<ApiJoinResult>('/api/classes/join', {
    method: 'POST',
    body: JSON.stringify(input),
  });
}

export function createClassRequest(input: {
  name: string;
  class_level?: string;
  subject: string;
}) {
  return api<{
    classroom: ApiClassroom;
    invite_path: string;
    invite_expires_at: string | null;
  }>('/api/teacher/classes', {
    method: 'POST',
    body: JSON.stringify(input),
  });
}

export function rotateCodeRequest(classId: string) {
  return api<{ join_code: string }>(
    `/api/teacher/classes/${encodeURIComponent(classId)}/rotate-code`,
    { method: 'POST' },
  );
}

export function createInviteRequest(classId: string, expiresInDays?: number | null) {
  return api<ApiInvite>(
    `/api/teacher/classes/${encodeURIComponent(classId)}/invite`,
    {
      method: 'POST',
      body: JSON.stringify({ expires_in_days: expiresInDays ?? null }),
    },
  );
}

export function revokeInviteRequest(classId: string) {
  return api<ApiInvite>(
    `/api/teacher/classes/${encodeURIComponent(classId)}/invite`,
    { method: 'DELETE' },
  );
}

export function addStudentRequest(classId: string, email: string) {
  return api<{ student_id: string; name: string; email: string }>(
    `/api/teacher/classes/${encodeURIComponent(classId)}/students`,
    {
      method: 'POST',
      body: JSON.stringify({ email }),
    },
  );
}

export function removeStudentRequest(classId: string, studentId: string) {
  return api<{ removed: string }>(
    `/api/teacher/classes/${encodeURIComponent(classId)}/students/${encodeURIComponent(studentId)}`,
    { method: 'DELETE' },
  );
}

export function createAssignmentRequest(
  classId: string,
  input: {
    chapter_id: string;
    title?: string | null;
    instructions?: string;
    due_at?: string | null;
  },
) {
  return api<ApiAssignment>(
    `/api/teacher/classes/${encodeURIComponent(classId)}/assignments`,
    {
      method: 'POST',
      body: JSON.stringify(input),
    },
  );
}

export function updateAssignmentRequest(
  assignmentId: string,
  input: {
    active?: boolean;
    due_at?: string | null;
    title?: string;
    instructions?: string;
  },
) {
  return api<ApiAssignment>(
    `/api/teacher/assignments/${encodeURIComponent(assignmentId)}`,
    {
      method: 'PATCH',
      body: JSON.stringify(input),
    },
  );
}
