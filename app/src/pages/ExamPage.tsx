import { useEffect, useRef, useState } from 'react';
import {
  ArrowLeft,
  ArrowRight,
  BookOpen,
  Check,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  CircleHelp,
  Clock3,
  Headphones,
  Info,
  Lightbulb,
  Mic,
  MicOff,
  Pause,
  Play,
  RotateCcw,
  ShieldCheck,
  Sparkles,
  Square,
  Volume2,
  X,
  XCircle,
} from 'lucide-react';
import type { AnswerRecord, Attempt, Material, Question } from '../types';
import { Modal } from '../components/Modal';
import { TaraAvatar } from '../components/TaraAvatar';
import { Link, navigate, useLocation } from '../lib/router';
import {
  getActiveAttempt,
  getAttempt,
  getMaterial,
  completeAttempt,
  updateAttempt,
  useStore,
} from '../lib/store';
import { gradeAnswer, type GradeResult } from '../lib/grader';
import {
  createRecognizer,
  friendlySpeechError,
  isSpeechSupported,
  isTtsSupported,
  languageLabel,
  speakText,
  stopSpeaking,
} from '../lib/speech';
import {
  examCopy,
  feedbackHeadline,
} from '../lib/examCopy';
import type { SpeechRecognitionLike } from '../lib/speech';

type Stage = 'answer' | 'review' | 'feedback' | 'bonus' | 'bonus-review' | 'bonus-done';
type MicStatus = 'idle' | 'listening' | 'denied' | 'unsupported' | 'error';
type MicMode = 'main' | 'bonus';
type SilenceState = 'none' | 'nudge' | 'hint';

function localizedQuestion(question: Question, material: Material, language: Attempt['language']): string {
  if (material.source === 'upload') return question.prompt.en;
  return question.prompt[language] ?? question.prompt.en;
}

function localizedHint(question: Question, material: Material, language: Attempt['language']): string {
  if (material.source === 'upload') return question.hint.en;
  return question.hint[language] ?? question.hint.en;
}

function localizedFollowUp(question: Question, material: Material, language: Attempt['language']): string | null {
  if (!question.followUp) return null;
  if (material.source === 'upload') return question.followUp.en;
  return question.followUp[language] ?? question.followUp.en;
}

function resultFromRecord(question: Question, record: AnswerRecord | undefined): GradeResult | null {
  if (!record) return null;
  if (record.skipped) return null;
  return gradeAnswer(question, record.transcript);
}

function RedirectToReport({ attemptId }: { attemptId: string }) {
  useEffect(() => {
    navigate(`/report/${attemptId}`, { replace: true });
  }, [attemptId]);
  return (
    <div className="exam-missing">
      <span className="empty-illustration">📖</span>
      <h1>Opening your report…</h1>
    </div>
  );
}

export function ExamPage({ materialId }: { materialId: string }) {
  const store = useStore();
  const { query } = useLocation();
  const material = getMaterial(materialId);
  const requestedAttempt = getAttempt(query.get('attempt') ?? undefined);
  const activeAttempt = getActiveAttempt(materialId);
  const attempt = requestedAttempt?.materialId === materialId ? requestedAttempt : activeAttempt;
  const studentId = store.profile.studentId;

  if (!material) {
    return (
      <div className="exam-missing">
        <span className="empty-illustration">🔎</span>
        <h1>I can&apos;t find that study card</h1>
        <p className="muted">It may have been reset. Your saved answers are not lost.</p>
        <Link to="/" className="button button-primary">
          Go home
        </Link>
      </div>
    );
  }

  if (!attempt || attempt.studentId !== studentId) {
    return (
      <div className="exam-missing">
        <span className="empty-illustration">🌱</span>
        <h1>No test is underway</h1>
        <p className="muted">Choose a language and a few questions, then Tara will begin.</p>
        <Link to={`/practice?material=${material.id}`} className="button button-primary">
          Set up my oral test <ArrowRight size={17} />
        </Link>
        <Link to="/" className="text-link">
          <ArrowLeft size={15} /> Back home
        </Link>
      </div>
    );
  }

  if (attempt.status === 'completed') {
    return <RedirectToReport attemptId={attempt.id} />;
  }

  return <ExamRunner material={material} attempt={attempt} />;
}

