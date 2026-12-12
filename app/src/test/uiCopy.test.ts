import { describe, expect, it } from 'vitest';

import { UI_COPY, uiCopyFor } from '../lib/navigation';

const LANGUAGES = ['en', 'hinglish', 'hi', 'mr'] as const;
const KEYS = [
  'backHome',
  'read',
  'practice',
  'chapterMode',
  'readAnswers',
  'start',
  'continue',
] as const;

describe('app-language copy', () => {
  it('has every navigation word in every language', () => {
    expect(Object.keys(UI_COPY)).toEqual([...LANGUAGES]);
    for (const language of LANGUAGES) {
      for (const key of KEYS) {
        expect(UI_COPY[language][key].trim(), `${language}.${key}`).not.toBe('');
      }
    }
  });

  it('falls back to English when the preference is unset or unknown', () => {
    expect(uiCopyFor(null)).toBe(UI_COPY.en);
    expect(uiCopyFor(undefined)).toBe(UI_COPY.en);
    expect(uiCopyFor('kn')).toBe(UI_COPY.en);
  });

  it('writes Hindi and Marathi in their own words, not English', () => {
    for (const language of ['hi', 'mr'] as const) {
      for (const key of KEYS) {
        expect(UI_COPY[language][key], `${language}.${key}`).not.toBe(
          UI_COPY.en[key],
        );
      }
    }
  });
});
