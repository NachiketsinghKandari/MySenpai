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

  it('labels Hinglish answers in every recitation copy', () => {
    expect(recitationCopy('en').answerHinglish).toBe('Hinglish');
    expect(recitationCopy('hi').answerHinglish).toBe('हिंग्लिश');
    expect(recitationCopy('mr').answerHinglish).toBe('हिंग्लिश');
    expect(recitationCopy('en').answerHinglish.trim()).not.toBe('');
    expect(recitationCopy('hi').answerHinglish.trim()).not.toBe('');
    expect(recitationCopy('mr').answerHinglish.trim()).not.toBe('');
  });

  it('falls back to English when the preference is unset or unknown', () => {
    expect(uiCopyFor(null)).toBe(UI_COPY.en);
    expect(uiCopyFor(undefined)).toBe(UI_COPY.en);
    expect(uiCopyFor('kn')).toBe(UI_COPY.en);
  });

  it('keeps every control label in English whatever the app language', () => {
    for (const language of LANGUAGES) {
      expect(uiCopyFor(language)).toBe(UI_COPY.en);
    }
    const en = recitationCopy('en');
    for (const language of ['hi', 'mr'] as const) {
      const copy = recitationCopy(language);
      expect(copy.statusListening, language).toBe(en.statusListening);
      expect(copy.statusSpeaking, language).toBe(en.statusSpeaking);
      expect(copy.endSession, language).toBe(en.endSession);
      expect(copy.pauseSession, language).toBe(en.pauseSession);
      expect(copy.resumeSession, language).toBe(en.resumeSession);
      expect(copy.sessionPausedTitle, language).toBe(en.sessionPausedTitle);
      expect(copy.startPractice, language).toBe(en.startPractice);
      expect(copy.sendAnswer, language).toBe(en.sendAnswer);
      expect(copy.nextQuestion, language).toBe(en.nextQuestion);
      expect(copy.finish, language).toBe(en.finish);
      expect(copy.stopListening, language).toBe(en.stopListening);
      expect(copy.stopReading, language).toBe(en.stopReading);
      expect(copy.completeSeeSummary, language).toBe(en.completeSeeSummary);
      expect(copy.notices.backHome, language).toBe(en.notices.backHome);
      expect(copy.notices.trySoundAgain, language).toBe(en.notices.trySoundAgain);
      // Explanatory sentences still follow the language.
      expect(copy.speakingHint, language).not.toBe(en.speakingHint);
      expect(copy.sessionPausedBody, language).not.toBe(en.sessionPausedBody);
      expect(copy.notices.voiceConnectionClosed, language).not.toBe(
        en.notices.voiceConnectionClosed,
      );
    }
  });
});
