import { useEffect, useRef, useState } from 'react';
import { asAnswerLanguage } from '../lib/languages';
import {
  createRecognizer,
  isSpeechSupported,
  type SpeechRecognitionLike,
} from '../lib/speech';

interface DictationError {
  index: number;
  message: string;
}

interface AnswerDictation {
  supported: boolean;
  dictatingIndex: number | null;
  error: DictationError | null;
  clearError: () => void;
  stop: () => void;
  toggle: (index: number, currentAnswer: string) => void;
}

/**
 * Browser dictation for one review answer field (U3/S6): say the corrected
 * answer into the same text typing edits. Recognition is client-side only;
 * the words land in the caller's state, so the import payload is unchanged.
 * Unsupported browsers simply get no mic button (the hook reports it).
 */
export function useAnswerDictation({
  language,
  onText,
}: {
  language: string | undefined;
  onText: (index: number, value: string) => void;
}): AnswerDictation {
  const [dictatingIndex, setDictatingIndex] = useState<number | null>(null);
  const [error, setError] = useState<DictationError | null>(null);
  const recognizerRef = useRef<SpeechRecognitionLike | null>(null);
  const baseRef = useRef('');
  const finalsRef = useRef('');
  const supported = isSpeechSupported();

  useEffect(
    () => () => {
      recognizerRef.current?.abort();
      recognizerRef.current = null;
    },
    [],
  );

  // Stop without a new target: the caller uses this before typing into the
  // dictated field or removing a question, either of which would otherwise
  // let a late speech result overwrite text at a stale array index.
  function stop() {
    recognizerRef.current?.abort();
    recognizerRef.current = null;
    setDictatingIndex(null);
  }

  function toggle(index: number, currentAnswer: string) {
    if (dictatingIndex === index) {
      recognizerRef.current?.stop();
      setDictatingIndex(null);
      return;
    }
    recognizerRef.current?.abort();
    const recognizer = createRecognizer(asAnswerLanguage(language));
    if (!recognizer) return;
    recognizerRef.current = recognizer;
    baseRef.current = currentAnswer;
    finalsRef.current = '';
    setError(null);
    const isCurrent = () => recognizerRef.current === recognizer;
    recognizer.onresult = (event) => {
      if (!isCurrent()) return;
      let interim = '';
      for (let i = event.resultIndex; i < event.results.length; i += 1) {
        const result = event.results[i];
        const transcript = result[0]?.transcript ?? '';
        if (result.isFinal) {
          finalsRef.current = `${finalsRef.current} ${transcript}`.trim();
        } else {
          interim += transcript;
        }
      }
      const value = [baseRef.current.trim(), finalsRef.current.trim(), interim.trim()]
        .filter(Boolean)
        .join(' ');
      onText(index, value);
    };
    recognizer.onend = () => {
      if (!isCurrent()) return;
      setDictatingIndex(null);
      recognizerRef.current = null;
    };
    recognizer.onerror = (event) => {
      if (!isCurrent() || event.error === 'aborted') return;
      setDictatingIndex(null);
      setError({
        index,
        message:
          event.error === 'not-allowed' || event.error === 'service-not-allowed'
            ? 'The microphone is blocked. Type the answer instead.'
            : event.error === 'no-speech'
              ? 'No speech was heard. Tap the mic again, or type instead.'
              : 'Dictation is not available right now. Type the answer instead.',
      });
    };
    recognizer.onstart = () => {
      if (isCurrent()) setDictatingIndex(index);
    };
    recognizer.start();
  }

  return {
    supported,
    dictatingIndex,
    error,
    clearError: () => setError(null),
    stop,
    toggle,
  };
}
