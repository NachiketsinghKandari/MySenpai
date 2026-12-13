import { messageOf } from '../lib/errors';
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
import { Link, useLocation } from '../lib/router';
import { prefersReducedMotion } from '../lib/motion';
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
  // The report's weak-spot chips arrive as /learn/<chapter>?q=<question>.
  const { query } = useLocation();
  const targetQuestionId = query.get('q');
  // The server voice is primary; the browser voice is only a fallback.
  const canSpeak = isTtsSupported();
  const copy = recitationCopy(detail?.chapter.language ?? 'en');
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

  // A Hindi-medium chapter's answer must be read in Hindi; the one-shot voice
  // and the browser fallback both follow the chapter, not the UI language.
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
      <section className="page narrow-page centered-empty">
        <span className="empty-illustration" aria-hidden="true">
          <BookOpen size={38} />
        </span>
        <h1>{copy.notices.chapterNotReady}</h1>
        <p className="muted">{loadError}</p>
        <Link to="/" className="button button-secondary">
          {uiCopy.backHome}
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
    chapter.language === 'hi'
      ? copy.answerHindi
      : chapter.language === 'mr'
        ? copy.answerMarathi
        : chapter.language === 'hinglish'
          ? copy.answerHinglish
          : copy.answerEnglish;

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
    <div className="page learn-page">
      <div className="learn-top">
        <Link to="/" className="back-link">
          <ArrowLeft size={17} /> {uiCopy.backHome}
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

      <div className="learn-body">
        <div className="learn-main">
          {voiceError && (
            <p className="learn-voice-error" role="alert">
              {voiceError}
            </p>
          )}
          {questions.length === 0 ? (
            <section className="learn-empty">
              <h2>{copy.learnEmptyTitle}</h2>
              <p className="muted">{copy.learnEmptyBody}</p>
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
                      : chapter.language === 'hinglish' && question.prompt_hinglish
                        ? question.prompt_hinglish
                        : question.prompt;
                return (
                <li
                  className={`learn-sheet${targetQuestionId === question.id ? ' is-target' : ''}`}
                  id={`learn-${question.id}`}
                  key={question.id}
                  tabIndex={-1}
                >
                  <div className="learn-sheet-top">
                    <span className="learn-number">{copy.learnQuestionNumber(question.number)}</span>
                    {question.answer ? (
                      <button
                        type="button"
                        className="learn-hear"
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
                  <p className="learn-answer">
                    {question.answer || copy.learnNoAnswer}
                  </p>
                  {question.points.length > 0 && (
                    <ul className="learn-points" aria-label={copy.keyPoints}>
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
              <strong>{copy.learnReadyTitle}</strong>
              <p>{copy.learnReadyBody}</p>
            </div>
            <Link to={`/recite/${chapter.id}`} className="button button-primary">
              <Mic size={18} /> {copy.learnPracticeCta} <ArrowRight size={17} />
            </Link>
          </div>
        </div>

        <aside className="learn-aside">
          <h2>{copy.learnAsideTitle}</h2>
          <p>{copy.learnAsideBody(TUTOR_NAME)}</p>
          <p className="learn-aside-note">
            {copy.learnAsideLanguage(answerLanguageName)}
          </p>
        </aside>
      </div>
    </div>
  );
}
