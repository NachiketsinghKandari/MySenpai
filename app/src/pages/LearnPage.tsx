import { messageOf } from '../lib/errors';
import { useCallback, useEffect, useRef, useState } from 'react';
import { ArrowLeft, ArrowRight, Mic, Volume2, VolumeX } from 'lucide-react';
import { Link, useLocation } from '../lib/router';
import { prefersReducedMotion } from '../lib/motion';
import { useAuth } from '../lib/auth';
import {
  narrationRequest,
  readCached,
  studyCacheKey,
  studyRequest,
  ttsUrl,
  type ApiChapterStudy,
  type ApiNarration,
  type ApiStudyQuestion,
} from '../lib/api';
import { browserRate, isTtsSupported, speakText, stopSpeaking } from '../lib/speech';
import { TUTOR_NAME } from '../lib/tutor';
import { recitationCopy } from '../lib/recitationCopy';
import { asAnswerLanguage, type AnswerLanguage } from '../lib/languages';
import { usePerfReady } from '../lib/usePerfReady';
import { useUiCopy } from '../lib/useUiCopy';
import { startTtsTiming } from '../lib/perf';
import { ChapterModes } from '../components/ChapterModes';

// A compiled clip should start in milliseconds. If the provider is having a
// bad day, say so and let the browser voice read the answer instead of
// leaving "Preparing" on screen indefinitely.
const SERVER_VOICE_TIMEOUT_MS = 8000;

