import type {
  ApiProgress,
  ApiQuestion,
  ReviewMinutes,
  ReviewScope,
} from './api/types';

/** Route params for `/recite/review` (SR2), parsed from the query string. */
export interface ReviewRouteParams {
  scope: ReviewScope;
  scopeId: string;
  minutes: ReviewMinutes;
  sessionId: string | null;
}

export function parseReviewRouteParams(query: URLSearchParams): ReviewRouteParams {
  const rawScope = query.get('scope');
  const scope: ReviewScope =
    rawScope === 'subject' || rawScope === 'chapter' || rawScope === 'mix'
      ? rawScope
      : 'mix';
  const minutes: ReviewMinutes = query.get('minutes') === '10' ? 10 : 5;
  return {
    scope,
    scopeId: query.get('scope_id') ?? '',
    minutes,
    sessionId: query.get('session') || null,
  };
}

/** SR2 app-bar centre label: position within the review set. */
export function reviewHeaderLabel(current: number, total: number): string {
  return `Review · ${current} of ${total}`;
}

/** True when a create failed with the 409 nothing-due response. */
export function isNothingDueError(err: unknown): boolean {
  return (
    typeof err === 'object' &&
    err !== null &&
    (err as { status?: unknown }).status === 409
  );
}

/** SR2 card eyebrow: `<Subject> · <Chapter title>`, whichever parts exist. */
export function reviewEyebrowText(question: ApiQuestion | null | undefined): string {
  const parts = [question?.subject_name, question?.chapter_title].filter(
    (part): part is string => Boolean(part),
  );
  return parts.join(' · ');
}

function calendarDaysBetween(from: Date, to: Date): number {
  const start = new Date(from.getFullYear(), from.getMonth(), from.getDate());
  const end = new Date(to.getFullYear(), to.getMonth(), to.getDate());
  return Math.round((end.getTime() - start.getTime()) / 86_400_000);
}

/**
 * SR2 due line under the prompt, e.g.
 * `Last practised 3 days ago · landed once before`.
 * Returns '' when the progress frame carries no review facts.
 */
export function formatReviewDueLine(
  progress: Pick<ApiProgress, 'review_last_practised_at' | 'review_repetitions'> | null | undefined,
  now: Date = new Date(),
): string {
  const parts: string[] = [];
  const at = progress?.review_last_practised_at;
  const practised = at ? new Date(at) : null;
  if (practised && !Number.isNaN(practised.getTime())) {
    const days = Math.max(0, calendarDaysBetween(practised, now));
    if (days === 0) parts.push('Last practised today');
    else if (days === 1) parts.push('Last practised yesterday');
    else parts.push(`Last practised ${days} days ago`);
  }
  const repetitions = progress?.review_repetitions;
  if (typeof repetitions === 'number' && repetitions > 0) {
    parts.push(
      repetitions === 1
        ? 'landed once before'
        : `landed ${repetitions} times before`,
    );
  }
  return parts.join(' · ');
}
