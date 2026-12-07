import { api } from './client';
import type {
  ApiComparison,
  ApiTeacherChapter,
  ApiTeacherChapterDetail,
  ApiTeacherChapterQuestion,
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
  input: {
    prompt: string;
    answer: string;
    key_points: string[];
    comparison: ApiComparison | null;
  },
) {
  return api<ApiTeacherChapterQuestion>(
    `/api/teacher/chapters/${encodeURIComponent(chapterId)}/questions/${encodeURIComponent(questionId)}`,
    {
      method: 'PUT',
      body: JSON.stringify(input),
    },
  );
}
