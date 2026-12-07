import { resolveApiBase } from './runtimeConfig';

const RESOLVED_BASE = resolveApiBase(
  import.meta.env.VITE_API_BASE as string | undefined,
  typeof window === 'undefined' ? '' : window.location.hostname,
);

export const API_BASE = RESOLVED_BASE.base;
/** True when the build carries no API address on a non-local host. */
export const API_BASE_MISSING = RESOLVED_BASE.missing;

const TOKEN_KEY = 'mysenpai:token';

export interface ApiUser {
  id: string;
  name: string;
  email: string;
  role: 'student' | 'teacher';
  avatar_tone: string;
  class_level: string | null;
  streak: number;
  xp: number;
}

export interface ApiClassroom {
  id: string;
  name: string;
  class_level: string;
  subject: string;
  join_code: string;
  teacher_id: string;
}

export interface ApiMyClass {
  id: string;
  name: string;
  class_level: string;
  subject: string;
  teacher_name: string;
}

export interface ApiJoinResult {
  classroom: ApiMyClass;
  already_member: boolean;
}

export interface ApiInvite {
  join_code: string;
  invite_path: string | null;
  invite_expires_at: string | null;
}

export interface ApiTeacherChapter {
  id: string;
  title: string;
  subject_id: string;
  question_count: number;
  owned: boolean;
  assignment_count: number;
  recital_count: number;
}

export interface ApiTeacherChapterQuestion {
  id: string;
  number: number;
  kind: string;
  prompt: string;
  answer: string;
  key_points: string[];
  comparison: ApiComparison | null;
}

export interface ApiTeacherChapterDetail {
  id: string;
  title: string;
  summary: string;
  class_level: string;
  language: string;
  subject_id: string;
  subject_name: string;
  question_count: number;
  can_edit: boolean;
  questions: ApiTeacherChapterQuestion[];
}

export interface ApiSubject {
  id: string;
  name: string;
  code: string;
  class_level: string;
  is_language: boolean;
  configurable: boolean;
}

export interface ApiQuestion {
  id: string;
  number: number;
  kind: string;
  prompt: string;
  prompt_hi: string | null;
  prompt_hinglish: string | null;
  prompt_mr: string | null;
  hint: string;
  hint_hi: string | null;
  hint_hinglish: string | null;
  hint_mr: string | null;
  follow_up: string | null;
}

export interface ApiChapter {
  id: string;
  title: string;
  summary: string;
  language: string;
  emoji: string;
  class_level: string;
  subject_id: string;
  ncert_ref: string | null;
  question_count: number;
}

export interface ApiAssignment {
  id: string;
  classroom_id: string;
  chapter_id: string;
  title: string;
  instructions: string;
  active: boolean;
  due_at: string | null;
}

export interface ApiProgressChunk {
  label: string;
  text: string;
  state: 'correct' | 'near' | 'wrong' | 'missing';
}

export interface ApiProgress {
  question_id: string;
  stage: 'ask' | 'collect' | 'retell' | 'followup' | 'complete';
  attempts: number;
  landed: string[];
  missing: string[];
  chunks?: ApiProgressChunk[];
  complete: boolean;
}

export interface ApiAudioSegment {
  id: string | null;
  status: string;
  duration_ms: number | null;
  byte_size: number | null;
  content_type: string;
  track: string;
  question_id: string | null;
  question_number: number | null;
  label: string | null;
  url: string | null;
}

export interface ApiSession {
  session_id: string;
  status: 'active' | 'completed';
  chapter: ApiChapter;
  language: string;
  current_question_index: number;
  progress: ApiProgress[];
  summary: RecitationSummary | null;
  xp_earned: number;
  audio: ApiAudioSegment | null;
  audio_segments: ApiAudioSegment[];
  started_at: string;
  completed_at: string | null;
}

export interface RecitationSummary {
  headline: string;
  completed_questions: number;
  total_questions: number;
  strengths: string[];
  grow: string[];
  next_step: string;
  questions: Array<{
    question_id: string;
    prompt: string;
    landed: string[];
    missing: string[];
    chunks?: ApiProgressChunk[];
    complete: boolean;
    follow_up: string | null;
  }>;
}