function ExamRunner({ material, attempt }: { material: Material; attempt: Attempt }) {
  const store = useStore();
  const questions = attempt.questionIds
    .map((id) => material.questions.find((question) => question.id === id))
    .filter((question): question is Question => Boolean(question));
  const safeInitialIndex = Math.max(0, Math.min(attempt.currentIndex, questions.length - 1));
  const initialQuestion = questions[safeInitialIndex];
  const initialRecord = initialQuestion
    ? attempt.answers.find((answer) => answer.questionId === initialQuestion.id)
    : undefined;

  const [currentIndex, setCurrentIndex] = useState(safeInitialIndex);
  const [stage, setStage] = useState<Stage>(initialRecord ? 'feedback' : 'answer');
  const [result, setResult] = useState<GradeResult | null>(
    initialQuestion ? resultFromRecord(initialQuestion, initialRecord) : null,
  );
  const [draft, setDraft] = useState(initialRecord?.transcript ?? '');
  const [bonusDraft, setBonusDraft] = useState(initialRecord?.followUpAnswer ?? '');
  const [typedOpen, setTypedOpen] = useState(!isSpeechSupported());
  const [hintVisible, setHintVisible] = useState(Boolean(initialRecord?.hintShown));
  const [notesOpen, setNotesOpen] = useState(true);
  const [micStatus, setMicStatus] = useState<MicStatus>(
    isSpeechSupported() ? 'idle' : 'unsupported',
  );
  const [silence, setSilence] = useState<SilenceState>('none');
  const [notice, setNotice] = useState('');
  const [liveTranscript, setLiveTranscript] = useState('');
  const [confidence, setConfidence] = useState<number | undefined>(undefined);
  const [speaking, setSpeaking] = useState(false);
  const [paused, setPaused] = useState(false);
  const [endConfirmOpen, setEndConfirmOpen] = useState(false);
  const [skipConfirmOpen, setSkipConfirmOpen] = useState(false);
  const [bonusSaved, setBonusSaved] = useState(Boolean(initialRecord?.followUpAnswer));

  const recognitionRef = useRef<SpeechRecognitionLike | null>(null);
  const listeningRef = useRef(false);
  const finalTranscriptRef = useRef('');
  const interimTranscriptRef = useRef('');
  const confidencesRef = useRef<number[]>([]);
  const silenceTimers = useRef<number[]>([]);
  const permissionDeniedRef = useRef(false);
  const activeModeRef = useRef<MicMode>('main');
  const pausedRef = useRef(false);
  const ttsTokenRef = useRef(0);
  const speakingRef = useRef(false);
  const textAreaRef = useRef<HTMLTextAreaElement>(null);
  const mountedRef = useRef(true);
  const initialSpeechStarted = useRef(false);

  const question = questions[currentIndex];
  const copy = examCopy[attempt.language];
  const headline = result ? feedbackHeadline(result.verdict, attempt.language) : '';
  const currentAnswer = question
    ? attempt.answers.find((answer) => answer.questionId === question.id)
    : undefined;
  const isLast = currentIndex >= questions.length - 1;
  const answeredCount = attempt.answers.length;
  const marksSoFar = attempt.answers.reduce((sum, answer) => sum + answer.score, 0);
  const followUpText = question ? localizedFollowUp(question, material, attempt.language) : null;
  const isLowConfidence = confidence !== undefined && confidence > 0 && confidence < 0.65;

  pausedRef.current = paused;

  function clearSilenceTimers() {
    silenceTimers.current.forEach((timer) => window.clearTimeout(timer));
    silenceTimers.current = [];
  }

  function stopTara() {
    ttsTokenRef.current += 1;
    stopSpeaking();
    speakingRef.current = false;
    setSpeaking(false);
  }

  function readAloud(text: string, onDone?: () => void, languageOverride?: Attempt['language']) {
    ttsTokenRef.current += 1;
    stopSpeaking();
    const token = ttsTokenRef.current;
    if (!isTtsSupported()) {
      speakingRef.current = false;
      setSpeaking(false);
      onDone?.();
      return;
    }
    speakingRef.current = true;
    setSpeaking(true);
    speakText(text, languageOverride ?? attempt.language, store.profile.voiceRate, () => {
      if (!mountedRef.current || token !== ttsTokenRef.current) return;
      speakingRef.current = false;
      setSpeaking(false);
      onDone?.();
    });
  }

  function abortListening(clearNotice = true) {
    clearSilenceTimers();
    listeningRef.current = false;
    if (recognitionRef.current) {
      try {
        recognitionRef.current.abort();
      } catch {
        // Recognition may already have ended.
      }
      recognitionRef.current = null;
    }
    if (mountedRef.current) {
      setMicStatus(isSpeechSupported() ? 'idle' : 'unsupported');
      setLiveTranscript('');
      if (clearNotice) setNotice('');
    }
  }

  useEffect(() => {
    mountedRef.current = true;
    if (initialQuestion && !initialRecord) {
      if (initialSpeechStarted.current) return;
      initialSpeechStarted.current = true;
      const prompt = localizedQuestion(initialQuestion, material, attempt.language);
      const timer = window.setTimeout(() => {
        readAloud(prompt);
      }, 250);
      return () => {
        window.clearTimeout(timer);
      };
    }
    return undefined;
    // Only the initial question is read automatically.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    return () => {
      mountedRef.current = false;
      ttsTokenRef.current += 1;
      stopSpeaking();
      clearSilenceTimers();
      if (recognitionRef.current) {
        try {
          recognitionRef.current.abort();
        } catch {
          // no-op
        }
      }
    };
  }, []);

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape' && !paused) {
        setEndConfirmOpen(false);
        setSkipConfirmOpen(false);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [paused]);

  function startNudgeTimers() {
    clearSilenceTimers();
    const nudgeTimer = window.setTimeout(() => {
      if (!listeningRef.current) return;
      setSilence('nudge');
    }, 8000);
    const hintTimer = window.setTimeout(() => {
      if (!listeningRef.current) return;
      setSilence('hint');
    }, 20000);
    silenceTimers.current = [nudgeTimer, hintTimer];
  }

  function startListening(mode: MicMode) {
    if (pausedRef.current) return;
    if (permissionDeniedRef.current) {
      setTypedOpen(true);
      setNotice(copy.micDenied);
      return;
    }
    if (!isSpeechSupported()) {
      setMicStatus('unsupported');
      setTypedOpen(true);
      setNotice(copy.micUnsupported);
      return;
    }
    stopTara();
    abortListening(false);
    activeModeRef.current = mode;
    setStage(mode === 'main' ? 'answer' : 'bonus');
    setNotice('');
    setSilence('none');
    setLiveTranscript('');
    setDraft('');
    setTypedOpen(false);
    finalTranscriptRef.current = '';
    interimTranscriptRef.current = '';
    confidencesRef.current = [];
    const recognition = createRecognizer(attempt.answerLanguage);
    if (!recognition) {
      setMicStatus('unsupported');
      setTypedOpen(true);
      setNotice(copy.micUnsupported);
      return;
    }
    recognitionRef.current = recognition;
    let recognitionError = '';

    recognition.onstart = () => {
      if (!mountedRef.current) return;
      listeningRef.current = true;
      setMicStatus('listening');
      startNudgeTimers();
    };

    recognition.onresult = (event) => {
      if (!mountedRef.current) return;
      setSilence('none');
      setNotice('');
      clearSilenceTimers();
      startNudgeTimers();
      let finalPart = finalTranscriptRef.current;
      let interimPart = '';
      for (let index = event.resultIndex; index < event.results.length; index += 1) {
        const item = event.results[index];
        const transcript = item[0]?.transcript ?? '';
        if (item.isFinal) {
          finalPart += ` ${transcript}`;
          if (typeof item[0]?.confidence === 'number') {
            confidencesRef.current.push(item[0].confidence);
          }
        } else {
          interimPart += ` ${transcript}`;
        }
      }
      finalTranscriptRef.current = finalPart.replace(/\s+/g, ' ').trim();
      interimTranscriptRef.current = interimPart.replace(/\s+/g, ' ').trim();
      setLiveTranscript(`${finalTranscriptRef.current} ${interimTranscriptRef.current}`.trim());
    };

    recognition.onerror = (event) => {
      recognitionError = event.error;
      if (event.error === 'aborted') return;
      clearSilenceTimers();
      listeningRef.current = false;
      if (!mountedRef.current) return;
      setMicStatus('idle');
      if (event.error === 'not-allowed' || event.error === 'service-not-allowed') {
        permissionDeniedRef.current = true;
        setMicStatus('denied');
        setTypedOpen(true);
        setNotice(friendlySpeechError(event.error));
        return;
      }
      const friendly = friendlySpeechError(event.error);
      if (event.error === 'no-speech') {
        setSilence('nudge');
        setTypedOpen(true);
        setNotice(copy.silenceNudge);
      } else if (friendly) {
        setNotice(friendly);
        setTypedOpen(true);
        if (event.error === 'audio-capture') {
          setMicStatus('denied');
        } else if (event.error === 'network') {
          setMicStatus('error');
        }
      }
    };

    recognition.onend = () => {
      clearSilenceTimers();
      const wasListening = listeningRef.current;
      listeningRef.current = false;
      if (!mountedRef.current) return;
      if (recognitionRef.current === recognition) recognitionRef.current = null;
      setMicStatus((current) => (current === 'denied' ? 'denied' : isSpeechSupported() ? 'idle' : 'unsupported'));
      const heard = `${finalTranscriptRef.current} ${interimTranscriptRef.current}`.trim();
      setLiveTranscript('');
      if (!heard && ['not-allowed', 'service-not-allowed', 'audio-capture', 'network'].includes(recognitionError)) {
        return;
      }
      if (!wasListening && !heard) {
        if (recognitionError === 'no-speech' || recognitionError === 'aborted') {
          if (recognitionError === 'no-speech') setNotice(copy.silenceNudge);
          return;
        }
      }
      if (heard) {
        const average =
          confidencesRef.current.length > 0
            ? confidencesRef.current.reduce((sum, value) => sum + value, 0) /
              confidencesRef.current.length
            : undefined;
        setConfidence(average);
        setDraft(heard);
        setStage(mode === 'main' ? 'review' : 'bonus-review');
        setTypedOpen(false);
      } else {
        setSilence('nudge');
        setTypedOpen(true);
        if (recognitionError !== 'no-speech') setNotice(copy.silenceNudge);
      }
    };

    try {
      recognition.start();
    } catch {
      setMicStatus('error');
      setTypedOpen(true);
      setNotice(copy.micUnsupported);
    }
  }

  function stopListening() {
    if (recognitionRef.current) {
      try {
        recognitionRef.current.stop();
      } catch {
        // Already stopped.
      }
    }
  }

  function answerNow() {
    if (permissionDeniedRef.current) {
      setTypedOpen(true);
      setNotice(copy.micDenied);
      return;
    }
    startListening('main');
  }

  function submitAnswer() {
    if (!question) return;
    const transcript = draft.trim();
    if (!transcript) {
      setNotice(copy.emptyAnswer);
      setTypedOpen(true);
      textAreaRef.current?.focus();
      return;
    }
    stopTara();
    abortListening(false);
    const graded = gradeAnswer(question, transcript);
    const record: AnswerRecord = {
      questionId: question.id,
      transcript,
      score: graded.score,
      maxScore: 10,
      verdict: graded.verdict,
      landedPointIds: graded.landedPoints.map((point) => point.id),
      missedPointIds: graded.missedPoints.map((point) => point.id),
      trapIds: graded.trapsTriggered.map((trap) => trap.id),
      feedback: graded.feedback,
      correction: graded.correction,
      skipped: false,
      hintShown: hintVisible,
      confidence,
      answeredAt: new Date().toISOString(),
    };
    const otherAnswers = attempt.answers.filter((answer) => answer.questionId !== question.id);
    updateAttempt({
      ...attempt,
      answers: [...otherAnswers, record],
      currentIndex,
    });
    setResult(graded);
    setStage('feedback');
    setSilence('none');
    setNotice('');
    setTypedOpen(false);
    if (graded.isIDontKnow) setHintVisible(true);
    const speakCopy =
      attempt.language === 'en'
        ? `${feedbackHeadline(graded.verdict, 'en')} ${graded.feedback}`
        : feedbackHeadline(graded.verdict, attempt.language);
    readAloud(speakCopy);
  }

  function submitBonus() {
    if (!question || !currentAnswer) {
      setStage('feedback');
      return;
    }
    const text = bonusDraft.trim();
    if (!text) {
      setNotice(copy.emptyAnswer);
      textAreaRef.current?.focus();
      return;
    }
    stopTara();
    abortListening(false);
    const updated: AnswerRecord = { ...currentAnswer, followUpAnswer: text };
    updateAttempt({
      ...attempt,
      answers: attempt.answers.map((answer) => (answer.questionId === question.id ? updated : answer)),
    });
    setBonusSaved(true);
    setStage('bonus-done');
    setNotice('');
  }

  function persistIndex(nextIndex: number) {
    updateAttempt({ ...attempt, currentIndex: nextIndex });
  }

  function resetForQuestion() {
    setDraft('');
    setBonusDraft('');
    setResult(null);
    setTypedOpen(!isSpeechSupported());
    setHintVisible(false);
    setConfidence(undefined);
    setNotice('');
    setSilence('none');
    setLiveTranscript('');
    setBonusSaved(false);
    setStage('answer');
    setMicStatus(isSpeechSupported() ? 'idle' : 'unsupported');
  }

  function moveToNext() {
    if (isLast) {
      finishTest();
      return;
    }
    stopTara();
    abortListening(false);
    const nextIndex = currentIndex + 1;
    const nextQuestion = questions[nextIndex];
    setCurrentIndex(nextIndex);
    persistIndex(nextIndex);
    resetForQuestion();
    const autoListen =
      store.profile.autoListen &&
      !pausedRef.current &&
      Boolean(getAttempt(attempt.id)?.answers.length);
    const prompt = localizedQuestion(nextQuestion, material, attempt.language);
    readAloud(prompt, () => {
      if (autoListen && !pausedRef.current) startListening('main');
    });
  }

  function finishTest(closeModals = true) {
    stopTara();
    abortListening(false);
    if (closeModals) {
      setEndConfirmOpen(false);
      setSkipConfirmOpen(false);
    }
    const latest = getAttempt(attempt.id) ?? attempt;
    completeAttempt(latest);
    navigate(`/report/${attempt.id}`);
  }

  function openEndConfirm() {
    stopTara();
    abortListening(false);
    setEndConfirmOpen(true);
  }

  function skipQuestion() {
    setSkipConfirmOpen(false);
    stopTara();
    abortListening(false);
    if (isLast) {
      finishTest();
      return;
    }
    const nextIndex = currentIndex + 1;
    setCurrentIndex(nextIndex);
    persistIndex(nextIndex);
    resetForQuestion();
    const prompt = localizedQuestion(questions[nextIndex], material, attempt.language);
    readAloud(prompt);
    setSkipConfirmOpen(false);
  }

  function retryQuestion() {
    if (!question) return;
    stopTara();
    abortListening(false);
    updateAttempt({
      ...attempt,
      answers: attempt.answers.filter((answer) => answer.questionId !== question.id),
      currentIndex,
    });
    setResult(null);
    setDraft('');
    setBonusDraft('');
    setBonusSaved(false);
    setStage('answer');
    setHintVisible(false);
    setTypedOpen(false);
    setConfidence(undefined);
    setSilence('none');
    setNotice('');
    const prompt = localizedQuestion(question, material, attempt.language);
    readAloud(prompt);
  }

  function tryBonus() {
    if (!question || !currentAnswer) return;
    stopTara();
    abortListening(false);
    setStage('bonus');
    setTypedOpen(!isSpeechSupported());
    setNotice('');
    setSilence('none');
    setBonusDraft('');
    setTypedOpen(false);
    if (followUpText) readAloud(followUpText);
  }

  function skipBonus() {
    stopTara();
    abortListening(false);
    moveToNext();
  }

  function togglePause() {
    if (!paused) {
      stopTara();
      abortListening(false);
      setPaused(true);
    } else {
      setPaused(false);
    }
  }

  function switchToEnglish() {
    stopTara();
    abortListening(false);
    const updatedAttempt: Attempt = { ...attempt, language: 'en', answerLanguage: 'en' };
    updateAttempt(updatedAttempt);
    const currentQ = questions[currentIndex];
    if (currentQ) {
      readAloud(
        localizedQuestion(currentQ, material, 'en'),
        undefined,
        'en',
      );
    }
  }

  function focusWords() {
    setTypedOpen(true);
    window.setTimeout(() => {
      textAreaRef.current?.focus();
      textAreaRef.current?.select();
    }, 50);
  }

  if (!question) {
    return (
      <div className="exam-missing">
        <h1>That question is missing</h1>
        <p className="muted">Your other answers are safe.</p>
        <button type="button" className="button button-primary" onClick={() => finishTest()}>
          Finish and see report
        </button>
      </div>
    );
  }

  const prompt = localizedQuestion(question, material, attempt.language);
  const hint = localizedHint(question, material, attempt.language);
  const answerLanguageName = languageLabel(attempt.answerLanguage);
  const progressPercent = Math.round(((currentIndex + (stage === 'feedback' || stage === 'bonus-done' ? 1 : 0)) / questions.length) * 100);
  const isBonusStage = stage === 'bonus' || stage === 'bonus-review' || stage === 'bonus-done';
  const reviewTitle = micStatus === 'idle' ? copy.readback : copy.readback;
  const actionNextLabel = isLast ? copy.finish : copy.next;

  return (
    <div className="exam-page">
      <header className="exam-topbar">
        <Link to="/" className="exam-brand" aria-label="Oral Buddy home">
          <span className="mini-brand-mark">🌿</span>
          <span>
            <strong>Oral Buddy</strong>
            <small>with Tara</small>
          </span>
        </Link>
        <div className="exam-title">
          <span>{material.classLevel} · {material.subject}</span>
          <strong>{material.title}</strong>
        </div>
        <div className="exam-top-actions">
          <span className="exam-marks">
            <Sparkles size={15} /> {marksSoFar} marks
          </span>
          <button type="button" className="button button-quiet button-small" onClick={togglePause}>
            {paused ? <Play size={16} /> : <Pause size={16} />}
            {paused ? copy.resume : copy.pause}
          </button>
          <button type="button" className="button button-quiet button-small" onClick={openEndConfirm}>
            <Square size={15} /> {copy.endEarly}
          </button>
        </div>
      </header>

      <div className="exam-progress-shell">
        <div className="exam-progress-bar" role="progressbar" aria-valuemin={0} aria-valuemax={questions.length} aria-valuenow={currentIndex + 1} aria-label={`Question ${currentIndex + 1} of ${questions.length}`}>
          <span style={{ width: `${progressPercent}%` }} />
        </div>
        <div className="exam-progress-meta">
          <strong>{copy.questionOf(currentIndex + 1, questions.length)}</strong>
          <div className="progress-dots" aria-hidden="true">
            {questions.map((candidate, index) => {
              const answered = attempt.answers.some((answer) => answer.questionId === candidate.id);
              return (
                <span
                  key={candidate.id}
                  className={`progress-dot ${answered ? 'is-done' : ''} ${index === currentIndex ? 'is-current' : ''}`}
                >
                  {answered ? <Check size={11} /> : index + 1}
                </span>
              );
            })}
          </div>
          <span className="exam-answered-count">
            {answeredCount}/{questions.length} answered
          </span>
        </div>
      </div>

      {paused ? (
        <section className="exam-pause-screen">
          <div className="pause-orbit" aria-hidden="true">
            ☕
          </div>
          <h1>{copy.pauseOverlayTitle}</h1>
          <p>{copy.pauseOverlayBody}</p>
          <div className="pause-actions">
            <button type="button" className="button button-primary button-large" onClick={togglePause}>
              <Play size={19} /> {copy.resume}
            </button>
            <button type="button" className="button button-secondary" onClick={openEndConfirm}>
              {copy.endEarly}
            </button>
          </div>
          <div className="pause-notes">
            <strong>{copy.taraNotes}</strong>
            <p>{material.taraNotes[0]}</p>
          </div>
        </section>
      ) : (
        <div className="exam-layout">
          <section className="exam-main" aria-live="polite">
            <div className="exam-question-meta">
              <span className={`type-badge type-${question.type}`}>{question.type.replace('-', ' / ')}</span>
              <span className="soft-note">
                <Clock3 size={14} /> No timer
              </span>
              <span className="soft-note">
                <Headphones size={14} /> {copy.answerLanguageLabel}: {answerLanguageName}
              </span>
              {attempt.language !== 'en' && (
                <button type="button" className="inline-language-switch" onClick={switchToEnglish}>
                  {copy.alsoInEnglish}
                </button>
              )}
            </div>

            <article className={`exam-question-card ${speaking ? 'tara-is-speaking' : ''}`}>
              <div className="question-speaker">
                <TaraAvatar size="medium" speaking={speaking} />
                <div>
                  <span className="speaker-name">Tara</span>
                  <span className="speaker-status">
                    {speaking ? copy.speaking : 'Your examiner'}
                  </span>
                </div>
                <button
                  type="button"
                  className="hear-again-button"
                  onClick={() => {
                    if (stage === 'bonus' && followUpText) {
                      readAloud(followUpText);
                    } else {
                      readAloud(prompt);
                    }
                  }}
                >
                  <Volume2 size={16} /> {copy.hearAgain}
                </button>
              </div>

              <div className="question-copy">
                <p className="eyebrow">
                  {isBonusStage ? copy.bonusTag : `Question ${currentIndex + 1}`}
                </p>
                <h1 className="exam-question-text">
                  {isBonusStage ? followUpText : prompt}
                </h1>
                {speaking && <p className="speaking-hint">{copy.tapToStop}</p>}
              </div>

              {hintVisible && stage !== 'bonus' && stage !== 'bonus-review' && stage !== 'bonus-done' && (
                <div className="hint-callout">
                  <Lightbulb size={20} />
                  <div>
                    <strong>{copy.hintTitle}</strong>
                    <p>{hint}</p>
                  </div>
                  <button type="button" className="icon-button" onClick={() => setHintVisible(false)} aria-label={copy.hideHint}>
                    <X size={17} />
                  </button>
                </div>
              )}

              {stage === 'answer' && (
                <>
                  {micStatus === 'denied' || micStatus === 'unsupported' ? (
                    <div className="mic-blocked">
                      <span className="blocked-icon">
                        <MicOff size={26} />
                      </span>
                      <div>
                        <strong>{micStatus === 'denied' ? copy.micDenied : copy.micUnsupported}</strong>
                        <p>
                          Use the writing box below. The grader reads your ideas, not your accent.
                        </p>
                      </div>
                    </div>
                  ) : (
                    <>
                      <div className="voice-zone">
                        <button
                          type="button"
                          className={`mic-orb ${micStatus === 'listening' ? 'is-listening' : ''}`}
                          onClick={() => {
                            if (micStatus === 'listening') stopListening();
                            else answerNow();
                          }}
                          aria-label={micStatus === 'listening' ? copy.doneTalking : copy.answerNow}
                        >
                          <span className="mic-ring ring-one" aria-hidden="true" />
                          <span className="mic-ring ring-two" aria-hidden="true" />
                          {micStatus === 'listening' ? <Square size={31} /> : <Mic size={36} />}
                        </button>
                        <div className="voice-copy">
                          <strong>
                            {micStatus === 'listening'
                              ? copy.listening
                              : speaking
                                ? copy.tapToStop
                                : copy.answerNow}
                          </strong>
                          <p>
                            {micStatus === 'listening'
                              ? 'Speak in your own words. Tap stop when you have finished.'
                              : 'Tap the big mic. Tara stops talking so she can listen.'}
                          </p>
                          {micStatus === 'listening' && (
                            <div className="live-transcript" aria-live="polite">
                              <span className="live-dot" />
                              {liveTranscript || '…'}
                            </div>
                          )}
                        </div>
                      </div>
                      {micStatus === 'listening' && (
                        <button type="button" className="button button-primary done-talking" onClick={stopListening}>
                          <Square size={16} /> {copy.doneTalking}
                        </button>
                      )}
                    </>
                  )}

                  {silence === 'nudge' && (
                    <div className="gentle-nudge">
                      <CircleHelp size={18} />
                      <span>{copy.silenceNudge}</span>
                    </div>
                  )}
                  {silence === 'hint' && !hintVisible && (
                    <div className="gentle-nudge hint-offer">
                      <Lightbulb size={18} />
                      <span>{copy.silenceHintOffer}</span>
                    </div>
                  )}
                  {notice && (
                    <div className="inline-notice" role="status">
                      <Info size={17} />
                      <span>{notice}</span>
                    </div>
                  )}

                  {typedOpen && (
                    <div className="typing-fallback">
                      <label htmlFor="typed-answer">{copy.typeInstead}</label>
                      <textarea
                        id="typed-answer"
                        ref={textAreaRef}
                        value={draft}
                        onChange={(event) => setDraft(event.target.value)}
                        placeholder={copy.typePlaceholder}
                        rows={4}
                      />
                      <div className="typing-actions">
                        <span className="soft-note">
                          <ShieldCheck size={14} /> The idea is graded, not spelling or accent.
                        </span>
                        <button type="button" className="button button-primary" onClick={submitAnswer}>
                          <CheckCircle2 size={17} /> {copy.checkAnswer}
                        </button>
                      </div>
                    </div>
                  )}

                  <div className="exam-controls">
                    {!typedOpen && (
                      <button type="button" className="button button-secondary" onClick={() => setTypedOpen(true)}>
                        <Mic size={17} /> {copy.typeInstead}
                      </button>
                    )}
                    {typedOpen && (
                      <button type="button" className="button button-ghost" onClick={() => setTypedOpen(false)}>
                        {copy.hideTyping}
                      </button>
                    )}
                    <button
                      type="button"
                      className={`button button-hint ${hintVisible ? 'is-on' : ''}`}
                      onClick={() => {
                        setHintVisible((visible) => !visible);
                        setSilence('none');
                      }}
                    >
                      <Lightbulb size={17} /> {hintVisible ? copy.hideHint : copy.hint}
                    </button>
                    <button
                      type="button"
                      className="button button-ghost skip-button"
                      onClick={() => {
                        stopTara();
                        stopListening();
                        setSkipConfirmOpen(true);
                      }}
                    >
                      {copy.skip}
                    </button>
                  </div>
                  <p className="auto-listen-note">
                    <ShieldCheck size={14} />
                    {store.profile.autoListen
                      ? 'Auto-listen is on and opens only after Tara finishes speaking.'
                      : 'You choose when the mic opens. Nothing is listening in the background.'}
                  </p>
                </>
              )}

              {stage === 'review' && (
                <div className="readback-card">
                  <div className="readback-title">
                    <span className="readback-icon">
                      <Headphones size={22} />
                    </span>
                    <div>
                      <p className="eyebrow">{reviewTitle}</p>
                      <h2>Check my words before marking</h2>
                    </div>
                  </div>
                  {isLowConfidence && (
                    <div className="inline-notice low-confidence">
                      <Info size={17} />
                      <span>{copy.lowConfidence}</span>
                    </div>
                  )}
                  <textarea
                    ref={textAreaRef}
                    value={draft}
                    onChange={(event) => setDraft(event.target.value)}
                    rows={5}
                    aria-label={copy.fixWords}
                  />
                  <p className="soft-note">
                    <ShieldCheck size={14} /> This will only be graded after you tap check. Nothing is
                    marked from the microphone guess.
                  </p>
                  <div className="readback-actions">
                    <button type="button" className="button button-secondary" onClick={focusWords}>
                      {copy.fixWords}
                    </button>
                    <button type="button" className="button button-ghost" onClick={() => startListening('main')}>
                      <Mic size={17} /> {copy.answerNow}
                    </button>
                    <button type="button" className="button button-primary" onClick={submitAnswer}>
                      <CheckCircle2 size={17} /> {copy.checkAnswer}
                    </button>
                  </div>
                  {notice && (
                    <div className="inline-notice" role="status">
                      <Info size={17} /> {notice}
                    </div>
                  )}
                </div>
              )}

              {stage === 'feedback' && result && (
                <div className={`feedback-card feedback-${result.verdict}`}>
                  <div className="feedback-heading">
                    <span className={`feedback-mark feedback-mark-${result.verdict}`}>
                      {result.verdict === 'correct' ? <Check size={28} /> : result.verdict === 'partial' ? <Sparkles size={26} /> : <Lightbulb size={27} />}
                    </span>
                    <div>
                      <h2>{headline}</h2>
                      <p className="feedback-score-line">
                        <strong>{result.score}/{result.maxScore}</strong> marks ·{' '}
                        {result.verdict === 'correct'
                          ? 'Clear and source-grounded'
                          : result.verdict === 'partial'
                            ? 'Some important ideas landed'
                            : 'Let us build this idea'}
                      </p>
                    </div>
                  </div>

                  <p className="feedback-body">{result.feedback}</p>

                  {result.correction && (
                    <div className="correction-callout">
                      <span>
                        <Lightbulb size={18} /> {copy.correction}
                      </span>
                      <p>{result.correction}</p>
                    </div>
                  )}

                  <div className="point-columns">
                    <div className="point-panel point-landed">
                      <h3>
                        <CheckCircle2 size={17} /> {copy.pointsLanded}
                      </h3>
                      {result.landedPoints.length ? (
                        <ul>
                          {result.landedPoints.map((point) => (
                            <li key={point.id}>
                              <Check size={14} /> {point.label}
                            </li>
                          ))}
                        </ul>
                      ) : (
                        <p className="muted">No key point landed yet. That is okay — retrying is how it clicks.</p>
                      )}
                    </div>
                    <div className="point-panel point-missed">
                      <h3>
                        <CircleHelp size={17} /> {copy.pointsMissed}
                      </h3>
                      {result.missedPoints.length ? (
                        <ul>
                          {result.missedPoints.map((point) => (
                            <li key={point.id}>
                              <span className="point-dot" /> {point.label}
                            </li>
                          ))}
                        </ul>
                      ) : (
                        <p className="muted">Nothing missed. You covered the key ideas.</p>
                      )}
                    </div>
                  </div>

                  {result.isIDontKnow && hintVisible && (
                    <div className="hint-callout">
                      <Lightbulb size={20} />
                      <div>
                        <strong>{copy.hintTitle}</strong>
                        <p>{hint}</p>
                      </div>
                    </div>
                  )}

                  <div className="feedback-quote">
                    <span>You said</span>
                    <p>“{currentAnswer?.transcript || draft}”</p>
                  </div>

                  {bonusSaved && (
                    <p className="bonus-saved-note">
                      <Sparkles size={16} /> {copy.followUpAnswered}
                    </p>
                  )}

                  <div className="feedback-actions">
                    <button type="button" className="button button-ghost" onClick={retryQuestion}>
                      <RotateCcw size={16} /> {copy.retry}
                    </button>
                    {followUpText && !bonusSaved && (
                      <button type="button" className="button button-amber" onClick={tryBonus}>
                        <Sparkles size={17} /> {copy.tryBonus}
                      </button>
                    )}
                    <button type="button" className="button button-primary" onClick={moveToNext}>
                      {actionNextLabel} <ArrowRight size={17} />
                    </button>
                  </div>
                </div>
              )}

              {stage === 'bonus' && followUpText && (
                <div className="bonus-card">
                  <p className="eyebrow">
                    <Sparkles size={15} /> {copy.bonusTag}
                  </p>
                  <p className="bonus-lead">
                    This one is just for thinking. It will not change your marks.
                  </p>
                  <div className="voice-zone voice-zone-compact">
                    <button
                      type="button"
                      className={`mic-orb mic-orb-small ${micStatus === 'listening' ? 'is-listening' : ''}`}
                      onClick={() => {
                        if (micStatus === 'listening') stopListening();
                        else startListening('bonus');
                      }}
                      aria-label={micStatus === 'listening' ? copy.doneTalking : copy.answerNow}
                    >
                      {micStatus === 'listening' ? <Square size={25} /> : <Mic size={28} />}
                    </button>
                    <div className="voice-copy">
                      <strong>{micStatus === 'listening' ? copy.listening : copy.answerNow}</strong>
                      <p>
                        {micStatus === 'listening'
                          ? liveTranscript || '…'
                          : 'A few words are plenty. Typing also works.'}
                      </p>
                    </div>
                  </div>
                  {micStatus === 'listening' && (
                    <button type="button" className="button button-primary done-talking" onClick={stopListening}>
                      {copy.doneTalking}
                    </button>
                  )}
                  {notice && (
                    <div className="inline-notice">
                      <Info size={17} /> {notice}
                    </div>
                  )}
                  <div className="typing-fallback">
                    <label htmlFor="bonus-answer">{copy.bonusPlaceholder}</label>
                    <textarea
                      id="bonus-answer"
                      value={bonusDraft}
                      onChange={(event) => setBonusDraft(event.target.value)}
                      placeholder={copy.bonusPlaceholder}
                      rows={3}
                    />
                  </div>
                  <div className="exam-controls">
                    <button type="button" className="button button-ghost" onClick={skipBonus}>
                      {copy.skipBonus}
                    </button>
                    <button type="button" className="button button-primary" onClick={submitBonus}>
                      <CheckCircle2 size={17} /> {copy.sendFollowUp}
                    </button>
                  </div>
                </div>
              )}

              {stage === 'bonus-review' && (
                <div className="readback-card">
                  <div className="readback-title">
                    <span className="readback-icon">
                      <Headphones size={22} />
                    </span>
                    <div>
                      <p className="eyebrow">{copy.bonusTag}</p>
                      <h2>{copy.readback}</h2>
                    </div>
                  </div>
                  <textarea
                    value={bonusDraft}
                    onChange={(event) => setBonusDraft(event.target.value)}
                    rows={4}
                    aria-label={copy.fixWords}
                  />
                  <div className="readback-actions">
                    <button type="button" className="button button-ghost" onClick={() => startListening('bonus')}>
                      <Mic size={17} /> {copy.answerNow}
                    </button>
                    <button type="button" className="button button-primary" onClick={submitBonus}>
                      {copy.sendFollowUp}
                    </button>
                  </div>
                </div>
              )}

              {stage === 'bonus-done' && (
                <div className="bonus-done-card">
                  <span className="bonus-done-icon">
                    <Sparkles size={30} />
                  </span>
                  <h2>{copy.bonusDone}</h2>
                  <p className="muted">{copy.followUpAnswered}</p>
                  <div className="feedback-actions">
                    {bonusDraft && (
                      <div className="bonus-quote">
                        <span>Your follow-up</span>
                        <p>“{bonusDraft}”</p>
                      </div>
                    )}
                    <button type="button" className="button button-primary" onClick={moveToNext}>
                      {actionNextLabel} <ArrowRight size={17} />
                    </button>
                  </div>
                </div>
              )}
            </article>

            {stage === 'answer' && (
              <div className="exam-support-strip">
                <span>
                  <ShieldCheck size={16} /> If Tara mishears, you will fix the words before grading.
                </span>
                {!isSpeechSupported() && (
                  <span>
                    <MicOff size={16} /> Voice is unavailable here. Typed answers are fully graded.
                  </span>
                )}
              </div>
            )}
          </section>

          <aside className={`exam-notes ${notesOpen ? '' : 'is-collapsed'}`} aria-label={copy.taraNotes}>
            <div className="exam-notes-inner">
              <button type="button" className="notes-toggle" onClick={() => setNotesOpen((open) => !open)}>
                <span>
                  <BookOpen size={18} /> {copy.taraNotes}
                </span>
                {notesOpen ? <ChevronUp size={18} /> : <ChevronDown size={18} />}
              </button>
              {notesOpen && (
                <>
                  <ol>
                    {material.taraNotes.map((note, index) => (
                      <li key={`${note}-${index}`}>
                        <span>{index + 1}</span>
                        <p>{note}</p>
                      </li>
                    ))}
                  </ol>
                  <p className="notes-small-print">
                    These are here the whole time. Using your notes is smart, not cheating.
                  </p>
                </>
              )}
            </div>
          </aside>
        </div>
      )}

      <Modal
        open={endConfirmOpen}
        onClose={() => setEndConfirmOpen(false)}
        eyebrow={copy.endEarly}
        title={copy.endConfirmTitle}
        footer={
          <>
            <button type="button" className="button button-secondary" onClick={() => setEndConfirmOpen(false)}>
              {copy.endConfirmStay}
            </button>
            <button type="button" className="button button-danger" onClick={() => finishTest()}>
              {copy.endConfirmLeave}
            </button>
          </>
        }
      >
        <p>{copy.endConfirmBody}</p>
        <div className="modal-stat-line">
          <span>
            <CheckCircle2 size={16} /> {answeredCount} answered
          </span>
          <span>
            <Clock3 size={16} /> {questions.length - answeredCount} still open
          </span>
        </div>
      </Modal>

      <Modal
        open={skipConfirmOpen}
        onClose={() => setSkipConfirmOpen(false)}
        title={copy.skipConfirm}
        eyebrow={copy.questionOf(currentIndex + 1, questions.length)}
        footer={
          <>
            <button type="button" className="button button-secondary" onClick={() => setSkipConfirmOpen(false)}>
              {copy.skipConfirmStay}
            </button>
            <button type="button" className="button button-ghost" onClick={skipQuestion}>
              {copy.skipConfirmGo}
            </button>
          </>
        }
      >
        <p>
          Skipping does not mark you wrong. You can come back through the report, or try it again
          with a hint.
        </p>
      </Modal>
    </div>
  );
}
