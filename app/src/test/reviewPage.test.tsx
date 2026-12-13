// @vitest-environment happy-dom
import { act } from 'react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

const reviewDue = vi.hoisted(() => vi.fn());

vi.mock('../lib/api', () => ({ reviewDueRequest: reviewDue }));

import {
  ReviewPage,
  groupChaptersBySubject,
  joinNames,
  reviewCaption,
  reviewHref,
  reviewQuestionCount,
  scopeDueCount,
} from '../pages/ReviewPage';
import { flushAsync, mountReact } from './renderRoot';

const CAPS = { '5': 5, '10': 10 };

const DUE = {
  total_due: 6,
  // Only 4 of the 6 due are in the mix session's language; the picker must
  // promise from the selectable partition, never from total_due.
  selectable_count: 4,
  question_caps: { '5': 5, '10': 10 },
  mix_subject_names: ['Science', 'Mathematics'],
  subjects: [
    { subject_id: 'sub-sci', name: 'Science', due_count: 4, selectable_count: 3 },
    { subject_id: 'sub-math', name: 'Mathematics', due_count: 2, selectable_count: 2 },
  ],
  chapters: [
    {
      chapter_id: 'ch-1',
      title: 'Nutrition in plants',
      subject_id: 'sub-sci',
      subject_name: 'Science',
      language: 'en',
      due_count: 3,
    },
    {
      chapter_id: 'ch-2',
      title: 'Respiration in organisms',
      subject_id: 'sub-sci',
      subject_name: 'Science',
      language: 'en',
      due_count: 2,
    },
    {
      chapter_id: 'ch-3',
      title: 'Fractions',
      subject_id: 'sub-math',
      subject_name: 'Mathematics',
      language: 'en',
      due_count: 1,
    },
  ],
};

async function renderReview() {
  mountReact(<ReviewPage />);
  await flushAsync();
  await flushAsync();
}

describe('review count helpers', () => {
  it('caps the set at the payload cap for the chosen minutes', () => {
    expect(reviewQuestionCount(6, CAPS, 5)).toBe(5);
    expect(reviewQuestionCount(6, CAPS, 10)).toBe(6);
    expect(reviewQuestionCount(4, CAPS, 10)).toBe(4);
    expect(reviewQuestionCount(0, CAPS, 5)).toBe(0);
  });

  it('does not invent a cap the payload did not send', () => {
    expect(reviewQuestionCount(6, { '5': 5 }, 10)).toBe(6);
  });

  it('counts selectable questions per scope, not all-language due totals', () => {
    expect(scopeDueCount(DUE, 'mix', '')).toBe(4);
    expect(scopeDueCount(DUE, 'subject', 'sub-sci')).toBe(3);
    expect(scopeDueCount(DUE, 'subject', 'sub-math')).toBe(2);
    expect(scopeDueCount(DUE, 'chapter', 'ch-3')).toBe(1);
    expect(scopeDueCount(DUE, 'chapter', 'missing')).toBe(0);
  });

  it('writes the minutes caption from the caps', () => {
    expect(reviewCaption(6, CAPS)).toBe(
      '5 minutes takes 5 questions. 10 minutes takes all 6 due.',
    );
    expect(reviewCaption(12, CAPS)).toBe(
      '5 minutes takes 5 questions. 10 minutes takes 10 questions.',
    );
    expect(reviewCaption(1, CAPS)).toBe(
      '5 minutes takes 1 question. 10 minutes takes 1 question.',
    );
  });

  it('builds the recite review href from the selection', () => {
    expect(reviewHref('mix', '', 5)).toBe(
      '/recite/review?scope=mix&scope_id=&minutes=5',
    );
    expect(reviewHref('chapter', 'ch-1', 10)).toBe(
      '/recite/review?scope=chapter&scope_id=ch-1&minutes=10',
    );
  });

  it('joins subject names for the mix meta line', () => {
    expect(joinNames([])).toBe('');
    expect(joinNames(['Science'])).toBe('Science');
    expect(joinNames(['Science', 'Mathematics'])).toBe('Science and Mathematics');
    expect(joinNames(['Science', 'Mathematics', 'English'])).toBe(
      'Science, Mathematics and English',
    );
  });

  it('groups chapters under their subject in payload order', () => {
    const groups = groupChaptersBySubject(DUE.chapters);
    expect(groups.map((group) => group.subjectName)).toEqual([
      'Science',
      'Mathematics',
    ]);
    expect(groups[0].chapters.map((chapter) => chapter.chapter_id)).toEqual([
      'ch-1',
      'ch-2',
    ]);
    expect(groups[1].chapters).toHaveLength(1);
  });
});

describe('ReviewPage', () => {
  beforeEach(() => {
    reviewDue.mockReset();
  });

  it('renders the picker with one gold start for the mix default', async () => {
    reviewDue.mockResolvedValue(DUE);
    await renderReview();
    const text = document.body.textContent ?? '';
    expect(text).toContain('Due for review');
    expect(text).toContain('4 questions are ready to say again.');
    expect(text).toContain('Mix everything');
    expect(text).toContain('Start review: 4 questions');
    const gold = document.querySelector('a.ink-review-start');
    expect(gold?.getAttribute('href')).toBe(
      '/recite/review?scope=mix&scope_id=&minutes=5',
    );
    const back = document.querySelector('a.ink-review-back');
    expect(back?.getAttribute('href')).toBe('/home');
    expect(back?.textContent).toContain('Back to home');
  });

  it('updates the gold count when 10 minutes is picked', async () => {
    reviewDue.mockResolvedValue(DUE);
    await renderReview();
    const ten = document.querySelectorAll('input[name="review-minutes"]')[1];
    await act(async () => {
      ten?.dispatchEvent(new MouseEvent('click', { bubbles: true }));
    });
    await flushAsync();
    expect(document.body.textContent ?? '').toContain(
      'Start review: 4 questions',
    );
  });

  it('shows the nothing-due state with no gold button', async () => {
    reviewDue.mockResolvedValue({
      total_due: 0,
      selectable_count: 0,
      question_caps: { '5': 5, '10': 10 },
      mix_subject_names: [],
      subjects: [],
      chapters: [],
    });
    await renderReview();
    const text = document.body.textContent ?? '';
    expect(text).toContain('Nothing is due right now.');
    expect(text).toContain(
      'Senpai will bring the next question back here when it is due.',
    );
    expect(text).not.toContain('Start review');
    expect(document.querySelector('a.ink-review-start')).toBeNull();
    const back = document.querySelector('a.ink-review-back');
    expect(back?.getAttribute('href')).toBe('/home');
    expect(back?.textContent).toContain('Back to home');
  });

  it('shows a quiet error with retry and never the raw error text', async () => {
    reviewDue.mockRejectedValue(new Error('raw-secret-detail'));
    await renderReview();
    const text = document.body.textContent ?? '';
    expect(text).toContain('Senpai could not load your due questions.');
    expect(text).toContain('Try again');
    expect(text).not.toContain('raw-secret-detail');
    const back = document.querySelector('a.ink-review-back');
    expect(back?.getAttribute('href')).toBe('/home');
    expect(back?.textContent).toContain('Back to home');
  });
});
