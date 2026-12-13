import { dropCached, HOME_CACHE_KEY } from './cache';
import { API_BASE, api, getToken } from './client';
import type { ApiSession, ApiSessionCreated, ApiReviewDue } from './types';

export function createSessionRequest(
  chapterId: string,
  language: string,
  assignmentId?: string | null,
) {
  return api<ApiSessionCreated>('/api/sessions', {
    method: 'POST',
    body: JSON.stringify({
      chapter_id: chapterId,
      language,
      assignment_id: assignmentId ?? null,
    }),
  });
}

export function sessionRequest(sessionId: string) {
  return api<ApiSession>(`/api/sessions/${encodeURIComponent(sessionId)}`);
}

/** What is due for this student, in the language the review would use. */
export function reviewDueRequest() {
  return api<ApiReviewDue>('/api/review/due');
}

/** Resume the open review session, or snapshot the due set into a new one. */
export function createReviewSessionRequest() {
  return api<ApiSessionCreated>('/api/review/sessions', {
    method: 'POST',
    body: JSON.stringify({}),
  });
}

export async function endSessionRequest(sessionId: string) {
  const result = await api<ApiSession>(
    `/api/sessions/${encodeURIComponent(sessionId)}/end`,
    { method: 'POST' },
  );
  // The home card shows the newest session and streak; never serve the copy
  // cached before this session ended.
  dropCached(HOME_CACHE_KEY);
  return result;
}

export function recitationSocketUrl(sessionId: string): string {
  const token = getToken() ?? '';
  // An empty API_BASE means "same origin": the web container proxies /api and
  // /ws to the API, so the socket has to be built from the page's own host.
  const base = API_BASE
    ? API_BASE.replace(/^http/, 'ws')
    : `${window.location.protocol === 'https:' ? 'wss' : 'ws'}://${window.location.host}`;
  return `${base}/ws/pipecat/sessions/${encodeURIComponent(sessionId)}?token=${encodeURIComponent(token)}`;
}
