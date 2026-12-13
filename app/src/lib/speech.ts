import { languageOption, type AnswerLanguage } from './languages';

export type SpeechLocale = 'en-IN' | 'hi-IN' | 'mr-IN';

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

/**
 * True where neither getUserMedia nor SpeechRecognition can run.
 *
 * localhost is a secure context, so this only fires on a LAN address or a
 * plain-http domain — the usual first VPS deploy. The browser's own error
 * ("not allowed", "audio-capture") sends people looking at permissions.
 */
export function voiceNeedsSecureOrigin(): boolean {
  return typeof window !== 'undefined' && !window.isSecureContext;
}

export function localeForLanguage(language: AnswerLanguage): SpeechLocale {
  return languageOption(language).locale;
}

export function languageLabel(language: AnswerLanguage): string {
  return languageOption(language).nativeLabel;
}

/** The one browser-voice pace: Hindi/Marathi at natural speed, English and
 * Hinglish a little faster. speakText still clamps every rate to ≤1.15. */
export function browserRate(language: AnswerLanguage): number {
  return language === 'hi' || language === 'mr' ? 1.0 : 1.15;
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
    candidates.find((voice) => /india|hindi|marathi/i.test(voice.name) || /-IN$/i.test(voice.lang)) ??
    candidates[0] ??
    null
  );
}

const SPEECH_CHUNK_MAX = 120;

/**
 * Split text into speakable chunks of at most ~120 characters, on sentence
 * boundaries. Chrome stops a single long utterance after ~15 seconds, which
 * truncates long model answers; sequential short utterances do not.
 */
export function speechChunks(text: string): string[] {
  // Split only where a terminator is followed by whitespace, so decimal
  // points ("3.14") and abbreviations without a following space survive
  // verbatim instead of being re-joined as "3. 14". No lookbehind: Safari
  // before 16.4 cannot compile it and would lose speech entirely, so the
  // terminator is captured and re-attached instead.
  const sentences: string[] = [];
  const pieces = text.split(/([.!?।॥])\s+/);
  for (let index = 0; index < pieces.length; index += 2) {
    const sentence = `${pieces[index] ?? ''}${pieces[index + 1] ?? ''}`.trim();
    if (sentence) sentences.push(sentence);
  }
  const chunks: string[] = [];
  let current = '';
  const push = (piece: string) => {
    if (piece.trim()) chunks.push(piece.trim());
  };
  for (const raw of sentences) {
    const sentence = raw.trim();
    if (!sentence) continue;
    if (sentence.length > SPEECH_CHUNK_MAX) {
      push(current);
      current = '';
      let rest = sentence;
      while (rest.length > SPEECH_CHUNK_MAX) {
        let cut = rest.lastIndexOf(' ', SPEECH_CHUNK_MAX);
        if (cut < SPEECH_CHUNK_MAX / 2) cut = SPEECH_CHUNK_MAX;
        push(rest.slice(0, cut));
        rest = rest.slice(cut).trim();
      }
      current = rest;
    } else if ((current ? `${current} ` : '').length + sentence.length > SPEECH_CHUNK_MAX) {
      push(current);
      current = sentence;
    } else {
      current = current ? `${current} ${sentence}` : sentence;
    }
  }
  push(current);
  return chunks;
}

/**
 * Speaks text without ever opening the mic, one sentence-chunk at a time.
 * The callback carries a sequence id so exam pages can ignore stale onend
 * events after a barge-in or navigation.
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
  const chunks = speechChunks(text);
  if (!chunks.length) {
    onEnd?.();
    return sequence;
  }
  const clampedRate = Math.min(1.15, Math.max(0.7, rate || 0.95));
  let index = 0;
  const speakNext = () => {
    if (sequence !== speechSequence) return;
    if (index >= chunks.length) {
      activeUtterance = null;
      onEnd?.();
      return;
    }
    const utterance = new SpeechSynthesisUtterance(chunks[index]);
    index += 1;
    utterance.lang = localeForLanguage(language);
    // Re-pick per chunk: on the first tap the async voice list may still be
    // empty (primeVoices races it); later chunks then get the Indian voice
    // instead of inheriting the first chunk's fallback for the whole answer.
    const voice = pickIndianVoice(localeForLanguage(language));
    if (voice) utterance.voice = voice;
    utterance.rate = clampedRate;
    utterance.pitch = 1.02;
    utterance.onstart = () => {
      if (sequence !== speechSequence) return;
      if (index === 1) onStart?.();
    };
    utterance.onend = () => {
      if (sequence !== speechSequence) return;
      speakNext();
    };
    utterance.onerror = (event) => {
      if (sequence !== speechSequence) return;
      activeUtterance = null;
      onError?.(event.error || 'speech-error');
      onEnd?.();
    };
    activeUtterance = utterance;
    window.speechSynthesis.speak(utterance);
  };
  speakNext();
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

let voicesPrimed = false;

/**
 * Kick off voice loading at startup. Chrome (and friends) return an empty
 * voice list until loading finishes and fire `voiceschanged`; without this
 * listener a fast first tap finds no voices and pickIndianVoice gives up.
 */
export function primeVoices(): void {
  if (!isTtsSupported() || voicesPrimed) return;
  voicesPrimed = true;
  window.speechSynthesis.getVoices();
  window.speechSynthesis.addEventListener(
    'voiceschanged',
    () => {
      // Re-read so the loaded list is the one pickIndianVoice sees.
      window.speechSynthesis.getVoices();
    },
    { once: true },
  );
}

/**
 * Speak a silent utterance inside a user gesture. iOS Safari keeps
 * speechSynthesis locked until it has been exercised from a handler, unlike
 * WebAudio contexts which resume() alone unlocks.
 */
export function primeSpeechSynthesis(): void {
  if (!isTtsSupported()) return;
  try {
    const utterance = new SpeechSynthesisUtterance(' ');
    utterance.volume = 0;
    window.speechSynthesis.speak(utterance);
  } catch {
    // Priming is best-effort insurance; real playback surfaces its own errors.
  }
}
