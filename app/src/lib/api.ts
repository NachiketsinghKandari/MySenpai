export const API_BASE = (import.meta.env.VITE_API_BASE as string | undefined) ?? 'http://127.0.0.1:8010';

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
  hint: string;
  hint_hi: string | null;
  hint_hinglish: string | null;
  follow_up: string | null;
}

export interface ApiChapter {
  id: string;
  title: string;
  summary: string;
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

export interface ApiProgress {
  question_id: string;
  stage: 'ask' | 'collect' | 'retell' | 'followup' | 'complete';
  attempts: number;
  landed: string[];
  missing: string[];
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
    complete: boolean;
    follow_up: string | null;
  }>;
}

export interface ApiHome {
  user: ApiUser;
  classroom: ApiClassroom | null;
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

export interface ApiExtractedQuestion {
  question: string;
  answer: string;
  key_points: string[];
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

export interface ApiChapterDetail {
  chapter: ApiChapter;
  subject: ApiSubject;
  questions: ApiQuestion[];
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
    if (response.status === 401) setToken(null);
    throw new ApiError(message, response.status);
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

export function meRequest() {
  return api<ApiUser>('/api/auth/me');
}

export function homeRequest() {
  return api<ApiHome>('/api/home');
}

export function chapterRequest(chapterId: string) {
  return api<ApiChapterDetail>(`/api/chapters/${encodeURIComponent(chapterId)}`);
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

export function importMaterialRequest(input: {
  title: string;
  class_level: string;
  subject_id: string;
  upload_id?: string;
  questions: ApiExtractedQuestion[];
}) {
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
