import { api } from './client';
import type { ReviewDue } from './types';

export function reviewDueRequest() {
  return api<ReviewDue>('/api/review/due');
}
