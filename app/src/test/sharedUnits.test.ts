import { describe, expect, it } from 'vitest';

import { CLASS_LEVELS, DEFAULT_CLASS_LEVEL } from '../lib/classes';
import { messageOf } from '../lib/errors';
import { ANSWER_LANGUAGES, asAnswerLanguage } from '../lib/languages';
import { browserRate } from '../lib/speech';

describe('shared frontend units', () => {
  it('keeps the language list aligned with the backend registry', () => {
    expect(ANSWER_LANGUAGES).toEqual(['en', 'hi', 'hinglish', 'mr']);
  });

  it('falls back to English for an unsupported language', () => {
    expect(asAnswerLanguage('kn')).toBe('en');
    expect(asAnswerLanguage(undefined)).toBe('en');
  });

  it('returns an error message only when there is one', () => {
    expect(messageOf(new Error('Nope.'), 'Fallback.')).toBe('Nope.');
    expect(messageOf('not an error', 'Fallback.')).toBe('Fallback.');
  });

  it('gives the browser voice one rate rule per language', () => {
    expect(browserRate('en')).toBe(1.15);
    expect(browserRate('hinglish')).toBe(1.15);
    expect(browserRate('hi')).toBe(1.0);
    expect(browserRate('mr')).toBe(1.0);
  });

  it('has one class-level list with a valid default', () => {
    expect(CLASS_LEVELS).toEqual([
      'Class 2',
      'Class 3',
      'Class 4',
      'Class 5',
      'Class 6',
      'Class 7',
      'Class 8',
      'Class 9',
      'Class 10',
      'Class 11',
      'Class 12',
    ]);
    expect(CLASS_LEVELS).toContain(DEFAULT_CLASS_LEVEL);
  });
});