export interface TeacherSessionSummary {
  session_id: string;
  student_id: string;
  student_name: string;
  student_avatar_tone: string;
  classroom_id: string | null;
  classroom_name: string | null;
  chapter_id: string;
  chapter_title: string;
  status: 'active' | 'completed';
  started_at: string;
  completed_at: string | null;
  completed_questions: number;
  total_questions: number;
  headline: string | null;
  xp_earned: number;
  turn_count: number;
  audio_segments: number;
  has_audio: boolean;
  duration_ms: number;
}

export interface TeacherClassCard {
  id: string;
  name: string;
  class_level: string;
  subject: string;
  join_code: string;
  invite_path: string | null;
  invite_expires_at: string | null;
  student_count: number;
  active_assignments: number;
  sessions_total: number;
  last_activity: string | null;
  latest_session_id: string | null;
}

export interface TeacherStudentCard {
  id: string;
  name: string;
  avatar_tone: string;
  class_id: string;
  class_name: string;
  class_level: string;
  streak: number;
  xp: number;
  sessions_total: number;
  last_session_at: string | null;
  last_session_id: string | null;
  last_session_status: 'active' | 'completed' | null;
  completed_questions: number;
  total_questions: number;
  has_audio: boolean;
}

export interface TeacherRosterStudent {
  id: string;
  name: string;
  email: string;
  avatar_tone: string;
  class_level: string | null;
  streak: number;
  xp: number;
  sessions_total: number;
  last_session_at: string | null;
  last_session_id: string | null;
  last_session_status: 'active' | 'completed' | null;
  completed_questions: number;
  total_questions: number;
  headline: string | null;
  has_audio: boolean;
}

export interface TeacherAssignmentSummary {
  id: string;
  title: string;
  chapter_id: string;
  chapter_title: string;
  active: boolean;
  due_at: string | null;
  submitted_students: number;
  student_count: number;
}

export interface TeacherClassDetail {
  classroom: TeacherClassCard;
  students: TeacherRosterStudent[];
  assignments: TeacherAssignmentSummary[];
  recent_sessions: TeacherSessionSummary[];
}

export interface TeacherStudentChapter {
  chapter_id: string;
  chapter_title: string;
  session_id: string;
  question_count: number;
  completed_questions: number;
  started_at: string;
  completed_at: string | null;
  headline: string | null;
  landed: string[];
  grow: string[];
}

export interface TeacherStudentDetail {
  student: ApiUser;
  classroom: ApiClassroom | null;
  sessions_total: number;
  sessions_completed: number;
  last_active: string | null;
  latest_session_id: string | null;
  chapters: TeacherStudentChapter[];
  sessions: TeacherSessionSummary[];
}

export interface TeacherTurn {
  id: string;
  speaker: 'student' | 'assistant' | 'system';
  kind: string;
  text: string;
  question_id: string | null;
  question: string | null;
  at: string | null;
  elapsed_s: number | null;
  pause_before_ms: number | null;
}

export interface TeacherQuestionState {
  question_id: string;
  number: number;
  prompt: string;
  complete: boolean;
  attempts: number;
  landed: string[];
  missing: string[];
}

export interface TeacherAudio {
  id: string;
  duration_ms: number;
  byte_size: number;
  content_type: string;
  track: string;
  question_number: number | null;
  label: string | null;
  created_at: string | null;
  url: string;
}

export interface TeacherSessionDetail {
  session: TeacherSessionSummary;
  summary: RecitationSummary | null;
  progress: TeacherQuestionState[];
  turns: TeacherTurn[];
  audio: TeacherAudio[];
  transcript_available: boolean;
}

export interface TeacherOverview {
  teacher: ApiUser;
  classes: TeacherClassCard[];
  students: TeacherStudentCard[];
  student_count: number;
  sessions_this_week: number;
  recent_sessions: TeacherSessionSummary[];
}

export interface ApiHome {
  user: ApiUser;
  classroom: ApiClassroom | null;
  classrooms: ApiMyClass[];
  subjects: ApiSubject[];
  focus: ApiHomeChapter | null;
  chapters: ApiHomeChapter[];
  recent_sessions: ApiSession[];
}

export interface ApiHomeChapter {
  chapter: ApiChapter;
  subject: ApiSubject;
  assignment: ApiAssignment | null;
  active_session_id: string | null;
}

