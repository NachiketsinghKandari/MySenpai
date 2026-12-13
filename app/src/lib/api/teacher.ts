import { api } from './client';
import type {
  ApiChapterSubmission,
  ApiChapterSubmissionDetail,
  ApiEditProposal,
  ApiGlossaryPair,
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
  input: {
    title?: string;
    summary?: string;
    language?: string;
    textbook_text?: string;
    content_kind?: string;
    glossary?: ApiGlossaryPair[];
  },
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

export function createTeacherQuestionRequest(
  chapterId: string,
  input: {
    prompt: string;
    answer: string;
    key_points?: string[];
    kind?: string;
    accepts?: string[];
  },
) {
  return api<ApiTeacherChapterQuestion>(
    `/api/teacher/chapters/${encodeURIComponent(chapterId)}/questions`,
    {
      method: 'POST',
      body: JSON.stringify(input),
    },
  );
}

export function deleteTeacherQuestionRequest(chapterId: string, questionId: string) {
  return api<{ ok: boolean }>(
    `/api/teacher/chapters/${encodeURIComponent(chapterId)}/questions/${encodeURIComponent(questionId)}`,
    { method: 'DELETE' },
  );
}

export function chapterSubmissionsRequest(chapterId: string) {
  return api<ApiChapterSubmission[]>(
    `/api/materials/chapters/${encodeURIComponent(chapterId)}/submissions`,
  );
}

export function chapterSubmissionRequest(chapterId: string, submissionId: string) {
  return api<ApiChapterSubmissionDetail>(
    `/api/materials/chapters/${encodeURIComponent(chapterId)}/submissions/${encodeURIComponent(submissionId)}`,
  );
}

export function approveSubmissionRequest(
  chapterId: string,
  submissionId: string,
  sectionModes: Record<string, string> = {},
) {
  return api<ApiChapterSubmission>(
    `/api/materials/chapters/${encodeURIComponent(chapterId)}/submissions/${encodeURIComponent(submissionId)}/approve`,
    {
      method: 'POST',
      body: JSON.stringify({ section_modes: sectionModes }),
    },
  );
}

export function rejectSubmissionRequest(chapterId: string, submissionId: string) {
  return api<ApiChapterSubmission>(
    `/api/materials/chapters/${encodeURIComponent(chapterId)}/submissions/${encodeURIComponent(submissionId)}/reject`,
    { method: 'POST' },
  );
}
