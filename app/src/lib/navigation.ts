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
 * The same words the child meets on Home, Read, and Practice. The
 * translations below are retained as reference, but control labels never
 * change with the app language (see uiCopyFor): the same buttons read
 * identically wherever the child meets them. Chapter content and the
 * tutor's voice stay in the chapter's language.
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

/**
 * Controls stay in English whatever the app-language preference: Start,
 * Continue, Read answers and friends are the same words in the same spots
 * every time, so the child's button vocabulary never shifts. (Explanatory
 * sentences elsewhere still follow the preference.)
 */
export function uiCopyFor(_language: string | null | undefined): UiCopy {
  return UI_COPY.en;
}
