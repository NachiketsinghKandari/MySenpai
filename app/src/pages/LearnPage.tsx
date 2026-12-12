import { messageOf } from '../lib/errors';
import { useCallback, useEffect, useRef, useState } from 'react';
import { ArrowLeft, ArrowRight, Mic, Volume2, VolumeX } from 'lucide-react';
import { Link, useLocation } from '../lib/router';
import { studyRequest, ttsUrl, type ApiChapterStudy, type ApiStudyQuestion } from '../lib/api';
import { isTtsSupported, speakText, stopSpeaking } from '../lib/speech';
import { recitationCopy } from '../lib/recitationCopy';
import { asAnswerLanguage, type AnswerLanguage } from '../lib/languages';

export function LearnPage({ chapterId }: { chapterId: string }) {
  const [detail, setDetail] = useState<ApiChapterStudy | null>(null);
  const [loadError, setLoadError] = useState('');
  const [speakingId, setSpeakingId] = useState<string | null>(null);
  const [preparingId, setPreparingId] = useState<string | null>(null);
  const [voiceError, setVoiceError] = useState('');
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const requestRef = useRef(0);
  const { query } = useLocation();
  const targetQuestionId = query.get('q');
  const canSpeak = isTtsSupported();
  const copy = recitationCopy(detail?.chapter.language ?? 'en');

  useEffect(() => {
    let cancelled = false;
    studyRequest(chapterId)
      .then((result) => {
        if (!cancelled) setDetail(result);
      })
      .catch((err) => {
        if (!cancelled) {
          setLoadError(messageOf(err, copy.notices.chapterNotFound));
        }
      });
    return () => {
      cancelled = true;
    };
  }, [chapterId]);

  useEffect(() => {
    if (!detail || !targetQuestionId) return;
    const target = document.getElementById(`learn-${targetQuestionId}`);
    if (!target) return;
    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    target.scrollIntoView({ block: 'center', behavior: reduced ? 'auto' : 'smooth' });
    target.focus({ preventScroll: true });
  }, [detail, targetQuestionId]);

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

  function readbackLanguage(): AnswerLanguage {
    return asAnswerLanguage(detail?.chapter.language);
  }

  function playBrowserVoice(question: ApiStudyQuestion) {
    setPreparingId(null);
    if (!canSpeak) {
      setSpeakingId(null);
      setVoiceError(copy.learnVoiceCannotPlay);
      return;
    }
    speakText(
      question.answer,
      readbackLanguage(),
      readbackLanguage() === 'en' ? 0.95 : 1.0,
      () => setSpeakingId((current) => (current === question.id ? null : current)),
      () => {
        setSpeakingId(null);
        setVoiceError(copy.learnVoiceCouldNotPlay);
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

    const audio = new Audio();
    audioRef.current = audio;
    audio.src = ttsUrl(question.answer, readbackLanguage());
    let fellBack = false;
    let started = false;
    const fallBack = () => {
      if (fellBack || request !== requestRef.current) return;
      fellBack = true;
      audio.pause();
      audio.src = '';
      audioRef.current = null;
      if (started) {
        setPreparingId(null);
        setSpeakingId(null);
        setVoiceError(copy.learnVoiceStopped);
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
      <div className="ink-page">
        <article className="ink-card ink-focus-card">
          <h1 className="ink-page-title">{copy.notices.chapterNotReady}</h1>
          <p className="ink-meta">{loadError}</p>
          <Link to="/" className="ink-quiet">
            {copy.notices.backHome}
          </Link>
        </article>
      </div>
    );
  }

  if (!detail) {
    return (
      <div className="ink-page" aria-busy="true">
        <div className="skeleton skeleton-title" />
        <div className="skeleton skeleton-line" />
        <div className="skeleton skeleton-card" />
        <div className="skeleton skeleton-card" />
      </div>
    );
  }

  const { chapter, subject, questions } = detail;

  return (
    <div className="ink-page ink-page-has-start">
      <Link to="/" className="ink-link">
        <ArrowLeft size={15} aria-hidden="true" /> {copy.notices.backHome}
      </Link>

      <header className="ink-report-head">
        <p className="ink-kicker">
          {chapter.class_level} {subject.name}
        </p>
        <h1 className="ink-page-title">The answers</h1>
        <p className="ink-meta">
          {questions.length} question{questions.length === 1 ? '' : 's'} · Read once, then say it out loud.
        </p>
      </header>

      {voiceError && (
        <p className="ink-meta" role="alert">
          {voiceError}
        </p>
      )}

      {questions.length === 0 ? (
        <article className="ink-card ink-focus-card">
          <h2>{copy.learnEmptyTitle}</h2>
          <p className="ink-meta">{copy.learnEmptyBody}</p>
          <Link to="/" className="ink-quiet">
            {copy.notices.backHome}
          </Link>
        </article>
      ) : (
        <div className="ink-answer-list">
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
              <article
                className="ink-answer-card"
                id={`learn-${question.id}`}
                key={question.id}
                tabIndex={-1}
              >
                <div className="ink-answer-top">
                  <span className="ink-answer-number">
                    {String(question.number).padStart(2, '0')}
                  </span>
                  {question.answer ? (
                    <button
                      type="button"
                      className="ink-quiet"
                      onClick={() => hearAnswer(question)}
                      aria-label={
                        isPreparing
                          ? copy.preparingAria(question.number)
                          : isSpeaking
                            ? copy.stopReadingAria(question.number)
                            : copy.hearAnswerAria(question.number)
                      }
                    >
                      {isSpeaking || isPreparing ? (
                        <VolumeX size={16} aria-hidden="true" />
                      ) : (
                        <Volume2 size={16} aria-hidden="true" />
                      )}
                      {isPreparing
                        ? copy.preparing
                        : isSpeaking
                          ? copy.stopReading
                          : copy.hearAnswer}
                    </button>
                  ) : null}
                </div>
                <h2>{prompt}</h2>
                <p className="ink-answer-text">{question.answer || copy.learnNoAnswer}</p>
                {question.points.length > 0 && (
                  <ul className="ink-chip-row" aria-label={copy.keyPoints}>
                    {question.points.map((point) => (
                      <li key={point} className="ink-chip">
                        {point}
                      </li>
                    ))}
                  </ul>
                )}
              </article>
            );
          })}
        </div>
      )}

      {questions.length > 0 && (
        <div className="ink-start-bar">
          <div className="ink-start-bar-inner">
            <Link to={`/recite/${chapter.id}`} className="ink-primary">
              <Mic size={17} aria-hidden="true" /> {copy.startQuestion(questions.length)}
              <ArrowRight size={17} aria-hidden="true" />
            </Link>
          </div>
        </div>
      )}
    </div>
  );
}