export function LearnPage({ chapterId }: { chapterId: string }) {
  const [detail, setDetail] = useState<ApiChapterStudy | null>(() =>
    readCached<ApiChapterStudy>(studyCacheKey(chapterId)),
  );
  const [loadError, setLoadError] = useState('');
  const [speakingId, setSpeakingId] = useState<string | null>(null);
  const [listening, setListening] = useState(false);
  const [listenIndex, setListenIndex] = useState(0);
  const [listenBusy, setListenBusy] = useState(false);
  const listeningRef = useRef(false);
  const narrationRef = useRef<ApiNarration | null>(null);
  const listenRequestRef = useRef(0);

  useEffect(
    () => () => {
      listeningRef.current = false;
      listenRequestRef.current += 1;
    },
    [],
  );
  const [preparingId, setPreparingId] = useState<string | null>(null);
  const [voiceError, setVoiceError] = useState('');
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const requestRef = useRef(0);
  const { query } = useLocation();
  const targetQuestionId = query.get('q');
  const canSpeak = isTtsSupported();
  const { user } = useAuth();
  const copy = recitationCopy(user?.primary_language ?? 'en');
  const uiCopy = useUiCopy();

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
    const reduced = prefersReducedMotion();
    target.scrollIntoView({ block: 'center', behavior: reduced ? 'auto' : 'smooth' });
    target.focus({ preventScroll: true });
  }, [detail, targetQuestionId]);

  const stopPlayback = useCallback(() => {
    requestRef.current += 1;
    listenRequestRef.current += 1;
    listeningRef.current = false;
    const audio = audioRef.current;
    if (audio) {
      audio.pause();
      audio.src = '';
      audioRef.current = null;
    }
    stopSpeaking();
    setSpeakingId(null);
    setPreparingId(null);
    setListening(false);
  }, []);

  useEffect(() => {
    return () => {
      requestRef.current += 1;
      audioRef.current?.pause();
      stopSpeaking();
    };
  }, []);
  usePerfReady('learn', Boolean(detail || loadError));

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
      browserRate(readbackLanguage()),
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
    const timing = startTtsTiming('learn.hear_answer');
    const request = requestRef.current;

    // The server picks the voice: Sarvam for every language when configured,
    // with Deepgram as the fallback. The <audio> element starts inside the
    // click, so mobile browsers keep the gesture.
    const audio = new Audio();
    audioRef.current = audio;
    audio.src = ttsUrl(question.answer, readbackLanguage());
    let fellBack = false;
    let started = false;
    let prepareTimer: number | null = null;
    const clearPrepareTimer = () => {
      if (prepareTimer !== null) {
        window.clearTimeout(prepareTimer);
        prepareTimer = null;
      }
    };
    const fallBack = () => {
      if (fellBack) return;
      fellBack = true;
      clearPrepareTimer();
      if (request !== requestRef.current) return;
      // Silence the server audio before any fallback so the two voices can
      // never overlap. A late abort after playback started is not a reason to
      // read the answer a second time in a different voice.
      audio.pause();
      audio.src = '';
      audioRef.current = null;
      if (started) {
        timing.failed('stopped');
        setPreparingId(null);
        setSpeakingId(null);
        setVoiceError(copy.learnVoiceStopped);
        return;
      }
      timing.failed('fallback');
      playBrowserVoice(question);
    };
    audio.onplaying = () => {
      if (request !== requestRef.current) return;
      clearPrepareTimer();
      started = true;
      timing.playing();
      setPreparingId((current) => (current === question.id ? null : current));
    };
    audio.onended = () => {
      clearPrepareTimer();
      if (request !== requestRef.current) return;
      timing.ended();
      setSpeakingId((current) => (current === question.id ? null : current));
    };
    prepareTimer = window.setTimeout(fallBack, SERVER_VOICE_TIMEOUT_MS);
    audio.onerror = fallBack;
    void audio.play().catch(fallBack);
  }

  if (loadError) {
    return (
      <div className="ink-page">
        <article className="ink-card ink-focus-card">
          <h1 className="ink-page-title">{copy.notices.chapterNotReady}</h1>
          <p className="ink-meta">{loadError}</p>
          <Link to="/home" className="ink-quiet">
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

  async function toggleListen() {
    if (listeningRef.current) {
      stopPlayback();
      return;
    }
    // One stop owns both voices: starting narration silences any answer
    // playback (server audio included) before the request goes out.
    stopPlayback();
    const listenRequest = ++listenRequestRef.current;
    setListenBusy(true);
    setVoiceError('');
    try {
      if (!narrationRef.current) {
        narrationRef.current = await narrationRequest(chapterId);
      }
      // Stopped or unmounted while awaiting: never start reading late.
      if (listenRequest !== listenRequestRef.current) return;
      const paragraphs = narrationRef.current.paragraphs;
      if (!paragraphs.length) {
        setVoiceError(copy.noTextbookText);
        return;
      }
      listeningRef.current = true;
      setListening(true);
      const speakFrom = (index: number) => {
        if (listenRequest !== listenRequestRef.current) return;
        if (!listeningRef.current || index >= paragraphs.length) {
          listeningRef.current = false;
          setListening(false);
          return;
        }
        setListenIndex(index);
        speakText(
          paragraphs[index],
          chapter.language as AnswerLanguage,
          browserRate(chapter.language as AnswerLanguage),
          () => speakFrom(index + 1),
          () => {
            if (listenRequest !== listenRequestRef.current) return;
            listeningRef.current = false;
            setListening(false);
            setVoiceError(copy.learnVoiceCouldNotPlay);
          },
        );
      };
      speakFrom(0);
    } catch (err) {
      setVoiceError(messageOf(err, copy.noTextbookText));
    } finally {
      setListenBusy(false);
    }
  }

  return (
    <div className="ink-page ink-page-has-start">
      <div className="chapter-mode-row">
        <Link to="/home" className="ink-link">
          <ArrowLeft size={15} aria-hidden="true" /> {copy.notices.backHome}
        </Link>
        <ChapterModes chapterId={chapter.id} active="learn" />
      </div>

      <header className="ink-report-head">
        <p className="ink-kicker">
          {chapter.class_level} {subject.name} · {chapter.title}
        </p>
        <h1 className="ink-page-title">The answers</h1>
        <p className="ink-meta">
          {questions.length} question{questions.length === 1 ? '' : 's'} · Read once, then say it out loud.
        </p>
        <p className="learn-summary">{chapter.summary}</p>
        {detail.assignment && (
          <p className="learn-assignment">{copy.learnAssigned(detail.assignment.title)}</p>
        )}
        <button
          type="button"
          className="button button-secondary button-small"
          onClick={() => void toggleListen()}
          disabled={listenBusy || !isTtsSupported()}
        >
          {listening ? (
            <>
              <VolumeX size={16} aria-hidden="true" /> {copy.stopListening}
            </>
          ) : (
            <>
              <Volume2 size={16} aria-hidden="true" /> {copy.listenChapter}
            </>
          )}
        </button>
        {listening && narrationRef.current?.paragraphs[listenIndex] && (
          <p className="learn-summary" aria-live="polite">
            {narrationRef.current.paragraphs[listenIndex]}
          </p>
        )}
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
          <Link to="/home" className="ink-quiet">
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
                  : chapter.language === 'hinglish' && question.prompt_hinglish
                    ? question.prompt_hinglish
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
