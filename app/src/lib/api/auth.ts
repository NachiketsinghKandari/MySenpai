import { api } from './client';
import type { ApiUser, AuthResult, PrimaryLanguage, RegisterInput } from './types';

export function loginRequest(email: string, password: string) {
  return api<AuthResult>('/api/auth/login', {
    method: 'POST',
    body: JSON.stringify({ email, password }),
  });
}

export function registerRequest(input: RegisterInput) {
  return api<AuthResult>('/api/auth/register', {
    method: 'POST',
    body: JSON.stringify(input),
  });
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
