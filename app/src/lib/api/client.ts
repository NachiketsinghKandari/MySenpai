/** Fetch boundary, token storage and audio URL signing. */
import { recordApi } from '../perf';
import { resolveApiBase } from '../runtimeConfig';
import { TOKEN_KEY, UNAUTHORIZED_EVENT } from '../storageKeys';

const RESOLVED_BASE = resolveApiBase(
  import.meta.env.VITE_API_BASE as string | undefined,
  typeof window === 'undefined' ? '' : window.location.hostname,
);

export const API_BASE = RESOLVED_BASE.base;
/** True when the build carries no API address on a non-local host. */
export const API_BASE_MISSING = RESOLVED_BASE.missing;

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

function perfNow(): number {
  return typeof performance !== 'undefined' ? performance.now() : Date.now();
}

export async function api<T>(path: string, options: RequestInit = {}): Promise<T> {
  const startedAt = perfNow();
  const token = getToken();
  const hadToken = Boolean(token);
  const headers = new Headers(options.headers);
  const isForm = typeof FormData !== 'undefined' && options.body instanceof FormData;
  if (options.body && !isForm && !headers.has('Content-Type')) headers.set('Content-Type', 'application/json');
  if (token) headers.set('Authorization', `Bearer ${token}`);

  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, { ...options, headers });
  } catch (error) {
    recordApi({
      path,
      status: 0,
      durationMs: perfNow() - startedAt,
      detail: error instanceof Error ? error.name : 'network',
    });
    throw error;
  }

  try {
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
          window.dispatchEvent(new Event(UNAUTHORIZED_EVENT));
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
  } finally {
    recordApi({
      path,
      status: response.status,
      durationMs: perfNow() - startedAt,
      requestId: response.headers.get('x-request-id'),
      detail: response.ok ? undefined : 'http',
    });
  }
}
