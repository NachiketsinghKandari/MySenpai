import { describe, expect, it } from 'vitest';

import type { ApiProgress } from '../lib/api';
import { shouldShowSaidPoints } from '../lib/recitePresentation';

function progress(overrides: Partial<ApiProgress> = {}): ApiProgress {
  return {
    question_id: 'q1',
    stage: 'collect',
    attempts: 1,
    landed: ['plants make their own food'],
    missing: [],
    chunks: [
      { label: 'plants make their own food', text: 'make their own food', state: 'correct' },
    ],
    complete: false,
    ...overrides,
  };
}

const base = {
  stage: 'live',
  reveal: false,
  summary: false,
  progress: progress(),
  questionId: 'q1',
  visibleCount: 1,
};

describe('said-point chips', () => {
  it('shows the current question chips on a live turn', () => {
    expect(shouldShowSaidPoints(base)).toBe(true);
  });

  it('hides the answered question chips on the follow-up prompt', () => {
    expect(
      shouldShowSaidPoints({
        ...base,
        progress: progress({ stage: 'followup', question_id: 'q1' }),
      }),
    ).toBe(false);
  });

  it('hides a progress frame that belongs to another question', () => {
    expect(
      shouldShowSaidPoints({
        ...base,
        progress: progress({ question_id: 'q2' }),
      }),
    ).toBe(false);
  });

  it('hides chips while an answer is revealing or the session is summarised', () => {
    expect(shouldShowSaidPoints({ ...base, reveal: true })).toBe(false);
    expect(shouldShowSaidPoints({ ...base, summary: true })).toBe(false);
  });

  it('hides chips when there is nothing visible to show', () => {
    expect(shouldShowSaidPoints({ ...base, visibleCount: 0 })).toBe(false);
  });
});
