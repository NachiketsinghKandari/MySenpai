/** App-language copy for navigation and chapter actions. */
import type { PrimaryLanguage } from './api';

export interface UiCopy {
  backHome: string;
  read: string;
  practice: string;
  chapterMode: string;
  readAnswers: string;
  start: string;
  continue: string;
}

/**
 * The same six words the child meets on Home, Read, and Practice. Chapter
 * content and the tutor's voice stay in the chapter's language; only this
 * frame follows the app-language preference.
 */
export const UI_COPY: Record<PrimaryLanguage, UiCopy> = {
  en: {
    backHome: 'Back to home',
    read: 'Read',
    practice: 'Practice',
    chapterMode: 'Chapter mode',
    readAnswers: 'Read answers',
    start: 'Start',
    continue: 'Continue',
  },
  hinglish: {
    backHome: 'Ghar wapas',
    read: 'Padho',
    practice: 'Practice',
    chapterMode: 'Chapter mode',
    readAnswers: 'Jawab padho',
    start: 'Shuru karo',
    continue: 'Jari rakho',
  },
  hi: {
    backHome: 'घर वापस',
    read: 'पढ़ें',
    practice: 'अभ्यास',
    chapterMode: 'अध्याय मोड',
    readAnswers: 'जवाब पढ़ें',
    start: 'शुरू करें',
    continue: 'जारी रखें',
  },
  mr: {
    backHome: 'घरी परत',
    read: 'वाचा',
    practice: 'सराव',
    chapterMode: 'धडा मोड',
    readAnswers: 'उत्तरे वाचा',
    start: 'सुरू करा',
    continue: 'सुरू ठेवा',
  },
};

/** English covers an unset preference and any unknown value. */
export function uiCopyFor(language: string | null | undefined): UiCopy {
  if (language && Object.hasOwn(UI_COPY, language)) {
    return UI_COPY[language as PrimaryLanguage];
  }
  return UI_COPY.en;
}
