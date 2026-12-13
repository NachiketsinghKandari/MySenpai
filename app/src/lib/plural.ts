/** One counted noun: `plural(1, 'question')` is 'question', `plural(2, …)` 'questions'. */
export function plural(count: number, singular: string, pluralForm?: string): string {
  return count === 1 ? singular : (pluralForm ?? `${singular}s`);
}