export interface ApiComparisonSide {
  label: string;
  points: string[];
}

export interface ApiComparison {
  left: ApiComparisonSide;
  right: ApiComparisonSide;
}

export interface ApiExtractedQuestion {
  question: string;
  answer: string;
  key_points: string[];
  /** The question as printed on the page. Empty when the page has none. */
  source_question?: string;
  /** The answer as printed on the page. */
  source_answer?: string;
  /** True when the extraction could not find a printed question. */
  needs_question?: boolean;
  /** True when the extraction is unsure of the wording. */
  needs_review?: boolean;
  comparison?: ApiComparison | null;
}

export interface ApiMaterialImage {
  object_key: string;
  content_type: string;
  byte_size: number;
  original_name: string;
}

export interface ApiMaterialExtraction {
  title: string;
  questions: ApiExtractedQuestion[];
  source_chars: number;
  upload_id: string;
  images: ApiMaterialImage[];
}

export interface ApiMaterialImport {
  chapter_id: string;
  title: string;
  question_count: number;
  image_count: number;
}

export interface ApiMaterialImportInput {
  title: string;
  class_level: string;
  subject_id: string;
  upload_id?: string;
  questions: ApiExtractedQuestion[];
}

export interface ApiMaterialLimits {
  max_pages: number;
}

export interface ApiChapterDetail {
  chapter: ApiChapter;
  subject: ApiSubject;
  questions: ApiQuestion[];
  assignment: ApiAssignment | null;
}

export interface ApiStudyQuestion {
  id: string;
  number: number;
  prompt: string;
  prompt_hi: string | null;
  prompt_hinglish: string | null;
  prompt_mr: string | null;
  answer: string;
  points: string[];
}

export interface ApiChapterStudy {
  chapter: ApiChapter;
  subject: ApiSubject;
  questions: ApiStudyQuestion[];
  assignment: ApiAssignment | null;
}

export interface ApiSessionCreated {
  session_id: string;
  chapter: ApiChapter;
  question: ApiQuestion;
  progress: ApiProgress;
  language: string;
  voice_provider: 'sarvam' | 'browser';
  stt_provider: 'sarvam' | 'deepgram' | 'browser';
}

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

