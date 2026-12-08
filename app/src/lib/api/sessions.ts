import { API_BASE, api, getToken } from './client';
import type { ApiSession, ApiSessionCreated } from './types';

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

export function endSessionRequest(sessionId: string) {
  return api<ApiSession>(`/api/sessions/${encodeURIComponent(sessionId)}/end`, {
    method: 'POST',
  });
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
