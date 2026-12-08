// @vitest-environment happy-dom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { ApiError, api, getToken, setToken } from '../lib/api';
import { UNAUTHORIZED_EVENT } from '../lib/storageKeys';

function unauthorized(): Response {
  return new Response(JSON.stringify({ detail: 'Session expired.' }), {
    status: 401,
    headers: { 'content-type': 'application/json' },
  });
}

describe('API 401 handling', () => {
  beforeEach(() => {
    localStorage.clear();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    localStorage.clear();
  });

  it('clears the token and tells AuthProvider when a signed-in request expires', async () => {
    setToken('expired-token');
    const listener = vi.fn();
    window.addEventListener(UNAUTHORIZED_EVENT, listener);
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(unauthorized()));

    try {
      await expect(api('/api/home')).rejects.toBeInstanceOf(ApiError);
      expect(getToken()).toBeNull();
      expect(listener).toHaveBeenCalledTimes(1);
    } finally {
      window.removeEventListener(UNAUTHORIZED_EVENT, listener);
    }
  });

  it('does not sign out on a login failure with no stored token', async () => {
    const listener = vi.fn();
    window.addEventListener(UNAUTHORIZED_EVENT, listener);
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(unauthorized()));

    try {
      await expect(
        api('/api/auth/login', { method: 'POST' }),
      ).rejects.toBeInstanceOf(ApiError);
      expect(listener).not.toHaveBeenCalled();
    } finally {
      window.removeEventListener(UNAUTHORIZED_EVENT, listener);
    }
  });
});