export function getToken(): string | null {
  try {
    return localStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

export function setToken(token: string | null): void {
  try {
    if (token) localStorage.setItem(TOKEN_KEY, token);
    else localStorage.removeItem(TOKEN_KEY);
  } catch {
    // The app still works for this page load if storage is blocked.
  }
}

export function withAudioToken(url: string | null | undefined): string | null {
  if (!url) return null;
  if (/^https?:\/\//.test(url)) return url;
  const token = getToken();
  if (!token) return `${API_BASE}${url}`;
  const separator = url.includes('?') ? '&' : '?';
  return `${API_BASE}${url}${separator}token=${encodeURIComponent(token)}`;
}

export async function api<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getToken();
  const hadToken = Boolean(token);
  const headers = new Headers(options.headers);
  const isForm = typeof FormData !== 'undefined' && options.body instanceof FormData;
  if (options.body && !isForm && !headers.has('Content-Type')) headers.set('Content-Type', 'application/json');
  if (token) headers.set('Authorization', `Bearer ${token}`);
  const response = await fetch(`${API_BASE}${path}`, { ...options, headers });
  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    try {
      const body = await response.json();
      if (typeof body.detail === 'string') message = body.detail;
      else if (Array.isArray(body.detail)) message = body.detail[0]?.msg ?? message;
    } catch {
      // Keep the status message.
    }
    if (response.status === 401) {
      setToken(null);
      if (hadToken && typeof window !== 'undefined') {
        // A page that is already mounted must drop to the sign-in screen,
        // not stay on a dead "Could not load" state.
        window.dispatchEvent(new Event('mysenpai:unauthorized'));
      }
    }
    throw new ApiError(message, response.status);
  }
  const contentType = response.headers.get('content-type') ?? '';
  if (!contentType.includes('application/json')) {
    // A static host answers an unknown /api path with index.html and a 200.
    // Without this guard the child sees "Unexpected token '<'" instead of
    // being told the API address is wrong.
    throw new ApiError(
      'The API address is not returning MySenpai data. Check VITE_API_BASE.',
      0,
    );
  }
  return (await response.json()) as T;
}

export function loginRequest(email: string, password: string) {
  return api<{ access_token: string; token_type: string; expires_in: number; user: ApiUser }>(
    '/api/auth/login',
    {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    },
  );
}

export interface RegisterInput {
  name: string;
  email: string;
  password: string;
  role: 'student' | 'teacher';
  class_level?: string | null;
}

export function registerRequest(input: RegisterInput) {
  return api<{ access_token: string; token_type: string; expires_in: number; user: ApiUser }>(
    '/api/auth/register',
    {
      method: 'POST',
      body: JSON.stringify(input),
    },
  );
}

export function meRequest() {
  return api<ApiUser>('/api/auth/me');
}

export function homeRequest() {
  return api<ApiHome>('/api/home');
}

export function chapterRequest(chapterId: string) {
  return api<ApiChapterDetail>(`/api/chapters/${encodeURIComponent(chapterId)}`);
}

export function studyRequest(chapterId: string) {
  return api<ApiChapterStudy>(`/api/chapters/${encodeURIComponent(chapterId)}/study`);
}

export function ttsUrl(text: string, language = 'en'): string {
  const params = new URLSearchParams({ text, language });
  return withAudioToken(`/api/voice/tts?${params.toString()}`) ?? '';
}

export function materialLimitsRequest() {
  return api<ApiMaterialLimits>('/api/materials/limits');
}

export function extractMaterialRequest(input: {
  text?: string;
  title?: string;
  files?: File[];
}) {
  const form = new FormData();
  if (input.text?.trim()) form.append('text', input.text);
  if (input.title?.trim()) form.append('title', input.title);
  for (const file of input.files ?? []) form.append('files', file);
  return api<ApiMaterialExtraction>('/api/materials/extract', {
    method: 'POST',
    body: form,
  });
}

export function importMaterialRequest(input: ApiMaterialImportInput) {
  return api<ApiMaterialImport>('/api/materials/import', {
    method: 'POST',
    body: JSON.stringify(input),
  });
}

export function createSessionRequest(chapterId: string, language: string, assignmentId?: string | null) {
  return api<ApiSessionCreated>('/api/sessions', {
    method: 'POST',
    body: JSON.stringify({ chapter_id: chapterId, language, assignment_id: assignmentId ?? null }),
  });
}

export function sessionRequest(sessionId: string) {
  return api<ApiSession>(`/api/sessions/${encodeURIComponent(sessionId)}`);
}

export function endSessionRequest(sessionId: string) {
  return api<ApiSession>(`/api/sessions/${encodeURIComponent(sessionId)}/end`, { method: 'POST' });
}

export function teacherOverviewRequest() {
  return api<TeacherOverview>('/api/teacher/overview');
}

export function teacherClassRequest(classId: string) {
  return api<TeacherClassDetail>(`/api/teacher/classes/${encodeURIComponent(classId)}`);
}

export function teacherStudentRequest(studentId: string) {
  return api<TeacherStudentDetail>(`/api/teacher/students/${encodeURIComponent(studentId)}`);
}

export function teacherSessionRequest(sessionId: string) {
  return api<TeacherSessionDetail>(`/api/teacher/sessions/${encodeURIComponent(sessionId)}`);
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
  input: { active?: boolean; due_at?: string | null; title?: string; instructions?: string },
) {
  return api<ApiAssignment>(
    `/api/teacher/assignments/${encodeURIComponent(assignmentId)}`,
    {
      method: 'PATCH',
      body: JSON.stringify(input),
    },
  );
}

export function recitationSocketUrl(
  sessionId: string,
  provider: 'sarvam' | 'deepgram' | 'browser' = 'sarvam',
): string {
  const token = getToken() ?? '';
  // An empty API_BASE means "same origin": the web container proxies /api and
  // /ws to the API, so the socket has to be built from the page's own host.
  const base = API_BASE
    ? API_BASE.replace(/^http/, 'ws')
    : `${window.location.protocol === 'https:' ? 'wss' : 'ws'}://${window.location.host}`;
  const path = provider === 'browser' ? '/ws/sessions' : '/ws/pipecat/sessions';
  return `${base}${path}/${encodeURIComponent(sessionId)}?token=${encodeURIComponent(token)}`;
}
