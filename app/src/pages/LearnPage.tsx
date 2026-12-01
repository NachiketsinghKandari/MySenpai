import { useCallback, useEffect, useRef, useState } from 'react';
import {
  ArrowLeft,
  ArrowRight,
  BookOpen,
  Mic,
  Volume2,
  VolumeX,
} from 'lucide-react';
import { ChapterModes } from '../components/ChapterModes';
import { Link } from '../lib/router';
import { studyRequest, ttsUrl, type ApiChapterStudy, type ApiStudyQuestion } from '../lib/api';
import { isTtsSupported, speakText, stopSpeaking } from '../lib/speech';
import { TUTOR_NAME } from '../lib/tutor';
import type { AnswerLanguage } from '../types';

export function LearnPage({ chapterId }: { chapterId: string }) {
  const [detail, setDetail] = useState<ApiChapterStudy | null>(null);
  const [loadError, setLoadError] = useState('');
  const [speakingId, setSpeakingId] = useState<string | null>(null);
  const [preparingId, setPreparingId] = useState<string | null>(null);
  const [voiceError, setVoiceError] = useState('');
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const requestRef = useRef(0);
  // The server voice is primary; the browser voice is only a fallback.
  const canSpeak = isTtsSupported();

  useEffect(() => {
    let cancelled = false;
    studyRequest(chapterId)
      .then((result) => {
        if (!cancelled) setDetail(result);
      })
      .catch((err) => {
        if (!cancelled) {
          setLoadError(err instanceof Error ? err.message : 'Chapter not found.');
        }
      });
    return () => {
      cancelled = true;
    };
  }, [chapterId]);

  const stopPlayback = useCallback(() => {
    requestRef.current += 1;
    const audio = audioRef.current;
    if (audio) {
      audio.pause();
      audio.src = '';
      audioRef.current = null;
    }
    stopSpeaking();
    setSpeakingId(null);
    setPreparingId(null);
  }, []);

  useEffect(() => {
    return () => {
      requestRef.current += 1;
      audioRef.current?.pause();
      stopSpeaking();
    };
  }, []);

  // A Hindi-medium chapter's answer must be read in Hindi; the one-shot voice
  // and the browser fallback both follow the chapter, not the UI language.
  function readbackLanguage(): AnswerLanguage {
    const language = detail?.chapter.language;
    return language === 'hi' || language === 'mr' ? language : 'en';
  }

  function playBrowserVoice(question: ApiStudyQuestion) {
    setPreparingId(null);
    if (!canSpeak) {
      setSpeakingId(null);
      setVoiceError('This browser cannot play audio.');
      return;
    }
    speakText(
      question.answer,
      readbackLanguage(),
      0.95,
      () => setSpeakingId((current) => (current === question.id ? null : current)),
      () => {
        setSpeakingId(null);
        setVoiceError('Could not play the answer. Try again.');
      },
    );
  }

  function hearAnswer(question: ApiStudyQuestion) {
    if (!question.answer) return;
    if (speakingId === question.id) {
      stopPlayback();
      return;
    }
    stopPlayback();
    setVoiceError('');
    setSpeakingId(question.id);
    setPreparingId(question.id);
    const request = requestRef.current;

    // Deepgram Flux TTS (Indian English) on the server. The <audio> element
    // starts inside the click, so mobile browsers keep the gesture.
    const audio = new Audio();
    audioRef.current = audio;
    audio.src = ttsUrl(question.answer, readbackLanguage());
    let fellBack = false;
    let started = false;
    const fallBack = () => {
      if (fellBack || request !== requestRef.current) return;
      fellBack = true;
      // Silence the server audio before any fallback so the two voices can
      // never overlap. A late abort after playback started is not a reason to
      // read the answer a second time in a different voice.
      audio.pause();
      audio.src = '';
      audioRef.current = null;
      if (started) {
        setPreparingId(null);
        setSpeakingId(null);
        setVoiceError('The answer stopped playing. Try again.');
        return;
      }
      playBrowserVoice(question);
    };
    audio.onplaying = () => {
      if (request !== requestRef.current) return;
      started = true;
      setPreparingId((current) => (current === question.id ? null : current));
    };
    audio.onended = () => {
      if (request !== requestRef.current) return;
      setSpeakingId((current) => (current === question.id ? null : current));
    };
    audio.onerror = fallBack;
    void audio.play().catch(fallBack);
  }

  if (loadError) {
    return (
      <section className="page narrow-page centered-empty">
        <span className="empty-illustration" aria-hidden="true">
          <BookOpen size={38} />
        </span>
        <h1>That chapter is not ready</h1>
        <p className="muted">{loadError}</p>
        <Link to="/" className="button button-secondary">
          Back home
        </Link>
      </section>
    );
  }

  if (!detail) {
    return (
      <div className="page learn-page learn-loading" aria-busy="true">
        <div className="skeleton skeleton-title" />
        <div className="skeleton skeleton-line" />
        <div className="skeleton skeleton-card" />
        <div className="skeleton skeleton-card" />
      </div>
    );
  }

  const { chapter, subject, questions } = detail;
  const answerLanguageName =
    chapter.language === 'hi' ? 'Hindi' : chapter.language === 'mr' ? 'Marathi' : 'English';

  return (
    <div className="page learn-page">
      <div className="learn-top">
        <Link to="/" className="back-link">
          <ArrowLeft size={17} /> Back home
        </Link>
        <ChapterModes chapterId={chapter.id} active="learn" />
      </div>

      <header className="learn-head">
        <p className="learn-kicker">
          {chapter.class_level} {subject.name}
        </p>
        <h1>{chapter.title}</h1>
        <p className="learn-summary">{chapter.summary}</p>
        {detail.assignment && (
          <p className="learn-assignment">Assigned: {detail.assignment.title}</p>
        )}
      </header>

      <div className="learn-body">
        <main className="learn-main">
          {voiceError && (
            <p className="learn-voice-error" role="alert">
              {voiceError}
            </p>
          )}
          {questions.length === 0 ? (
            <section className="learn-empty">
              <h2>No questions in this chapter yet</h2>
              <p className="muted">When the chapter has questions, their answers will appear here.</p>
            </section>
          ) : (
            <ol className="learn-list">
              {questions.map((question) => {
                const isSpeaking = speakingId === question.id;
                const isPreparing = preparingId === question.id;
                const prompt =
                  chapter.language === 'mr' && question.prompt_mr
                    ? question.prompt_mr
                    : chapter.language === 'hi' && question.prompt_hi
                      ? question.prompt_hi
                      : question.prompt;
                return (
                <li className="learn-sheet" key={question.id}>
                  <div className="learn-sheet-top">
                    <span className="learn-number">Question {question.number}</span>
                    {question.answer ? (
                      <button
                        type="button"
                        className="learn-hear"
                        onClick={() => hearAnswer(question)}
                        aria-label={
                          isPreparing
                            ? `Cancel preparing the answer to question ${question.number}`
                            : isSpeaking
                              ? `Stop reading the answer to question ${question.number}`
                              : `Hear the answer to question ${question.number}`
                        }
                      >
                        {isSpeaking || isPreparing ? (
                          <VolumeX size={16} aria-hidden="true" />
                        ) : (
                          <Volume2 size={16} aria-hidden="true" />
                        )}
                        {isPreparing ? 'Preparing…' : isSpeaking ? 'Stop' : 'Hear the answer'}
                      </button>
                    ) : null}
                  </div>
                  <h2>{prompt}</h2>
                  <p className="learn-answer">
                    {question.answer || 'No model answer is saved for this question yet.'}
                  </p>
                  {question.points.length > 0 && (
                    <ul className="learn-points" aria-label="Key points">
                      {question.points.map((point) => (
                        <li key={point}>{point}</li>
                      ))}
                    </ul>
                  )}
                </li>
                );
              })}
            </ol>
          )}

          <div className="learn-finish">
            <div>
              <strong>Ready to say them?</strong>
              <p>Practice asks the same questions, one at a time.</p>
            </div>
            <Link to={`/recite/${chapter.id}`} className="button button-primary">
              <Mic size={18} /> Practice these questions <ArrowRight size={17} />
            </Link>
          </div>
        </main>

        <aside className="learn-aside">
          <h2>Read it, then say it</h2>
          <p>
            Read one answer. Cover it and say it in your own words. {TUTOR_NAME} does not mark
            anything on this page.
          </p>
          <p className="learn-aside-note">
            {`Answers are in ${answerLanguageName}. Practice asks the same questions in ${answerLanguageName}.`}
          </p>
        </aside>
      </div>
    </div>
  );
}
