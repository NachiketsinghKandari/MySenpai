/** The one frontend language list. Mirrors api/app/tutor/language/registry.py. */
export type AnswerLanguage = 'en' | 'hi' | 'hinglish' | 'mr';
export type ExamLanguage = AnswerLanguage;

export interface LanguageOption {
  value: AnswerLanguage;
  /** English label for teacher/admin surfaces. */
  label: string;
  /** Learner-facing label. */
  nativeLabel: string;
  locale: 'en-IN' | 'hi-IN' | 'mr-IN';
  questionLanguage: ExamLanguage;
}

export const LANGUAGE_OPTIONS: readonly LanguageOption[] = [
  {
    value: 'en',
    label: 'English',
    nativeLabel: 'English',
    locale: 'en-IN',
    questionLanguage: 'en',
  },
  {
    value: 'hi',
    label: 'Hindi',
    nativeLabel: 'हिन्दी',
    locale: 'hi-IN',
    questionLanguage: 'hi',
  },
  {
    value: 'hinglish',
    label: 'Hinglish',
    nativeLabel: 'Hinglish',
    locale: 'en-IN',
    questionLanguage: 'hinglish',
  },
  {
    value: 'mr',
    label: 'Marathi',
    nativeLabel: 'मराठी',
    locale: 'mr-IN',
    questionLanguage: 'mr',
  },
];

export const ANSWER_LANGUAGES: readonly AnswerLanguage[] = LANGUAGE_OPTIONS.map(
  (option) => option.value,
);

/** The app-language options, in the order a child meets them. */
export const PRIMARY_LANGUAGE_OPTIONS: readonly LanguageOption[] = [
  LANGUAGE_OPTIONS.find((option) => option.value === 'en')!,
  LANGUAGE_OPTIONS.find((option) => option.value === 'hinglish')!,
  LANGUAGE_OPTIONS.find((option) => option.value === 'hi')!,
  LANGUAGE_OPTIONS.find((option) => option.value === 'mr')!,
];

export function asAnswerLanguage(value: string | undefined): AnswerLanguage {
  return ANSWER_LANGUAGES.includes(value as AnswerLanguage)
    ? (value as AnswerLanguage)
    : 'en';
}

export function languageOption(value: string): LanguageOption {
  return (
    LANGUAGE_OPTIONS.find((option) => option.value === value) ?? LANGUAGE_OPTIONS[0]
  );
}

export function languageLabel(value: string): string {
  return languageOption(value).nativeLabel;
}

export function adminLanguageLabel(value: string): string {
  return languageOption(value).label;
}
