import { api } from './client';
import type { ApiSessionCreated, ReviewDue, ReviewMinutes, ReviewScope } from './types';

export function reviewDueRequest() {
  return api<ReviewDue>('/api/review/due');
}

export interface CreateReviewSessionInput {
  scope: ReviewScope;
  scopeId: string;
  minutes: ReviewMinutes;
  language: string;
}

/**
 * Create (or reuse) the open spaced-review session for one exact scope.
 * A 409 with "Nothing is due for review right now." means the selection
 * emptied between the picker and the tap; callers show the quiet SR1
 * nothing-due notice, never the raw detail.
 */
export function createReviewSessionRequest(input: CreateReviewSessionInput) {
  const body: Record<string, unknown> = {
    kind: 'review',
    scope: input.scope,
    minutes: input.minutes,
    language: input.language,
  };
  if (input.scopeId) body.scope_id = input.scopeId;
  return api<ApiSessionCreated>('/api/sessions', {
    method: 'POST',
    body: JSON.stringify(body),
  });
}
