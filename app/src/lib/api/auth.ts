import { api } from './client';
import type { ApiUser, PrimaryLanguage, RegisterInput } from './types';

export function loginRequest(email: string, password: string) {
  return api<{ access_token: string; token_type: string; expires_in: number; user: ApiUser }>(
    '/api/auth/login',
    {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    },
  );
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

export function updateProfileRequest(primaryLanguage: PrimaryLanguage) {
  return api<ApiUser>('/api/auth/me', {
    method: 'PATCH',
    body: JSON.stringify({ primary_language: primaryLanguage }),
  });
}
