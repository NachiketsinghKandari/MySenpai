import { describe, expect, it } from 'vitest';

import { UI_COPY, uiCopyFor } from '../lib/navigation';
import { recitationCopy } from '../lib/recitationCopy';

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

  it('labels Hinglish answers in English in every recitation copy', () => {
    for (const language of LANGUAGES) {
      expect(recitationCopy(language).answerHinglish.trim(), language).toBe('Hinglish');
    }
  });

  it('falls back to English when the preference is unset or unknown', () => {
    expect(uiCopyFor(null)).toBe(UI_COPY.en);
    expect(uiCopyFor(undefined)).toBe(UI_COPY.en);
    expect(uiCopyFor('kn')).toBe(UI_COPY.en);
  });

  it('reads every chrome key in English whatever the language', () => {
    for (const language of LANGUAGES) {
      expect(uiCopyFor(language)).toBe(UI_COPY.en);
    }
    const en = recitationCopy('en');
    for (const language of ['hi', 'mr'] as const) {
      const copy = recitationCopy(language);
      expect(copy, language).toBe(en);
      expect(copy.statusListening, language).toBe('Listening');
      expect(copy.endSession, language).toBe('End session');
      expect(copy.completePartialLine(1, 4), language).toBe(en.completePartialLine(1, 4));
      expect(copy.speakingHint, language).toBe(en.speakingHint);
    }
  });
});
