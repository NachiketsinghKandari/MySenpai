import { PENDING_JOIN_KEY } from './storageKeys';

/** Keep a class-link token across sign-in or sign-up in the same tab. */
export function rememberJoinToken(token: string) {
  try {
    window.sessionStorage.setItem(PENDING_JOIN_KEY, token);
  } catch {
    // Private mode with storage disabled: the URL still carries the token.
  }
}

export function readPendingJoin(): string {
  try {
    return window.sessionStorage.getItem(PENDING_JOIN_KEY) ?? '';
  } catch {
    return '';
  }
}

export function clearPendingJoin() {
  try {
    window.sessionStorage.removeItem(PENDING_JOIN_KEY);
  } catch {
    // Nothing to clear.
  }
}

export function absoluteInviteUrl(path: string): string {
  return `${window.location.origin}${path}`;
}
