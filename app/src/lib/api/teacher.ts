import { api } from './client';
import type {
  ApiEditProposal,
  ApiTeacherChapter,
  ApiTeacherChapterDetail,
  ApiTeacherChapterQuestion,
  ApiTeacherQuestionUpdate,
  TeacherClassDetail,
  TeacherOverview,
  TeacherSessionDetail,
  TeacherStudentDetail,
} from './types';

export function teacherOverviewRequest() {
  return api<TeacherOverview>('/api/teacher/overview');
}

export function teacherClassRequest(classId: string) {
  return api<TeacherClassDetail>(`/api/teacher/classes/${encodeURIComponent(classId)}`);
}

export function teacherStudentRequest(studentId: string) {
  return api<TeacherStudentDetail>(
    `/api/teacher/students/${encodeURIComponent(studentId)}`,
  );
}

export function teacherSessionRequest(sessionId: string) {
  return api<TeacherSessionDetail>(
    `/api/teacher/sessions/${encodeURIComponent(sessionId)}`,
  );
}

export function teacherChaptersRequest() {
  return api<ApiTeacherChapter[]>('/api/teacher/chapters');
}

export function teacherChapterRequest(chapterId: string) {
  return api<ApiTeacherChapterDetail>(
    `/api/teacher/chapters/${encodeURIComponent(chapterId)}`,
  );
}

export function updateTeacherChapterRequest(
  chapterId: string,
  input: { title?: string; summary?: string; language?: string },
) {
  return api<ApiTeacherChapterDetail>(
    `/api/teacher/chapters/${encodeURIComponent(chapterId)}`,
    {
      method: 'PATCH',
      body: JSON.stringify(input),
    },
  );
}

export function updateTeacherQuestionRequest(
  chapterId: string,
  questionId: string,
  input: ApiTeacherQuestionUpdate,
) {
  return api<ApiTeacherChapterQuestion>(
    `/api/teacher/chapters/${encodeURIComponent(chapterId)}/questions/${encodeURIComponent(questionId)}`,
    {
      method: 'PUT',
      body: JSON.stringify(input),
    },
  );
}

export function proposeEditByInstructionRequest(
  chapterId: string,
  questionId: string,
  input: { instruction: string },
) {
  return api<ApiEditProposal>(
    `/api/teacher/chapters/${encodeURIComponent(chapterId)}/questions/${encodeURIComponent(questionId)}/edit-by-instruction`,
    {
      method: 'POST',
      body: JSON.stringify(input),
    },
  );
}

export function applyEditByInstructionRequest(
  chapterId: string,
  questionId: string,
  input: {
    proposal: ApiTeacherQuestionUpdate;
    instruction: string;
    input_kind: 'text' | 'dictated';
    answer_override: boolean;
    base_fingerprint: string;
  },
) {
  return api<ApiTeacherChapterQuestion>(
    `/api/teacher/chapters/${encodeURIComponent(chapterId)}/questions/${encodeURIComponent(questionId)}/apply`,
    {
      method: 'POST',
      body: JSON.stringify(input),
    },
  );
}
