import type { AnswerLanguage, ExamLanguage } from './languages';

export type SpeechLocale = 'en-IN' | 'hi-IN' | 'mr-IN' | 'kn-IN';

export interface SpeechRecognitionResultLike {
  isFinal: boolean;
  0: { transcript: string; confidence: number };
  length: number;
}

export interface SpeechRecognitionEventLike {
  resultIndex: number;
  results: {
    length: number;
    [index: number]: SpeechRecognitionResultLike;
  };
}

export interface SpeechRecognitionLike {
  lang: string;
  continuous: boolean;
  interimResults: boolean;
  maxAlternatives: number;
  start: () => void;
  stop: () => void;
  abort: () => void;
  onstart: (() => void) | null;
  onend: (() => void) | null;
  onerror: ((event: { error: string; message?: string }) => void) | null;
  onresult: ((event: SpeechRecognitionEventLike) => void) | null;
}

type SpeechRecognitionConstructor = new () => SpeechRecognitionLike;

interface SpeechWindow extends Window {
  SpeechRecognition?: SpeechRecognitionConstructor;
  webkitSpeechRecognition?: SpeechRecognitionConstructor;
}

export function isSpeechSupported(): boolean {
  if (typeof window === 'undefined') return false;
  const speechWindow = window as SpeechWindow;
  return Boolean(speechWindow.SpeechRecognition || speechWindow.webkitSpeechRecognition);
}

export function isTtsSupported(): boolean {
  return typeof window !== 'undefined' && 'speechSynthesis' in window;
}

export function localeForLanguage(language: AnswerLanguage): SpeechLocale {
  switch (language) {
    case 'hi':
      return 'hi-IN';
    case 'mr':
      return 'mr-IN';
    case 'kn':
      return 'kn-IN';
    default:
      return 'en-IN';
  }
}

export function questionLanguageFor(answerLanguage: AnswerLanguage): ExamLanguage {
  if (answerLanguage === 'hi') return 'hi';
  if (answerLanguage === 'hinglish') return 'hinglish';
  return 'en';
}

export function languageLabel(language: AnswerLanguage): string {
  switch (language) {
    case 'hi':
      return 'हिन्दी';
    case 'hinglish':
      return 'Hinglish';
    case 'mr':
      return 'मराठी';
    case 'kn':
      return 'ಕನ್ನಡ';
    default:
      return 'English';
  }
}

let activeUtterance: SpeechSynthesisUtterance | null = null;
let speechSequence = 0;

export function stopSpeaking(): void {
  speechSequence += 1;
  activeUtterance = null;
  if (isTtsSupported()) window.speechSynthesis.cancel();
}

export function pickIndianVoice(locale: SpeechLocale): SpeechSynthesisVoice | null {
  if (!isTtsSupported()) return null;
  const voices = window.speechSynthesis.getVoices();
  if (!voices.length) return null;
  const languagePrefix = locale.split('-')[0];
  const exact = voices.filter((voice) => voice.lang.toLowerCase() === locale.toLowerCase());
  const family = voices.filter((voice) => voice.lang.toLowerCase().startsWith(languagePrefix.toLowerCase()));
  const candidates = exact.length ? exact : family;
  return (
    candidates.find((voice) => /india|hindi|marathi|kannada/i.test(voice.name) || /-IN$/i.test(voice.lang)) ??
    candidates[0] ??
    null
  );
}

/**
 * Speaks text without ever opening the mic. The callback carries a sequence id so
 * exam pages can ignore stale onend events after a barge-in or navigation.
 */
export function speakText(
  text: string,
  language: AnswerLanguage,
  rate: number,
  onEnd?: () => void,
  onError?: (error: string) => void,
  onStart?: () => void,
): number {
  if (!isTtsSupported()) {
    onError?.('unsupported');
    onEnd?.();
    return 0;
  }
  stopSpeaking();
  const sequence = speechSequence;
  const utterance = new SpeechSynthesisUtterance(text);
  utterance.lang = localeForLanguage(language);
  const voice = pickIndianVoice(localeForLanguage(language));
  if (voice) utterance.voice = voice;
  utterance.rate = Math.min(1.15, Math.max(0.7, rate || 0.95));
  utterance.pitch = 1.02;
  utterance.onstart = () => {
    if (sequence !== speechSequence) return;
    onStart?.();
  };
  utterance.onend = () => {
    if (sequence !== speechSequence) return;
    activeUtterance = null;
    onEnd?.();
  };
  utterance.onerror = (event) => {
    if (sequence !== speechSequence) return;
    activeUtterance = null;
    onError?.(event.error || 'speech-error');
    onEnd?.();
  };
  activeUtterance = utterance;
  window.speechSynthesis.speak(utterance);
  return sequence;
}

export function isSpeaking(): boolean {
  return isTtsSupported() && (window.speechSynthesis.speaking || Boolean(activeUtterance));
}

export function createRecognizer(language: AnswerLanguage): SpeechRecognitionLike | null {
  if (!isSpeechSupported()) return null;
  const speechWindow = window as SpeechWindow;
  const Recognition = speechWindow.SpeechRecognition ?? speechWindow.webkitSpeechRecognition;
  if (!Recognition) return null;
  const recognition = new Recognition();
  recognition.lang = localeForLanguage(language);
  recognition.continuous = false;
  recognition.interimResults = true;
  recognition.maxAlternatives = 1;
  return recognition;
}

export async function requestMicrophoneAccess(): Promise<
  { ok: true } | { ok: false; reason: 'unsupported' | 'denied' | 'missing' | 'error'; message: string }
> {
  if (!isSpeechSupported()) {
    return {
      ok: false,
      reason: 'unsupported',
      message:
        'Voice answers are not available in this browser. You can still type every answer — nothing is blocked.',
    };
  }
  if (!navigator.mediaDevices?.getUserMedia) {
    return {
      ok: false,
      reason: 'unsupported',
      message: 'This browser cannot reach the microphone. Typing works just as well.',
    };
  }
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    stream.getTracks().forEach((track) => track.stop());
    return { ok: true };
  } catch (error) {
    const name = error instanceof DOMException ? error.name : '';
    if (name === 'NotAllowedError' || name === 'SecurityError') {
      return {
        ok: false,
        reason: 'denied',
        message:
          'The mic is blocked. You can type your answers instead. To use voice later, allow the mic in your browser settings.',
      };
    }
    if (name === 'NotFoundError' || name === 'DevicesNotFoundError') {
      return {
        ok: false,
        reason: 'missing',
        message: 'I could not find a microphone on this device. Typing still works.',
      };
    }
    return {
      ok: false,
      reason: 'error',
      message: 'The mic did not start. No problem — use the typing box below.',
    };
  }
}

export function friendlySpeechError(error: string): string {
  switch (error) {
    case 'not-allowed':
    case 'service-not-allowed':
      return 'The mic is blocked. You can type your answer instead.';
    case 'no-speech':
      return 'I did not hear anything. Tap the mic and try again, or type instead.';
    case 'audio-capture':
      return 'No microphone was found. Typing is always available.';
    case 'network':
      return 'Voice recognition needs a connection in this browser. You can type instead.';
    case 'aborted':
      return '';
    default:
      return 'I could not catch that. Try once more, or type your answer.';
  }
}

export function primeVoices(): void {
  if (!isTtsSupported()) return;
  window.speechSynthesis.getVoices();
}
