import { messageOf } from '../lib/errors';
import { useEffect, useLayoutEffect, useRef, useState } from 'react';
import {
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  Check,
  CheckCircle2,
  CircleHelp,
  Headphones,
  Loader2,
  Mic,
  PencilLine,
  Send,
  ShieldCheck,
  Sprout,
  Volume2,
  X,
} from 'lucide-react';
import { AnswerReveal } from '../components/AnswerReveal';
import { Readback } from '../components/Readback';
import { ReciteComplete } from '../components/ReciteComplete';
import { ReciteTopbar } from '../components/ReciteTopbar';
import { ChapterModes } from '../components/ChapterModes';
import { ConversationTurns, type ConversationTurn } from '../components/ConversationTurns';
import { Modal } from '../components/Modal';
import { TaraAvatar } from '../components/TaraAvatar';
import { Link, navigate, useLocation } from '../lib/router';
import { useAuth } from '../lib/auth';
import { prefersReducedMotion } from '../lib/motion';
import { useUiCopy } from '../lib/useUiCopy';
import { useInputState } from '../lib/useInputState';
import { TUTOR_NAME } from '../lib/tutor';
import { waitForPlayable } from '../lib/liveOpening';
import {
  unlockFeedbackAudio,
} from '../lib/feedbackAudio';
import { useFeedbackCues } from '../lib/useFeedbackCues';
import {
  chapterRequest,
  createSessionRequest,
  dropCached,
  endSessionRequest,
  HOME_CACHE_KEY,
  recitationSocketUrl,
  type ApiChapterDetail,
  type ApiProgress,
  type ApiQuestion,
  type ApiSessionCreated,
  type RecitationSummary,
  type SttProvider,
  type VoiceProvider,
} from '../lib/api';
import {
  browserRate, createRecognizer,
  isSpeechSupported,
  isTtsSupported,
  languageLabel,
  primeSpeechSynthesis,
  speakText,
  stopSpeaking,
  type SpeechRecognitionLike,
  voiceNeedsSecureOrigin,
} from '../lib/speech';
import { asAnswerLanguage, type AnswerLanguage } from '../lib/languages';
import { activeWordAt, estimateWordStarts, fallbackDurationMs, resolveWordStarts } from '../lib/wordTiming';
import {
  buildRevealState,
  chunkDisplayState,
  displayPrompt,
  isCurrentRevealId,
  logInvalidMarksOnce,
  playbackDoneMessage,
  progressChunkView,
  revealRefForAssistantEvent,
  type AnswerRevealState,
  type PlaybackDoneReason,
  type QueuedPcmAudio,
  type RecitationEvent,
} from '../lib/recitationWire';
import { mergeHeard } from '../lib/readback';
import { shouldShowSaidPoints } from '../lib/recitePresentation';
import {
  base64ToPcm16,
  CAPTURE_SAMPLE_RATE,
  floatToPcm16,
  mergePcm,
  openCaptureContext,
  openPlaybackContext,
  pcmToBase64,
  PLAYBACK_SAMPLE_RATE,
  StreamResampler,
} from '../lib/recitationAudio';
import { recitationCopy } from '../lib/recitationCopy';

type ReciteStage = 'setup' | 'live' | 'ended';
type VoiceStatus = 'connecting' | 'ready' | 'speaking' | 'listening' | 'thinking' | 'error';

export function RecitePage({ chapterId }: { chapterId: string }) {
  const { user, refresh } = useAuth();
  const { query } = useLocation();
  const [detail, setDetail] = useState<ApiChapterDetail | null>(null);
  const [loadError, setLoadError] = useState('');
  const [stage, setStage] = useState<ReciteStage>('setup');
  const [language, setLanguage] = useState<AnswerLanguage>('en');
  const copy = recitationCopy(language);
  const uiCopy = useUiCopy();
  const [session, setSession] = useState<ApiSessionCreated | null>(null);
  const [question, setQuestion] = useState<ApiQuestion | null>(null);
  const [progress, setProgress] = useState<ApiProgress | null>(null);
  const [index, setIndex] = useState(0);
  const [total, setTotal] = useState(0);
  const [status, setStatus] = useState<VoiceStatus>('ready');
  const [notice, setNotice] = useState('');
  const [voiceNotice, setVoiceNotice] = useState('');
  const [liveTranscript, setLiveTranscript] = useState('');
  const [conversation, setConversation] = useState<ConversationTurn[]>([]);
  const [tutorLine, setTutorLine] = useState('');
  const transcriptRef = useRef<HTMLDivElement | null>(null);
  const [typedOpen, setTypedOpen] = useState(false);
  const [draft, setDraft] = useState('');
  const [micStatus, setMicStatus] = useState<'idle' | 'requesting' | 'listening' | 'denied' | 'unsupported'>('idle');
  const [endOpen, setEndOpen] = useState(false);
  const [isSpeaking, setIsSpeaking] = useState(false);
  const [reveal, setReveal] = useState<AnswerRevealState | null>(null);
  const [readbackTyped, setReadbackTyped] = useState(false);
  const [summary, setSummary] = useState<RecitationSummary | null>(null);
  const [voiceProvider, setVoiceProvider] = useState<VoiceProvider>('browser');
  const [sttProvider, setSttProvider] = useState<SttProvider>('browser');
  const [transcriptOpen, setTranscriptOpen] = useState(false);
  const { muted, toggleMuted, cueCorrect, cueComplete } = useFeedbackCues();
  // The socket handlers and startListening are bound on the first live render,
  // before setSttProvider has re-rendered. Reading the provider from state
  // there always saw "browser", so a Deepgram/Sarvam session silently ran
  // Web Speech instead of the persistent PCM stream. That is fatal in Brave,
  // whose Web Speech backend is absent. The refs are the source of truth.
  const sttProviderRef = useRef<SttProvider>('browser');
  const voiceProviderRef = useRef<VoiceProvider>('browser');

  const socketRef = useRef<WebSocket | null>(null);
  const readySentRef = useRef(false);
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const audioUrlRef = useRef<string | null>(null);
  const playbackContextRef = useRef<AudioContext | null>(null);
  const playbackSourceRef = useRef<AudioBufferSourceNode | null>(null);
  const playbackChunksRef = useRef<Int16Array[]>([]);
  const playbackSampleRateRef = useRef(PLAYBACK_SAMPLE_RATE);
  // Utterances arrive faster than real time, so they are played one after
  // another. Starting a second source while the first is still audible is what
  // made Senpai talk over himself.
  const playbackQueueRef = useRef<QueuedPcmAudio[]>([]);
  const playbackTimerRef = useRef<number | null>(null);
  // Normal tutor lines are scheduled chunk by chunk as they download. The
  // reveal stays buffered: its word clock needs the finished PCM.
  const streamCursorRef = useRef(0);
  const streamSourcesRef = useRef<Set<AudioBufferSourceNode>>(new Set());
  const streamActiveRef = useRef(false);
  const streamEndSeenRef = useRef(false);
  const streamRef = useRef<MediaStream | null>(null);
  const captureStreamRef = useRef<MediaStream | null>(null);
  const micPromiseRef = useRef<Promise<MediaStream | null> | null>(null);
  const captureWatchdogRef = useRef<number | null>(null);
  const lastAudioFrameRef = useRef(0);
  const audioContextRef = useRef<AudioContext | null>(null);
  const workletRef = useRef<AudioWorkletNode | null>(null);
  const sourceRef = useRef<MediaStreamAudioSourceNode | null>(null);
  const gainRef = useRef<GainNode | null>(null);
  const pcmBuffersRef = useRef<Int16Array[]>([]);
  const pcmSamplesRef = useRef(0);
  const captureActiveRef = useRef(false);
  const recognitionRef = useRef<SpeechRecognitionLike | null>(null);
  const stageRef = useRef<ReciteStage>('setup');
  const listeningRef = useRef(false);
  const speakingRef = useRef(false);
  const finalSentRef = useRef(false);
  const autoListenRef = useRef(true);
  const typedOpenRef = useRef(false);
  const { inputStateRef, sendInputState, listenStarted } = useInputState(
    send,
    typedOpen,
    stage === 'live',
  );
  const endOpenRef = useRef(false);
  const browserMicWantedRef = useRef(false);
  const recognitionRestartRef = useRef<number | null>(null);
  const recognitionFailuresRef = useRef(0);
  const revealRef = useRef<AnswerRevealState | null>(null);
  const progressRef = useRef<ApiProgress | null>(null);
  const revealIntervalRef = useRef<number | null>(null);
  const revealStartedRef = useRef(false);
  const revealExitTimerRef = useRef<number | null>(null);
  const revealFocusRef = useRef(false);
  const revealClipRef = useRef(false);
  const revealClipIdRef = useRef<string | undefined>(undefined);
  const revealSectionRef = useRef<HTMLElement | null>(null);
  const marksDiagnosticKeysRef = useRef<Set<string>>(new Set());
  // Reveal ids whose playback.done ack has already been sent. A second
  // completion attempt for one of these (duplicate onended, late reveal.end)
  // is a no-op, so exactly one ack leaves the client per reveal.
  const completedRevealIdsRef = useRef<Set<string>>(new Set());
  const readbackFinishTimerRef = useRef<number | null>(null);
  // The recognizer rebuilds every result of its current run. Remember what was
  // already heard when the run started so a revised word replaces the run's
  // earlier guess instead of being appended to it.
  const readbackBaselineRef = useRef('');
  const voiceWatchdogRef = useRef<number | null>(null);
  const voiceHeardRef = useRef(false);
  const micRef = useRef<HTMLButtonElement | null>(null);

  // Socket handlers read these through refs, so they must track the latest
  // committed values.
  useEffect(() => {
    stageRef.current = stage;
    typedOpenRef.current = typedOpen;
    endOpenRef.current = endOpen;
  }, [stage, typedOpen, endOpen]);

  useEffect(() => {
    let cancelled = false;
    chapterRequest(chapterId)
      .then((result) => {
        if (cancelled) return;
        setDetail(result);
        setLanguage(asAnswerLanguage(result.chapter.language));
      })
      .catch((err) => {
        if (!cancelled) setLoadError(messageOf(err, copy.notices.chapterNotFound));
      });
    return () => {
      cancelled = true;
    };
  }, [chapterId]);

  useEffect(() => {
    return () => {
      cleanup();
    };
    // The cleanup intentionally runs once for the page lifetime.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function cleanup() {
    if (captureWatchdogRef.current) window.clearInterval(captureWatchdogRef.current);
    captureWatchdogRef.current = null;
    if (revealExitTimerRef.current) window.clearTimeout(revealExitTimerRef.current);
    revealExitTimerRef.current = null;
    if (readbackFinishTimerRef.current) window.clearTimeout(readbackFinishTimerRef.current);
    readbackFinishTimerRef.current = null;
    if (voiceWatchdogRef.current) window.clearTimeout(voiceWatchdogRef.current);
    voiceWatchdogRef.current = null;
    stopRecognition();
    stopCapture();
    stopAllAudio();
    socketRef.current?.close();
    socketRef.current = null;
    streamRef.current?.getTracks().forEach((track) => track.stop());
    streamRef.current = null;
    void audioContextRef.current?.close().catch(() => undefined);
    audioContextRef.current = null;
    void playbackContextRef.current?.close().catch(() => undefined);
    playbackContextRef.current = null;
  }

  function addConversation(role: 'assistant' | 'student', text: string) {
    if (!text.trim()) return;
    setConversation((previous) => [...previous, { role, text: text.trim() }]);
  }

  function clearRevealTimer() {
    if (revealIntervalRef.current) {
      window.clearInterval(revealIntervalRef.current);
      revealIntervalRef.current = null;
    }
  }

  function clearReveal(restoreFocus = false) {
    if (revealExitTimerRef.current) {
      window.clearTimeout(revealExitTimerRef.current);
      revealExitTimerRef.current = null;
    }
    if (readbackFinishTimerRef.current) {
      window.clearTimeout(readbackFinishTimerRef.current);
      readbackFinishTimerRef.current = null;
    }
    clearRevealTimer();
    revealRef.current = null;
    revealStartedRef.current = false;
    revealFocusRef.current = false;
    revealClipRef.current = false;
    revealClipIdRef.current = undefined;
    setReveal(null);
    setReadbackTyped(false);
    if (restoreFocus) micRef.current?.focus({ preventScroll: true });
  }

  function beginRevealExit() {
    const current = revealRef.current;
    if (!current) return;
    clearRevealTimer();
    const done = {
      ...current,
      activeWord: current.words.length - 1,
      exiting: true,
    };
    revealRef.current = done;
    setReveal(done);
    if (revealExitTimerRef.current) window.clearTimeout(revealExitTimerRef.current);
    revealExitTimerRef.current = window.setTimeout(() => {
      revealExitTimerRef.current = null;
      clearReveal(true);
    }, 220);
  }

  // The clock is the audio the child is hearing, not a wall timer. If the
  // audio device stalls, wall time keeps the words moving instead of freezing
  // the card on the first word.
  function startRevealHighlight(
    clock: () => number,
    totalMs: number,
    wordStartsMs?: number[],
  ) {
    const current = revealRef.current;
    if (!current) return;
    clearRevealTimer();
    const words = current.words;
    if (!words.length) return;
    const starts =
      wordStartsMs && wordStartsMs.length === words.length
        ? wordStartsMs
        : estimateWordStarts(words, totalMs);
    if (prefersReducedMotion()) {
      // Reduced motion marks every word said at once, but the phase stays
      // 'read': read-back still waits for actual playback completion.
      const done = { ...current, activeWord: words.length - 1, wordStartsMs: starts };
      revealRef.current = done;
      setReveal(done);
      return;
    }
    const wallStarted = performance.now();
    const lastStart = starts[starts.length - 1] ?? totalMs;
    let last = -1;
    revealIntervalRef.current = window.setInterval(() => {
      const live = revealRef.current;
      if (!live) {
        clearRevealTimer();
        return;
      }
      const elapsed = Math.max(clock(), performance.now() - wallStarted);
      const activeWord = activeWordAt(starts, elapsed);
      if (activeWord !== last) {
        last = activeWord;
        const next = { ...live, activeWord };
        revealRef.current = next;
        setReveal(next);
      }
      if (elapsed >= Math.max(totalMs, lastStart) + 450) clearRevealTimer();
    }, 50);
  }

  function clearVoiceWatchdog() {
    if (voiceWatchdogRef.current) {
      window.clearTimeout(voiceWatchdogRef.current);
      voiceWatchdogRef.current = null;
    }
  }

  function markVoiceStarted() {
    voiceHeardRef.current = true;
    clearVoiceWatchdog();
    setVoiceNotice('');
  }

  function reportVoiceIssue(message: string) {
    setVoiceNotice(message);
  }

  async function retryVoice() {
    try {
      const context =
        playbackContextRef.current ?? openPlaybackContext();
      playbackContextRef.current = context;
      await context.resume();
      if (context.state !== 'running') {
        reportVoiceIssue(copy.notices.voiceHolding);
        return;
      }
      setVoiceNotice('');
      send({ type: 'repeat' });
    } catch {
      reportVoiceIssue(copy.notices.voiceHolding);
    }
  }

  function notePlaybackStarted(context: AudioContext) {
    if (context.state === 'running') {
      markVoiceStarted();
      return;
    }
    void context
      .resume()
      .then(() => {
        if (context.state === 'running') {
          markVoiceStarted();
        } else {
          reportVoiceIssue(copy.notices.voiceHolding);
        }
      })
      .catch(() => {
        reportVoiceIssue(copy.notices.voiceHolding);
      });
  }

  // Tara is supposed to speak first. If no audio has actually started after a
  // few seconds, say so instead of leaving the room silent and looking broken.
  function armVoiceWatchdog() {
    clearVoiceWatchdog();
    voiceHeardRef.current = false;
    voiceWatchdogRef.current = window.setTimeout(() => {
      voiceWatchdogRef.current = null;
      if (voiceHeardRef.current) return;
      reportVoiceIssue(copy.notices.voiceDidNotStart);
      speakingRef.current = false;
      setIsSpeaking(false);
      setStatus('ready');
      // A watchdog never completes a reveal: a 'say' reveal still in its
      // 'read' phase waits for actual playback completion, an explicit
      // skip, or a validated reveal.end. Only an ordinary live turn with
      // no reveal pending may reopen the mic from here.
      if (!revealRef.current && stageRef.current === 'live') void startListening();
      else if (revealRef.current?.phase === 'say') void startListening();
    }, 5000);
  }

  // After the model answer has played for a stuck turn, the card becomes a
  // read-along: the same words, now waiting for the child's voice. Only
  // completeRevealPlayback may call this.
  function beginReadbackAfterPlayback() {
    const current = revealRef.current;
    if (!current || current.mode !== 'say' || current.phase === 'say') return;
    clearRevealTimer();
    const next: AnswerRevealState = {
      ...current,
      activeWord: current.words.length - 1,
      phase: 'say',
      heard: current.heard,
      done: false,
    };
    revealRef.current = next;
    setReveal(next);
    setStatus('listening');
    finalSentRef.current = false;
    clearReadbackFinishTimer();
    if (micStatus === 'unsupported' || micStatus === 'denied') setReadbackTyped(true);
    // Stay on the session's one STT: the server capture for Deepgram/Sarvam,
    // or the browser recognizer only when that is the session provider.
    const serverStt =
      sttProviderRef.current === 'deepgram' || sttProviderRef.current === 'sarvam';
    const sttReady = serverStt ? captureActiveRef.current : Boolean(recognitionRef.current);
    if (!sttReady) void startListening(true);
  }

  // The only reveal-completion path: the clip source's own onended, an
  // explicit skip, or a validated reveal.end. Idempotent and correlation
  // checked — stale ids are ignored and each reveal acks exactly once.
  // 'say' mounts read-back; 'show' begins the exit. Generic audio events
  // (assistant.end, queue drain, watchdog, speech.*) never call this.
  function completeRevealPlayback(revealId: string | undefined, reason: PlaybackDoneReason): boolean {
    const current = revealRef.current;
    if (!current) return false;
    if (revealId && current.revealId && revealId !== current.revealId) return false;
    const effectiveId = revealId ?? current.revealId;
    if (effectiveId) {
      if (completedRevealIdsRef.current.has(effectiveId)) return false;
      completedRevealIdsRef.current.add(effectiveId);
      if (!current.revealId) revealRef.current = { ...current, revealId: effectiveId };
      send(playbackDoneMessage(current.questionId, effectiveId, reason));
    }
    speakingRef.current = false;
    setIsSpeaking(false);
    if (current.mode === 'say') {
      if (current.phase === 'say') return true;
      beginReadbackAfterPlayback();
      return true;
    }
    if (!current.exiting) beginRevealExit();
    return true;
  }

  function clearReadbackFinishTimer() {
    if (readbackFinishTimerRef.current) {
      window.clearTimeout(readbackFinishTimerRef.current);
      readbackFinishTimerRef.current = null;
    }
  }

  function scheduleReadbackFinish(delay = 900) {
    clearReadbackFinishTimer();
    readbackFinishTimerRef.current = window.setTimeout(() => {
      readbackFinishTimerRef.current = null;
      finishReadback();
    }, delay);
  }

  function updateReadbackHeard(text: string, baseline?: string) {
    const current = revealRef.current;
    // Read-back input is accepted only after playback has completed.
    if (!current || current.mode !== 'say' || current.phase !== 'say') return;
    clearReadbackFinishTimer();
    // Each STT segment replaces the last one, so join them. Replacing here is
    // what marked a correctly-read answer as "missed" after the first pause.
    // A browser run passes its start-of-run baseline instead: its `text` is the
    // whole run so far, so merging into `current.heard` would duplicate the
    // words every time the engine revises one of them.
    const heard = baseline === undefined
      ? mergeHeard(current.heard, text)
      : mergeHeard(baseline, text);
    const next = { ...current, heard, done: false };
    revealRef.current = next;
    setReveal(next);
  }

  function setReadbackTranscript(text: string) {
    const current = revealRef.current;
    if (!current || current.mode !== 'say' || current.phase !== 'say') return;
    clearReadbackFinishTimer();
    // Typing replaces the transcript. It is not an STT segment: merging it
    // with the previous text duplicated words and rewrote the focused field
    // on every keystroke, which closes the keyboard on mobile.
    const next = { ...current, heard: text, done: false };
    revealRef.current = next;
    setReveal(next);
  }

  function finishReadback() {
    const current = revealRef.current;
    if (!current || current.mode !== 'say' || current.phase !== 'say' || current.done) return;
    if (!current.heard.trim()) return;
    clearReadbackFinishTimer();
    const next = { ...current, done: true };
    revealRef.current = next;
    setReveal(next);
    setStatus('ready');
  }

  function submitReadback(text: string) {
    if (revealRef.current?.phase !== 'say') return;
    const heard = (text || revealRef.current?.heard || '').trim();
    if (!heard) return;
    clearReadbackFinishTimer();
    const current = revealRef.current;
    if (current) {
      const done = { ...current, heard, done: true };
      revealRef.current = done;
      setReveal(done);
    }
    stopAllAudio();
    stopRecognition();
    stopCapture();
    setStatus('thinking');
    send({ type: 'readback', text: heard });
  }

  function retryReadback() {
    const current = revealRef.current;
    if (!current) return;
    const next = { ...current, heard: '', done: false };
    revealRef.current = next;
    setReveal(next);
    setStatus('listening');
    finalSentRef.current = false;
    clearReadbackFinishTimer();
    if (micStatus !== 'listening') void startListening(true);
  }

  useEffect(() => {
    const panel = transcriptRef.current;
    if (panel) panel.scrollTop = panel.scrollHeight;
  }, [conversation]);

  useLayoutEffect(() => {
    if (reveal && !revealFocusRef.current) {
      revealFocusRef.current = true;
      revealSectionRef.current?.focus({ preventScroll: true });
    }
  }, [reveal]);

  useLayoutEffect(() => {
    if (reveal?.phase === 'say') {
      revealSectionRef.current?.focus({ preventScroll: true });
    }
  }, [reveal?.phase]);

  function stopAllAudio() {
    // Detach ended handlers before stopping: a stopped source still fires
    // onended in browsers, and that fire must never masquerade as natural
    // playback completion. stopAllAudio alone never completes a reveal.
    if (audioRef.current) {
      audioRef.current.onended = null;
      audioRef.current.pause();
      audioRef.current.currentTime = 0;
      audioRef.current = null;
    }
    if (audioUrlRef.current) {
      URL.revokeObjectURL(audioUrlRef.current);
      audioUrlRef.current = null;
    }
    if (playbackSourceRef.current) {
      playbackSourceRef.current.onended = null;
      try {
        playbackSourceRef.current.stop();
      } catch {
        // The source may have already ended.
      }
      playbackSourceRef.current = null;
    }
    if (playbackTimerRef.current) {
      window.clearTimeout(playbackTimerRef.current);
      playbackTimerRef.current = null;
    }
    streamSourcesRef.current.forEach((source) => {
      source.onended = null;
      try {
        source.stop();
      } catch {
        // The source may have already ended.
      }
    });
    streamSourcesRef.current.clear();
    streamCursorRef.current = 0;
    streamActiveRef.current = false;
    streamEndSeenRef.current = false;
    playbackChunksRef.current = [];
    playbackQueueRef.current = [];
    // A flush ends the current tutor line, reveal clip included. Leaving these
    // set made the next ordinary line batch up instead of streaming.
    revealClipRef.current = false;
    revealClipIdRef.current = undefined;
    playbackSampleRateRef.current = PLAYBACK_SAMPLE_RATE;
    stopSpeaking();
    clearRevealTimer();
    speakingRef.current = false;
    setIsSpeaking(false);
  }

  function primePlayback() {
    try {
      const context = playbackContextRef.current ?? openPlaybackContext();
      playbackContextRef.current = context;
      void context.resume().catch(() => {
        reportVoiceIssue(copy.notices.voiceHolding);
      });
    } catch {
      reportVoiceIssue(copy.notices.voiceCouldNotOpen);
    }
  }

  function primeCaptureGraph() {
    // Must run synchronously inside the Start click. A 16 kHz context created
    // later (in socket.onopen) can start suspended, and `await resume()` then
    // never settles — no worklet callbacks, no audio, microphone looks dead
    // until the child clicks the mic again.
    try {
      const context = audioContextRef.current ?? openCaptureContext();
      audioContextRef.current = context;
      void context.resume().catch(() => undefined);
    } catch {
      // ensurePcmCapture retries and surfaces a real error if this fails.
    }
  }

  function queueAssistantAudio(encoded: string, sampleRate = PLAYBACK_SAMPLE_RATE) {
    if (!encoded) return;
    try {
      const samples = base64ToPcm16(encoded);
      if (revealClipRef.current) {
        // The reveal's word clock reads the finished clip, so it stays whole.
        playbackChunksRef.current.push(samples);
        playbackSampleRateRef.current = sampleRate || PLAYBACK_SAMPLE_RATE;
      } else {
        scheduleStreamChunk(samples, sampleRate || PLAYBACK_SAMPLE_RATE);
      }
      speakingRef.current = true;
      setIsSpeaking(true);
      setStatus('speaking');
    } catch {
      reportVoiceIssue(
        copy.notices.voiceCouldNotPlay,
      );
    }
  }

  function scheduleStreamChunk(samples: Int16Array, sampleRate: number) {
    const context = playbackContextRef.current ?? openPlaybackContext(sampleRate);
    playbackContextRef.current = context;
    const buffer = context.createBuffer(1, samples.length, sampleRate);
    const channel = buffer.getChannelData(0);
    for (let index = 0; index < samples.length; index += 1) {
      channel[index] = samples[index] / 32768;
    }
    const source = context.createBufferSource();
    source.buffer = buffer;
    source.connect(context.destination);
    // A small jitter buffer covers the gap between downloads; after the first
    // chunk, each one is appended to the previous on the audio clock so the
    // clip is continuous.
    const startAt = Math.max(context.currentTime + 0.12, streamCursorRef.current);
    if (!streamActiveRef.current) {
      streamActiveRef.current = true;
      streamEndSeenRef.current = false;
    }
    streamSourcesRef.current.add(source);
    streamCursorRef.current = startAt + buffer.duration;
    source.onended = () => {
      streamSourcesRef.current.delete(source);
      if (!streamSourcesRef.current.size && streamActiveRef.current) {
        streamActiveRef.current = false;
        streamCursorRef.current = 0;
        if (streamEndSeenRef.current) {
          streamEndSeenRef.current = false;
          finishStreamedAudio();
        }
      }
    };
    source.start(startAt);
    notePlaybackStarted(context);
  }

  function finishStreamedAudio() {
    speakingRef.current = false;
    setIsSpeaking(false);
    // Streamed (non-reveal) audio ending never completes a reveal. While a
    // reveal is mounted its own playback completion owns the phase change;
    // in read-back the mic is already open.
    if (revealRef.current) return;
    if (stageRef.current === 'live' && autoListenRef.current) {
      void startListening();
    }
  }

  function finishAssistantAudio() {
    if (streamActiveRef.current) {
      // Chunks are already playing. Do not restart the mic until the last one
      // actually ends.
      streamEndSeenRef.current = true;
    }
    const chunks = playbackChunksRef.current;
    playbackChunksRef.current = [];
    const isReveal = revealClipRef.current;
    const revealId = revealClipIdRef.current ?? revealRef.current?.revealId;
    revealClipRef.current = false;
    revealClipIdRef.current = undefined;
    if (!chunks.length) {
      if (isReveal && revealRef.current && !revealStartedRef.current) {
        // Server TTS missing: still walk the words at reading pace with
        // fallback timing (marks, otherwise estimates). The walk ending
        // does not complete the reveal; a validated reveal.end or an
        // explicit skip does.
        const current = revealRef.current;
        revealStartedRef.current = true;
        const total = fallbackDurationMs(current.words, current.marks);
        const { starts } = resolveWordStarts({ words: current.words, marks: current.marks, durationMs: total });
        startRevealHighlight(() => 0, total, starts);
      }
      finishPlaybackQueue();
      return;
    }
    const samples = mergePcm(chunks);
    const sampleRate = playbackSampleRateRef.current;
    let wordStartsMs: number[] | undefined;
    if (isReveal && revealRef.current) {
      const current = revealRef.current;
      // Valid marks first, then PCM-derived starts, then estimates.
      // Invalid or missing marks fall back; underlining is never disabled.
      wordStartsMs = resolveWordStarts({
        words: current.words,
        marks: current.marks,
        pcmSamples: samples,
        sampleRate,
      }).starts;
    }
    playbackQueueRef.current.push({
      samples,
      sampleRate,
      isReveal,
      revealId: isReveal ? revealId : undefined,
      wordStartsMs,
    });
    playNextAssistantAudio();
  }

  function finishPlaybackQueue() {
    // A streamed clip owns the mic restart; it ends in finishStreamedAudio.
    if (streamActiveRef.current) return;
    if (playbackSourceRef.current || playbackQueueRef.current.length) return;
    speakingRef.current = false;
    setIsSpeaking(false);
    // Queue drain never completes a reveal and never mounts read-back.
    if (revealRef.current) return;
    if (stageRef.current === 'live' && autoListenRef.current) {
      void startListening();
    }
  }

  function playNextAssistantAudio() {
    // One source at a time: a queued sentence waits for the current one.
    if (playbackSourceRef.current) return;
    const next = playbackQueueRef.current.shift();
    if (!next) {
      finishPlaybackQueue();
      return;
    }
    const { samples, sampleRate, isReveal, revealId, wordStartsMs } = next;
    try {
      const context =
        playbackContextRef.current ??
        openPlaybackContext(sampleRate);
      playbackContextRef.current = context;
      const buffer = context.createBuffer(1, samples.length, sampleRate);
      const channel = buffer.getChannelData(0);
      for (let index = 0; index < samples.length; index += 1) {
        channel[index] = samples[index] / 32768;
      }
      const source = context.createBufferSource();
      source.buffer = buffer;
      source.connect(context.destination);
      playbackSourceRef.current = source;
      let queueSettled = false;
      let playbackTimerId: number | null = null;
      const clearPlaybackTimer = () => {
        if (playbackTimerId !== null && playbackTimerRef.current === playbackTimerId) {
          window.clearTimeout(playbackTimerId);
          playbackTimerRef.current = null;
        }
        playbackTimerId = null;
      };
      // Queue advance only: moves to the next buffered line without
      // completing a reveal. Used by the background-tab watchdog below.
      const advanceQueue = () => {
        if (queueSettled) return;
        queueSettled = true;
        clearPlaybackTimer();
        if (playbackSourceRef.current === source) playbackSourceRef.current = null;
        playNextAssistantAudio();
      };
      // The actual PCM source ending is the normal reveal completion.
      // completeRevealPlayback is idempotent, so a duplicate onended (or
      // one for a since-replaced reveal) cannot ack or transition again.
      source.onended = () => {
        clearPlaybackTimer();
        if (playbackSourceRef.current === source) playbackSourceRef.current = null;
        if (isReveal && completeRevealPlayback(revealId, 'ended')) {
          queueSettled = true;
          return;
        }
        advanceQueue();
      };
      // Some browsers throttle audio callbacks in background tabs. Keep the
      // conversation moving even if onended never fires, but this watchdog
      // must not complete a reveal: playback completion still waits for
      // the source's own onended (or a validated reveal.end / skip).
      playbackTimerId = window.setTimeout(
        advanceQueue,
        Math.ceil((samples.length / sampleRate) * 1000) + 600,
      );
      playbackTimerRef.current = playbackTimerId;
      source.start();
      notePlaybackStarted(context);
      if (isReveal && revealRef.current && !revealStartedRef.current) {
        revealStartedRef.current = true;
        const startedAt = context.currentTime;
        startRevealHighlight(
          () => Math.max(0, (context.currentTime - startedAt) * 1000),
          (samples.length / sampleRate) * 1000,
          wordStartsMs,
        );
      }
    } catch {
      playbackSourceRef.current = null;
      reportVoiceIssue(
        copy.notices.voiceCouldNotPlay,
      );
      if (isReveal && revealRef.current && !revealStartedRef.current) {
        revealStartedRef.current = true;
        const current = revealRef.current;
        const total = fallbackDurationMs(current.words, current.marks);
        const { starts } = resolveWordStarts({ words: current.words, marks: current.marks, durationMs: total });
        startRevealHighlight(() => 0, total, starts);
      }
      playNextAssistantAudio();
    }
  }

  function stopRecognition() {
    browserMicWantedRef.current = false;
    if (recognitionRestartRef.current) {
      window.clearTimeout(recognitionRestartRef.current);
      recognitionRestartRef.current = null;
    }
    const recognition = recognitionRef.current;
    recognitionRef.current = null;
    if (recognition) {
      try {
        recognition.abort();
      } catch {
        // The recognizer may already be stopped.
      }
    }
  }

  function stopCapture() {
    captureActiveRef.current = false;
    if (captureWatchdogRef.current) {
      window.clearInterval(captureWatchdogRef.current);
      captureWatchdogRef.current = null;
    }
    pcmBuffersRef.current = [];
    pcmSamplesRef.current = 0;
    listeningRef.current = false;
    setMicStatus((current) => (current === 'denied' || current === 'unsupported' ? current : 'idle'));
  }

  function releaseVoiceCapture() {
    // The session is over: stop the graph, release the device, and close the
    // capture context. Leaving the tracks live kept the browser's mic
    // indicator on after the socket had already died.
    try {
      sourceRef.current?.disconnect();
    } catch {
      // Already disconnected.
    }
    try {
      workletRef.current?.disconnect();
    } catch {
      // Already disconnected.
    }
    sourceRef.current = null;
    workletRef.current = null;
    gainRef.current = null;
    captureStreamRef.current = null;
    streamRef.current?.getTracks().forEach((track) => track.stop());
    streamRef.current = null;
    void audioContextRef.current?.close().catch(() => undefined);
    audioContextRef.current = null;
  }

  function finishListening() {
    // Browser recognition always ends after one utterance. Reopening it is
    // what keeps the mic on; nothing here may stop the capture stream.
    setLiveTranscript('');
    setStatus('thinking');
  }

  function send(message: Record<string, unknown> | ReturnType<typeof playbackDoneMessage>) {
    if (socketRef.current?.readyState === WebSocket.OPEN) {
      socketRef.current.send(JSON.stringify(message));
    }
  }

  function submitTyped() {
    // Typed input is not accepted while the model answer is still playing.
    if (revealRef.current?.phase === 'read') return;
    const text = draft.trim();
    if (!text) return;
    setDraft('');
    setTypedOpen(false);
    stopAllAudio();
    stopRecognition();
    stopCapture();
    setStatus('thinking');
    send({ type: 'transcript', text, final: true, source: 'typed' });
  }

  function openTypedFallback(
    notice: string,
    mic: 'denied' | 'idle' | 'unsupported' = 'denied',
  ): void {
    // Every dead-mic path lands in typing: report it at once so the tutor
    // cannot coach a child who is choosing words, nor lose it to a late grant.
    setMicStatus(mic);
    typedOpenRef.current = true;
    setTypedOpen(true);
    setNotice(notice);
    sendInputState('typing');
  }

  function explainInsecureOrigin(): void {
    openTypedFallback(copy.notices.micSecure);
  }

  function requestMicStream(): Promise<MediaStream | null> {
    if (voiceNeedsSecureOrigin()) {
      explainInsecureOrigin();
      return Promise.resolve(null);
    }
    // Single-flight: the Start click and the socket's onopen both ask for the
    // mic. Reusing one promise avoids two overlapping permission prompts and
    // two capture graphs over the same buffer.
    if (micPromiseRef.current) return micPromiseRef.current;
    setMicStatus('requesting');
    sendInputState('opening');
    let settled = false;
    const raw = navigator.mediaDevices
      .getUserMedia({
        audio: {
          channelCount: 1,
          // AEC is what lets the child talk over the tutor without the mic
          // feeding Senpai's own voice back. Keep it on, but never infer that
          // the mic is gone from a quiet or muted-looking track.
          echoCancellation: true,
          // Noise suppression treats a breathy "um"/"uh" as noise and removes
          // it before Deepgram ever sees it, so filler_words cannot bring it
          // back. Keep the raw speech for a verbatim transcript.
          noiseSuppression: false,
          autoGainControl: true,
        },
      })
      .then((stream) => {
        if (settled) {
          // The request outlived its timeout; release it rather than leaving a
          // hot microphone with no UI.
          stream.getTracks().forEach((track) => track.stop());
          return null;
        }
        settled = true;
        stream.getAudioTracks().forEach((track) => {
          // Chromium (including Brave) mutes a track while the input device is
          // reconfigured, e.g. a Bluetooth headset switching to hands-free
          // when playback starts. `mute` is temporary; `ended` re-acquires.
          track.onmute = () => {
            if (stageRef.current === 'live') {
              setNotice(copy.notices.micPaused);
            }
          };
          track.onunmute = () => setNotice('');
          track.onended = () => {
            streamRef.current = null;
            captureStreamRef.current = null;
            if (stageRef.current === 'live' && !endOpenRef.current) {
              void startListening(true);
            }
          };
        });
        streamRef.current = stream;
        return stream;
      })
      .catch(() => {
        if (settled) return null;
        settled = true;
        openTypedFallback(copy.notices.micDenied);
        return null;
      })
      .finally(() => {
        micPromiseRef.current = null;
      });
    // A dismissed prompt does not reject; it just never settles. Give it 20 s,
    // then let the mic button issue a fresh request inside a real gesture.
    const timeout = window.setTimeout(() => {
      if (settled) return;
      settled = true;
      micPromiseRef.current = null;
      setMicStatus('idle');
      setNotice(copy.notices.micNoPrompt);
      // The prompt is still unresolved. Do not let the idle coach treat that
      // as a thinking pause and reveal the answer while the child waits.
      sendInputState('opening');
    }, 20000);
    micPromiseRef.current = raw.finally(() => window.clearTimeout(timeout));
    return micPromiseRef.current;
  }

  async function ensureMicrophone(): Promise<boolean> {
    const existing = streamRef.current;
    if (existing?.getAudioTracks().some((track) => track.readyState === 'live')) return true;
    existing?.getTracks().forEach((track) => track.stop());
    streamRef.current = null;
    const stream = await requestMicStream();
    return Boolean(stream);
  }

  async function ensurePcmCapture(): Promise<void> {
    if (!(await ensureMicrophone())) return;
    const stream = streamRef.current;
    if (!stream) return;
    // Reuse the context created inside the Start click. If it is missing, make
    // one now and resume without awaiting: a suspended context's resume only
    // settles after a gesture, and awaiting it here would block capture.
    let context = audioContextRef.current;
    if (!context) {
      context = openCaptureContext();
      audioContextRef.current = context;
    }
    if (workletRef.current) {
      // A device change replaces the stream. The worklet would otherwise stay
      // attached to the dead source and send silence forever.
      if (captureStreamRef.current !== stream) {
        try {
          sourceRef.current?.disconnect();
        } catch {
          // The source may already be gone.
        }
        const rewired = context.createMediaStreamSource(stream);
        rewired.connect(workletRef.current);
        sourceRef.current = rewired;
        captureStreamRef.current = stream;
      }
      if (context.state !== 'running') void context.resume().catch(() => undefined);
      return;
    }
    await context.audioWorklet.addModule('/pcm-worklet.js');
    const source = context.createMediaStreamSource(stream);
    const worklet = new AudioWorkletNode(context, 'mysenpai-pcm');
    const gain = context.createGain();
    gain.gain.value = 0;
    source.connect(worklet);
    worklet.connect(gain);
    gain.connect(context.destination);
    // Safari may run the capture context at the hardware rate instead of
    // 16 kHz; the server expects 16 kHz PCM, so resample before packing. The
    // resampler is streaming: independent per-buffer resampling would drift.
    const resampler =
      context.sampleRate === CAPTURE_SAMPLE_RATE
        ? null
        : new StreamResampler(context.sampleRate, CAPTURE_SAMPLE_RATE);
    worklet.port.onmessage = (event: MessageEvent<Float32Array>) => {
      lastAudioFrameRef.current = Date.now();
      if (!captureActiveRef.current) return;
      const samples = resampler ? resampler.push(event.data) : event.data;
      const pcm = floatToPcm16(samples);
      pcmBuffersRef.current.push(pcm);
      pcmSamplesRef.current += pcm.length;
      if (pcmSamplesRef.current >= 1600) {
        const merged = mergePcm(pcmBuffersRef.current);
        pcmBuffersRef.current = [];
        pcmSamplesRef.current = 0;
        send({ type: 'audio', data: pcmToBase64(merged) });
      }
    };
    audioContextRef.current = context;
    sourceRef.current = source;
    workletRef.current = worklet;
    gainRef.current = gain;
    captureStreamRef.current = stream;
    context.onstatechange = () => {
      // A non-running context stops the worklet, which looks exactly like a
      // dead mic. Chrome/Brave suspend it under autoplay or tab throttling.
      if (context.state !== 'running' && stageRef.current === 'live') {
        void context.resume().catch(() => undefined);
      }
    };
    void context.resume().catch(() => undefined);
  }

  function startCaptureWatchdog() {
    if (captureWatchdogRef.current) window.clearInterval(captureWatchdogRef.current);
    captureWatchdogRef.current = window.setInterval(() => {
      if (stageRef.current !== 'live' || sttProviderRef.current === 'browser') return;
      if (!captureActiveRef.current) return;
      const context = audioContextRef.current;
      if (context && context.state !== 'running') {
        void context.resume().catch(() => undefined);
        return;
      }
      if (Date.now() - lastAudioFrameRef.current < 2500) return;
      // The badge says listening but no PCM has arrived for 2.5 s. Rebuild the
      // graph once; a permanently silent device is surfaced by the normal
      // permission path instead of spinning here.
      lastAudioFrameRef.current = Date.now();
      try {
        sourceRef.current?.disconnect();
      } catch {
        // Already disconnected.
      }
      try {
        workletRef.current?.disconnect();
      } catch {
        // Already disconnected.
      }
      sourceRef.current = null;
      workletRef.current = null;
      gainRef.current = null;
      captureStreamRef.current = null;
      streamRef.current?.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
      void startListening(true);
    }, 2500);
  }

  function scheduleRecognitionRestart(delay: number) {
    if (recognitionRestartRef.current) window.clearTimeout(recognitionRestartRef.current);
    recognitionRestartRef.current = window.setTimeout(() => {
      recognitionRestartRef.current = null;
      if (!browserMicWantedRef.current) return;
      if (stageRef.current !== 'live' || endOpenRef.current) return;
      startBrowserRecognition();
    }, delay);
  }

  function startBrowserRecognition() {
    if (voiceNeedsSecureOrigin()) {
      browserMicWantedRef.current = false;
      explainInsecureOrigin();
      return;
    }
    const previous = recognitionRef.current;
    recognitionRef.current = null;
    if (previous) {
      try {
        previous.abort();
      } catch {
        // Already stopped.
      }
    }
    const recognition = createRecognizer(asAnswerLanguage(language));
    if (!recognition) {
      browserMicWantedRef.current = false;
      openTypedFallback(copy.notices.sttUnsupported, 'unsupported');
      setStatus('ready');
      return;
    }
    recognitionRef.current = recognition;
    finalSentRef.current = false;
    const reveal = revealRef.current;
    readbackBaselineRef.current =
      reveal?.mode === 'say' && reveal.phase === 'say' ? reveal.heard : '';
    const isCurrent = () => recognitionRef.current === recognition;
    recognition.onstart = () => {
      if (!isCurrent()) return;
      setMicStatus('listening');
      setStatus('listening');
      listeningRef.current = true;
      // start() is what asks for permission, so this is the first true start.
      listenStarted();
    };
    recognition.onresult = (event) => {
      if (!isCurrent()) return;
      const readback = revealRef.current?.mode === 'say' && revealRef.current.phase === 'say';
      if (readback) {
        // Rebuild the whole read-along from every result in this run. Using
        // only the newest interim dropped everything said before it, so a
        // correctly-read answer showed a cross on every earlier word.
        let spoken = '';
        let lastFinal = false;
        for (let i = 0; i < event.results.length; i += 1) {
          const result = event.results[i];
          const transcript = result[0]?.transcript ?? '';
          if (!transcript) continue;
          spoken = `${spoken} ${transcript}`.trim();
          lastFinal = result.isFinal;
        }
        if (spoken) {
          // A run that produces words is working; only an error-heavy streak
          // without any result should reach the give-up notice.
          recognitionFailuresRef.current = 0;
          updateReadbackHeard(spoken, readbackBaselineRef.current);
          if (lastFinal) scheduleReadbackFinish(600);
        }
        setLiveTranscript('');
        return;
      }
      let interim = '';
      for (let i = event.resultIndex; i < event.results.length; i += 1) {
        const result = event.results[i];
        const transcript = result[0]?.transcript ?? '';
        if (result.isFinal) {
          if (finalSentRef.current) continue;
          if (speakingRef.current) {
            // Senpai's own voice came back through the speakers. Cut the
            // playback, but keep the recognizer alive so the child's next
            // words are heard rather than silently ending the turn.
            stopAllAudio();
            continue;
          }
          // During a reveal's model read, speech is not accepted as an
          // answer or a read-back; completion (or an explicit skip) opens
          // read-back first.
          if (revealRef.current?.phase === 'read') continue;
          recognitionFailuresRef.current = 0;
          finalSentRef.current = true;
          setLiveTranscript('');
          finishListening();
          send({ type: 'transcript', text: transcript, final: true, source: 'browser' });
        } else {
          interim += transcript;
          if (transcript) recognitionFailuresRef.current = 0;
          if (speakingRef.current) {
            stopAllAudio();
          }
        }
      }
      setLiveTranscript(interim);
    };
    recognition.onerror = (event) => {
      if (!isCurrent()) return;
      const code = event.error;
      if (code === 'aborted') return;
      if (code === 'no-speech') {
        scheduleRecognitionRestart(300);
        return;
      }
      if (code === 'not-allowed' || code === 'service-not-allowed' || code === 'audio-capture') {
        browserMicWantedRef.current = false;
        openTypedFallback(copy.notices.micBlocked);
        return;
      }
      // A recognizer backend can disappear mid-session (Brave has no Google
      // speech service). Retry with backoff instead of showing a dead mic.
      recognitionFailuresRef.current += 1;
      if (recognitionFailuresRef.current >= 4) {
        browserMicWantedRef.current = false;
        openTypedFallback(copy.notices.sttStopped, 'unsupported');
        return;
      }
      scheduleRecognitionRestart(Math.min(4000, 400 * 2 ** recognitionFailuresRef.current));
    };
    recognition.onend = () => {
      if (!isCurrent()) return;
      listeningRef.current = false;
      if (browserMicWantedRef.current && stageRef.current === 'live' && !endOpenRef.current) {
        // `continuous = false` means this fires after every utterance. Without
        // this restart the mic badge goes idle right after Senpai speaks.
        scheduleRecognitionRestart(250);
        return;
      }
      setMicStatus((current) =>
        current === 'denied' || current === 'unsupported' ? current : 'idle',
      );
    };
    try {
      recognition.start();
    } catch {
      scheduleRecognitionRestart(400);
    }
  }

  async function startListening(force = false) {
    if (stageRef.current !== 'live' || summary) return;
    if (revealRef.current && revealRef.current.phase !== 'say') return;
    if (force) {
      // Never yank the typed fallback away mid-sentence: unmounting the
      // textarea closes the mobile keyboard. The child's answer wins.
      if (typedOpenRef.current && document.activeElement?.id === 'recite-typed') {
        setStatus('ready');
        return;
      }
      // Keep the ref in step immediately. Waiting for the effect lets a
      // concurrent auto-listen read `true` and bail out silently.
      typedOpenRef.current = false;
      setTypedOpen(false);
    }
    if (!force && (typedOpenRef.current || endOpenRef.current)) {
      setStatus('ready');
      return;
    }
    setNotice('');
    try {
      const provider = sttProviderRef.current;
      if (provider === 'sarvam' || provider === 'deepgram') {
        // One STT at a time: the server pipeline owns the mic now, so any
        // browser recognizer from an earlier run must be aborted.
        stopRecognition();
        browserMicWantedRef.current = false;
        const ready = await ensureMicrophone();
        if (!ready) {
          setStatus('ready');
          return;
        }
        // Start accepting frames before the worklet module finishes loading.
        captureActiveRef.current = true;
        await ensurePcmCapture();
        if (audioContextRef.current && audioContextRef.current.state !== 'running') {
          void audioContextRef.current.resume().catch(() => undefined);
        }
        listeningRef.current = true;
        setMicStatus('listening');
        listenStarted();
        setStatus('listening');
        lastAudioFrameRef.current = Date.now();
        startCaptureWatchdog();
      } else {
        // The browser recognizer owns the mic; drop the server capture flags
        // so the worklet cannot also stream this audio.
        stopCapture();
        if (!isSpeechSupported()) {
          // Firefox (and keyless deployments generally): there is no browser
          // recognizer to wait for, so go straight to typed answers instead
          // of flashing a listening state that can never hear anything.
          browserMicWantedRef.current = false;
          openTypedFallback(copy.notices.sttUnsupported, 'unsupported');
          setStatus('ready');
          return;
        }
        browserMicWantedRef.current = true;
        setMicStatus('requesting');
        setStatus('listening');
        // start() opens the permission prompt; report ready from onstart only.
        sendInputState('opening');
        startBrowserRecognition();
      }
    } catch {
      openTypedFallback(copy.notices.micCouldNotStart, 'idle');
      setStatus('ready');
    }
  }

  function resumeAfterGate() {
    if (stageRef.current !== 'live' || speakingRef.current) return;
    void startListening(true);
  }

  function bargeIn() {
    const currentReveal = revealRef.current;
    if (currentReveal && currentReveal.phase === 'read') {
      // Explicit skip: the answer is on screen and the child taps the mic
      // during the model read. Stop playback first (its onended is
      // detached, so the stop cannot fire a false 'ended'), then complete
      // exactly once as 'skipped' — opening read-back for a 'say' reveal.
      const revealId = currentReveal.revealId;
      stopAllAudio();
      stopSpeaking();
      completeRevealPlayback(revealId, 'skipped');
      return;
    }
    if (isSpeaking) {
      stopAllAudio();
      send({ type: 'interrupt' });
      void startListening(true);
      return;
    }
    // The mic is already open. Tapping again must never stop the recording;
    // it only retries permission when the mic never started.
    if (micStatus !== 'listening') void startListening(true);
  }

  function playServerAudio(
    base64: string,
    mime: string | null,
    fallbackText: string,
    isReveal = false,
    revealId?: string,
  ) {
    // The mic stays open: barge-in is handled by stopping playback, not by
    // closing the capture stream.
    if (!base64) {
      speakFallback(fallbackText, isReveal, revealId);
      return;
    }
    // One server clip at a time. Without this the previous line keeps playing
    // under the next one (and its blob URL leaks) whenever the server's
    // estimate of the clip length undershoots.
    stopAllAudio();
    try {
      const bytes = Uint8Array.from(atob(base64), (char) => char.charCodeAt(0));
      const blob = new Blob([bytes], { type: mime || 'audio/mpeg' });
      const url = URL.createObjectURL(blob);
      const audio = new Audio(url);
      audioRef.current = audio;
      audioUrlRef.current = url;
      speakingRef.current = true;
      setIsSpeaking(true);
      setStatus('speaking');
      audio.onplaying = () => {
        markVoiceStarted();
        if (isReveal && revealRef.current && !revealStartedRef.current) {
          revealStartedRef.current = true;
          const current = revealRef.current;
          const durationMs =
            Number.isFinite(audio.duration) && audio.duration > 0
              ? audio.duration * 1000
              : Math.max(2000, current.words.length * 380);
          const { starts } = resolveWordStarts({ words: current.words, marks: current.marks, durationMs });
          startRevealHighlight(() => audio.currentTime * 1000, durationMs, starts);
        }
      };
      audio.onended = () => {
        speakingRef.current = false;
        setIsSpeaking(false);
        if (audioUrlRef.current) URL.revokeObjectURL(audioUrlRef.current);
        audioUrlRef.current = null;
        audioRef.current = null;
        // This element is playing the reveal clip itself, so its own end
        // is actual playback completion for this transport.
        if (isReveal && completeRevealPlayback(revealId, 'ended')) {
          return;
        }
        if (stageRef.current === 'live' && autoListenRef.current && !revealRef.current) {
          void startListening();
        }
      };
      audio.onerror = () => {
        reportVoiceIssue(
          copy.notices.voiceCouldNotPlay,
        );
        stopAllAudio();
        speakFallback(fallbackText, isReveal, revealId);
      };
      void audio.play().catch(() => {
        reportVoiceIssue(
          copy.notices.voiceBlocked,
        );
        stopAllAudio();
        speakFallback(fallbackText, isReveal, revealId);
      });
    } catch {
      reportVoiceIssue(
        copy.notices.voiceCouldNotPlay,
      );
      speakFallback(fallbackText, isReveal, revealId);
    }
  }

  function speakFallback(text: string, isReveal = false, revealId?: string) {
    if (!isTtsSupported()) {
      reportVoiceIssue(
        copy.notices.browserCannotPlay,
      );
    }
    const capturedRevealId = revealId ?? (isReveal ? revealRef.current?.revealId : undefined);
    if (isReveal && revealRef.current && !revealStartedRef.current) {
      revealStartedRef.current = true;
      const current = revealRef.current;
      const total = fallbackDurationMs(current.words, current.marks);
      const { starts } = resolveWordStarts({ words: current.words, marks: current.marks, durationMs: total });
      startRevealHighlight(() => 0, total, starts);
    }
    speakingRef.current = true;
    setIsSpeaking(true);
    setStatus('speaking');
    // Browser fallback follows the same rule as the server voice: English
    // keeps its faster classroom pace, Hindi/Marathi speak at natural speed.
    const fallbackRate = browserRate(language);
    speakText(
      text,
      asAnswerLanguage(language),
      fallbackRate,
      () => {
        clearVoiceWatchdog();
        speakingRef.current = false;
        setIsSpeaking(false);
        // The browser utterance for the reveal clip itself ending is this
        // transport's actual playback completion. completeRevealPlayback
        // stays idempotent against a skip that already completed it.
        if (isReveal && completeRevealPlayback(capturedRevealId, 'ended')) {
          return;
        }
        if (stageRef.current === 'live' && autoListenRef.current && !revealRef.current) void startListening();
      },
      () => {
        clearVoiceWatchdog();
        reportVoiceIssue(
          copy.notices.voiceCouldNotPlay,
        );
      },
      () => {
        markVoiceStarted();
      },
    );
  }

  function handleEvent(event: RecitationEvent) {
    switch (event.type) {
      case 'ready':
        sttProviderRef.current = event.stt_provider ?? 'browser';
        voiceProviderRef.current = event.voice_provider ?? 'browser';
        setVoiceProvider(voiceProviderRef.current);
        setSttProvider(event.stt_provider ?? 'browser');
        setStatus('ready');
        return;
      case 'question':
        clearReveal();
        if (event.question) setQuestion(event.question);
        if (event.progress) setProgress(event.progress);
        if (typeof event.index === 'number') setIndex(event.index);
        if (typeof event.total === 'number') setTotal(event.total);
        setLiveTranscript(''); setTutorLine('');
        // A question change must not throw away an answer being typed.
        if (!(typedOpenRef.current && document.activeElement?.id === 'recite-typed')) {
          typedOpenRef.current = false;
          setTypedOpen(false);
          setDraft('');
        }
        return;
      case 'assistant': {
        const text = event.text ?? '';
        setTutorLine(text);
        const { isReveal, revealId } = revealRefForAssistantEvent(event, revealRef.current);
        addConversation('assistant', text);
        if (event.streaming) {
          if (isReveal) {
            revealClipRef.current = true;
            revealClipIdRef.current = revealId;
          }
          armVoiceWatchdog();
          speakingRef.current = true;
          setIsSpeaking(true);
          setStatus('speaking');
          return;
        }
        if (event.audio) {
          armVoiceWatchdog();
          playServerAudio(event.audio, event.mime ?? null, text, isReveal, revealId);
        } else {
          if (event.tts_error) {
            setNotice(copy.notices.voiceUnavailable(TUTOR_NAME));
          }
          armVoiceWatchdog();
          if (voiceProviderRef.current !== 'browser') {
            // Server-voice session: no audio frame, and text is already shown.
            console.warn('Audio-less assistant frame in server-voice session; text only.');
            return;
          }
          speakFallback(text, isReveal, revealId);
        }
        return;
      }
      case 'assistant.start':
        armVoiceWatchdog();
        speakingRef.current = true;
        setIsSpeaking(true);
        setStatus('speaking');
        return;
      case 'assistant.audio':
        queueAssistantAudio(event.data ?? '', event.sampleRate ?? PLAYBACK_SAMPLE_RATE);
        return;
      case 'assistant.end':
        // Generation/buffering finished only. This never completes a
        // reveal: the queued PCM source's own onended does that.
        finishAssistantAudio();
        return;
      case 'answer.reveal.end': {
        // Bounded fallback for a missing acknowledgement. Honour it only
        // when it names the mounted reveal; stale ids are ignored.
        const current = revealRef.current;
        if (!current || !isCurrentRevealId(event.reveal_id, current.revealId)) return;
        if (current.phase === 'say' || current.exiting) return;
        stopAllAudio();
        completeRevealPlayback(event.reveal_id, 'ended');
        return;
      }
      case 'answer.reveal': {
        const { state: next, marksInvalid } = buildRevealState(
          event,
          question?.id ?? '',
        );
        if (marksInvalid) {
          logInvalidMarksOnce(marksDiagnosticKeysRef.current, next.revealId ?? `${next.questionId}:${next.answer}`);
        }
        if (revealExitTimerRef.current) {
          window.clearTimeout(revealExitTimerRef.current);
          revealExitTimerRef.current = null;
        }
        clearRevealTimer();
        revealStartedRef.current = false;
        revealFocusRef.current = false;
        revealClipRef.current = false;
        revealClipIdRef.current = undefined;
        revealRef.current = next;
        setReveal(next);
        setReadbackTyped(false);
        setLiveTranscript('');
        setStatus('speaking');
        return;
      }
      case 'assistant.stop': {
        const current = revealRef.current;
        // Only a stop that names the mounted reveal is an explicit skip:
        // stop the audio first, then complete once as 'skipped'. A generic
        // or stale stop never completes a reveal on its own.
        if (
          current &&
          current.phase === 'read' &&
          !current.exiting &&
          isCurrentRevealId(event.reveal_id, current.revealId)
        ) {
          const revealId = current.revealId;
          stopAllAudio();
          completeRevealPlayback(revealId, 'skipped');
          return;
        }
        stopAllAudio();
        return;
      }
      case 'readback.result': {
        const current = revealRef.current;
        // Read-back input is accepted only after playback completion.
        if (!current || current.mode !== 'say' || current.phase !== 'say') return;
        updateReadbackHeard(event.text ?? current.heard);
        scheduleReadbackFinish(600);
        return;
      }
      case 'transcript.partial':
        if (revealRef.current?.mode === 'say') {
          // Before completion the child may be heard, but nothing is
          // accepted as read-back yet.
          if (revealRef.current.phase === 'say') updateReadbackHeard(event.text ?? '');
          return;
        }
        setLiveTranscript(event.text ?? '');
        return;
      case 'transcript.final':
        if (event.text) addConversation('student', event.text);
        setLiveTranscript('');
        setStatus('thinking');
        return;
      case 'progress': {
        const next = event.progress;
        if (next) {
          const previous = progressRef.current;
          progressRef.current = next;
          setProgress(next);
          // A turn that lands every word goes straight on, with no reveal
          // sheet, so the chime is the only sign it landed. Once per question.
          if (next.complete && !(previous?.question_id === next.question_id && previous.complete) && !revealRef.current) {
            cueCorrect();
          }
        }
        if (typeof event.index === 'number') setIndex(event.index);
        if (typeof event.total === 'number') setTotal(event.total);
        return;
      }
      case 'thinking':
        setStatus('thinking');
        return;
      case 'speech.start':
        // During the model read, keep the reveal source alive so its own
        // onended can complete the reveal; a genuine barge-in completes via
        // a matched assistant.stop or an explicit mic tap. Outside 'read'
        // speech cuts tutor playback. Speech events never complete a reveal.
        if (revealRef.current?.phase !== 'read') stopAllAudio();
        if (revealRef.current?.mode === 'say' && revealRef.current.phase === 'say') {
          clearReadbackFinishTimer();
        }
        return;
      case 'speech.end':
      case 'speech.stop':
        // A pause, not necessarily the end. These never complete a reveal.
        if (revealRef.current?.phase === 'read') return;
        if (revealRef.current?.mode === 'say') {
          if (revealRef.current.phase === 'say') scheduleReadbackFinish();
          return;
        }
        stopAllAudio();
        return;
      case 'trap':
        setNotice(copy.notices.fixOneAnswer);
        return;
      case 'summary':
        clearReveal();
        // Normal completion never hits the HTTP end-session call; drop the
        // cached Home so it cannot offer Continue for this finished session.
        dropCached(HOME_CACHE_KEY);
        void refresh();
        if (event.summary) setSummary(event.summary);
        // End the live loop immediately so a queued restart cannot reopen the
        // mic after the session has finished.
        stageRef.current = 'ended';
        browserMicWantedRef.current = false;
        setStage('ended');
        setStatus('ready');
        stopRecognition();
        stopCapture();
        stopAllAudio();
        // D13: the completion cue is the accepted fanfare; the card holds.
        cueComplete();
        return;
      case 'provider.error':
        setNotice(event.message ?? copy.notices.speechProviderTrouble);
        reportVoiceIssue(event.message ?? copy.notices.speechProviderTrouble);
        if (event.fatal) {
          sttProviderRef.current = 'browser';
          voiceProviderRef.current = 'browser';
          setSttProvider('browser');
          setVoiceProvider('browser');
          setTypedOpen(true);
        }
        return;
      case 'error':
      case 'provider_error':
        setNotice(event.message ?? copy.notices.somethingWentWrong);
        reportVoiceIssue(event.message ?? copy.notices.voiceConnectionFailed);
        return;
      default:
        return;
    }
  }

  async function sendReadyWhenPlayable() {
    // The server holds the first question until this frame. Wait for playback
    // to run (a suspended context swallows the opening words), never for the
    // mic: the first tutor turn opens it when its clip ends.
    if (readySentRef.current) return;
    const context = playbackContextRef.current ?? openPlaybackContext();
    playbackContextRef.current = context;
    await waitForPlayable(context);
    if (readySentRef.current) return;
    readySentRef.current = true;
    send({ type: 'ready' });
  }

  function connect(sessionId: string) {
    // One session, one socket. A previous socket would keep its own STT
    // pipeline alive and both would send turns for the same microphone.
    const previous = socketRef.current;
    socketRef.current = null;
    if (previous) {
      // Detach first: the old socket's close handler must not mark the new
      // session as errored while its replacement is still connecting.
      previous.onopen = null;
      previous.onmessage = null;
      previous.onerror = null;
      previous.onclose = null;
      try {
        previous.close();
      } catch {
        // Already closed.
      }
    }
    const socket = new WebSocket(recitationSocketUrl(sessionId));
    socketRef.current = socket;
    readySentRef.current = false;
    socket.onopen = () => {
      setStatus('ready');
      setNotice('');
      // A reconnect must re-learn a typed panel or a pending mic prompt; the
      // state may have been set before this socket existed.
      send({ type: 'input', state: inputStateRef.current });
      // The first turn owns the mic: the server speaks the question and the
      // audio-ended paths (or the voice watchdog) open it when that clip ends.
      void sendReadyWhenPlayable();
    };
    socket.onmessage = (message) => {
      try {
        handleEvent(JSON.parse(message.data as string) as RecitationEvent);
      } catch {
        // Ignore malformed frames rather than breaking the session.
      }
    };
    socket.onerror = () => {
      setNotice(copy.notices.voiceConnectionTrouble);
      reportVoiceIssue(copy.notices.voiceConnectionTrouble);
      // Do not open the typed panel here: it also disables mic restarts, so a
      // single transport hiccup would leave the session without a microphone.
    };
    socket.onclose = () => {
      if (stageRef.current === 'live') {
        setStatus('error');
        browserMicWantedRef.current = false;
        captureActiveRef.current = false;
        stopCapture();
        stopRecognition();
        stopAllAudio();
        releaseVoiceCapture();
        setNotice(copy.notices.voiceConnectionClosed);
        reportVoiceIssue(copy.notices.voiceConnectionClosed);
      }
    };
  }

  async function startSession() {
    if (!detail) return;
    // A new run starts from a clean STT slate: no leftover browser
    // recognizer and no leftover capture from an earlier attempt.
    stopRecognition();
    stopCapture();
    // Everything that needs a user activation happens here, synchronously,
    // before the first await: unlock playback, unlock the 16 kHz capture
    // context, and ask for the mic while the click is still live. Without
    // this, Brave can leave the capture context suspended and the permission
    // prompt unattached until the child presses the mic orb.
    primePlayback();
    primeCaptureGraph();
    primeSpeechSynthesis();
    unlockFeedbackAudio();
    void ensureMicrophone();
    // Keep the ref in step: socket.onopen runs before the passive stage effect.
    stageRef.current = 'live';
    setStage('live');
    setStatus('connecting');
    setNotice('');
    setVoiceNotice('');
    clearVoiceWatchdog();
    setSummary(null);
    try {
      const created = await createSessionRequest(
        detail.chapter.id,
        language,
        detail.assignment?.id ?? null,
      );
      setSession(created);
      setQuestion(created.question);
      setProgress(created.progress);
      setTotal(created.chapter.question_count || detail.questions.length);
      setIndex(
        Math.max(
          0,
          detail.questions.findIndex((candidate) => candidate.id === created.question.id),
        ),
      );
      setVoiceProvider(created.voice_provider);
      setSttProvider(created.stt_provider);
      setLanguage(asAnswerLanguage(created.language));
      // Set this before connect(): its onopen handler runs before React can
      // re-render, and startListening must already know the real provider.
      sttProviderRef.current = created.stt_provider;
      connect(created.session_id);
    } catch (err) {
      setStage('setup');
      setLoadError(messageOf(err, copy.notices.sessionCouldNotStart));
    }
  }

  function requestEnd() {
    stopAllAudio();
    stopRecognition();
    stopCapture();
    setEndOpen(false);
    stageRef.current = 'ended';
    setStage('ended');
    send({ type: 'end' });
    if (socketRef.current?.readyState !== WebSocket.OPEN && session) {
      void endSessionRequest(session.session_id)
        .then(() => { dropCached(HOME_CACHE_KEY); void refresh(); }).catch(() => undefined)
        .finally(() => navigate(`/report/session/${session.session_id}`, { replace: true }));
    }
  }

  if (loadError) {
    return (
      <section className="page narrow-page centered-empty">
        <span className="empty-illustration" aria-hidden="true">
          <Sprout size={38} />
        </span>
        <h1>{copy.notices.chapterNotReady}</h1>
        <p className="muted">{loadError}</p>
        <Link to="/" className="button button-primary">
          {uiCopy.backHome}
        </Link>
      </section>
    );
  }

  if (!detail) {
    return (
      <div className="page recite-loading">
        <div className="skeleton skeleton-title" />
        <div className="skeleton skeleton-line" />
        <div className="skeleton skeleton-card" />
      </div>
    );
  }

  if (stage === 'setup') {
    return (
      <div className="page recite-setup-page">
        <div className="chapter-mode-row">
          <Link to="/" className="back-link">
            <ArrowLeft size={17} /> {uiCopy.backHome}
          </Link>
          <ChapterModes chapterId={detail.chapter.id} active="practice" />
        </div>
        <section className="recite-setup-hero">
          <div>
            <p className="eyebrow">
              {detail.assignment ? copy.assignedBy(copy.teacherName) : copy.practiceChapter}
            </p>
            <h1>
              {copy.letsPractiseBefore}
              <span className="highlighter">
                {detail.chapter.title}
                {copy.letsPractiseAfter}
              </span>
            </h1>
            <p className="page-lead">{detail.chapter.summary}</p>
            <div className="meta-row">
              <span>
                <Headphones size={15} /> {copy.questionsCount(detail.chapter.question_count)}
              </span>
              <span>
                <Mic size={15} /> {copy.voiceFirst}
              </span>
              <span>
                <ShieldCheck size={15} /> {copy.noTimer}
              </span>
            </div>
          </div>
        </section>

        <section className="recite-start-card">
          <div>
            <h2>{copy.startCardTitle(detail.chapter.question_count)}</h2>
            <p className="muted">{copy.startCardBody(TUTOR_NAME)}</p>
          </div>
          <button type="button" className="button button-primary button-large" onClick={() => void startSession()}>
            <Mic size={20} /> {copy.startQuestion(detail.chapter.question_count)}{' '}
            <ArrowRight size={18} />
          </button>
          <p className="tiny-print">
            {session ? copy.continuingSession : copy.micPermission}
          </p>
        </section>

        {detail.assignment && (
          <section className="recite-assignment-note">
            <CheckCircle2 size={18} />
            <div>
              <strong>{detail.assignment.title}</strong>
              <p>{detail.assignment.instructions}</p>
            </div>
          </section>
        )}
      </div>
    );
  }

  const currentNumber = Math.min(index + 1, total || detail.chapter.question_count);
  const progressPercent = total ? Math.round(((index + (progress?.complete ? 1 : 0)) / total) * 100) : 0;
  const prompt = displayPrompt(question, progress, language, detail.questions[0]);
  const { visibleChunks, correctCount, total: saidTotal } = progressChunkView(progress);
  const showPointsSaid = shouldShowSaidPoints({
    stage, reveal: Boolean(reveal), summary: Boolean(summary),
    progress, questionId: question?.id ?? null, visibleCount: visibleChunks.length,
  });

  if (summary) {
    const chapterMeta = `${detail.chapter.class_level} ${detail.subject.name}`;
    return <ReciteComplete summary={summary} chapterTitle={detail.chapter.title} chapterMeta={chapterMeta} sessionId={session?.session_id} copy={copy} />;
  }

  return (
    <div className="recite-live-page">
      <ReciteTopbar
        chapterTitle={detail.chapter.title}
        chapterMeta={`${detail.chapter.class_level} · ${detail.subject.name}`}
        language={languageLabel(language)}
        muted={muted}
        copy={copy}
        onToggleSound={toggleMuted}
        onOpenTranscript={() => setTranscriptOpen(true)}
        onEnd={() => setEndOpen(true)}
      />

      {voiceNotice && (
        <div className="voice-notice" role="alert">
          <AlertTriangle size={17} aria-hidden="true" />
          <span>{voiceNotice}</span>
          <button
            type="button"
            className="voice-notice-action"
            onClick={() => void retryVoice()}
          >
            {copy.notices.trySoundAgain}
          </button>
          <button
            type="button"
            className="voice-notice-close"
            onClick={() => setVoiceNotice('')}
            aria-label={copy.notices.dismissVoice}
          >
            <X size={15} />
          </button>
        </div>
      )}

      <div className="exam-progress-shell">
        <div
          className="exam-progress-bar"
          role="progressbar"
          aria-valuemin={0}
          aria-valuemax={total || detail.chapter.question_count}
          aria-valuenow={currentNumber}
          aria-label={copy.questionOf(currentNumber, total || detail.chapter.question_count)}
        >
          <span style={{ width: `${progressPercent}%` }} />
        </div>
        <div className="exam-progress-meta">
          <strong>{copy.questionOf(currentNumber, total || detail.chapter.question_count)}</strong>
          <div className="progress-dots" aria-hidden="true">
            {Array.from({ length: total || detail.chapter.question_count }, (_, dot) => (
              <span key={dot} className={`progress-dot ${dot < index ? 'is-done' : ''} ${dot === index ? 'is-current' : ''}`}>
                {dot + 1}
              </span>
            ))}
          </div>
        </div>
      </div>

      <div className="recite-layout">
        <div className="recite-main">
          <article className={`exam-question-card recite-question-card ${isSpeaking ? 'tara-is-speaking' : ''} ${reveal ? 'is-revealing' : ''}`}>
            <div className="question-speaker">
              <TaraAvatar size="medium" speaking={isSpeaking} />
              <div>
                <span className="speaker-name">{TUTOR_NAME}</span>
                <span className="speaker-status">
                  {status === 'speaking'
                    ? copy.statusSpeaking
                    : status === 'listening'
                      ? copy.statusListening
                      : status === 'thinking'
                        ? copy.statusThinking
                        : copy.statusReady}
                </span>
              </div>
              <span className="soft-note">
                <Volume2 size={15} /> {languageLabel(language)}
              </span>
            </div>

            {reveal ? (
              reveal.phase === 'say' ? (
                <Readback
                  answer={reveal.answer}
                  heard={reveal.heard}
                  done={reveal.done}
                  busy={status === 'thinking'}
                  typedOpen={readbackTyped}
                  micUnsupported={micStatus === 'unsupported' || micStatus === 'denied'}
                  nextLabel={
                    currentNumber >= (total || detail.chapter.question_count)
                      ? copy.finish
                      : copy.nextQuestion
                  }
                  question={prompt}
                  copy={copy}
                  sectionRef={revealSectionRef}
                  onTyped={setReadbackTranscript}
                  onSubmit={submitReadback}
                  onRetry={retryReadback}
                  onToggleTyping={() => setReadbackTyped((open) => !open)}
                  onLanded={cueCorrect}
                />
              ) : (
                <AnswerReveal
                  answer={reveal.answer}
                  points={reveal.points}
                  activeWord={reveal.activeWord}
                  marks={reveal.marks}
                  exiting={reveal.exiting}
                  question={prompt}
                  copy={copy}
                  sectionRef={revealSectionRef}
                />
              )
            ) : (
              <div className="question-copy">
                <h1 className="exam-question-text">{prompt}</h1>
                {tutorLine && tutorLine.trim() !== prompt.trim() && (
                  <p className="recite-tutor-line" aria-live="polite">{tutorLine}</p>
                )}
                {showPointsSaid && (
                  <div className="recite-points-said">
                    <p className="recite-points-count">
                      {copy.pointsSaid(correctCount, saidTotal)}
                    </p>
                    <div className="recite-chips">
                      {visibleChunks.slice(0, 8).map((chunk, pointIndex) => {
                        const displayState = chunkDisplayState(chunk.state);
                        const stateLabel =
                          displayState === 'near'
                            ? copy.pointStateNear
                            : displayState === 'wrong'
                              ? copy.pointStateWrong
                              : copy.pointStateCorrect;
                        return (
                          <span
                            className={`recite-chip is-${displayState}`}
                            key={`${chunk.label}-${pointIndex}`}
                          >
                            {chunk.state === 'correct' ? (
                              <Check size={12} aria-hidden="true" />
                            ) : displayState === 'near' ? (
                              <PencilLine size={12} aria-hidden="true" />
                            ) : (
                              <X size={12} aria-hidden="true" />
                            )}
                            {chunk.text}
                            <span className="sr-only">, {stateLabel}</span>
                          </span>
                        );
                      })}
                    </div>
                  </div>
                )}
                {isSpeaking && <p className="speaking-hint">{copy.speakingHint}</p>}
              </div>
            )}

            <div className="recite-voice-zone">
              <button
                ref={micRef}
                type="button"
                className={`mic-orb ${micStatus === 'listening' ? 'is-listening' : ''} ${status === 'thinking' ? 'is-checking' : ''} ${micStatus === 'denied' || micStatus === 'unsupported' ? 'is-off' : ''}`}
                onClick={bargeIn}
                tabIndex={reveal ? -1 : 0}
                disabled={status === 'thinking' || micStatus === 'requesting'}
                aria-label={isSpeaking ? copy.interruptAndSpeakAria : status === 'thinking' ? copy.statusChecking : micStatus === 'listening' ? copy.statusListening : copy.startSpeakingAria}
              >
                <span className="mic-ring ring-one" aria-hidden="true" />
                <span className="mic-ring ring-two" aria-hidden="true" />
                <Mic size={34} />
              </button>
              {!reveal && (
                <div className="voice-copy">
                  <strong>
                    {micStatus === 'requesting'
                      ? copy.openingMic
                      : micStatus === 'listening'
                        ? copy.statusListening
                        : status === 'thinking'
                          ? copy.statusChecking + '…'
                          : isSpeaking
                            ? copy.statusSpeaking
                            : copy.tapToAnswer}
                  </strong>
                  <p>
                    {micStatus === 'listening'
                      ? copy.pauseWhenDone
                      : copy.typeBelowHint}
                  </p>
                  {liveTranscript && (
                    <div className="live-transcript" aria-live="polite">
                      <span className="live-dot" />
                      {liveTranscript}
                    </div>
                  )}
                  {status === 'thinking' && (
                    <span className="recite-thinking">
                      <Loader2 size={15} className="spin" /> {copy.thinkingWithYou}
                    </span>
                  )}
                </div>
              )}
            </div>

            {!reveal && (
              <>
                {notice && (
                  <div className="inline-notice" role="status">
                    <CircleHelp size={17} />
                    <span>{notice}</span>
                  </div>
                )}

                {typedOpen && (
                  <div className="typing-fallback">
                    <label htmlFor="recite-typed">{copy.typeInsteadLabel}</label>
                    <textarea
                      id="recite-typed"
                      value={draft}
                      onChange={(event) => setDraft(event.target.value)}
                      placeholder={copy.answerPlaceholder}
                      rows={4}
                    />
                    <div className="typing-actions">
                      <span className="soft-note">
                        <ShieldCheck size={14} /> {copy.answerMattersNote}
                      </span>
                      <button type="button" className="button button-primary" onClick={submitTyped}>
                        <Send size={16} /> {copy.sendAnswer}
                      </button>
                    </div>
                  </div>
                )}

                <div className="exam-controls recite-controls">
                  <button type="button" className="ink-link" onClick={() => void retryVoice()}>
                    <Volume2 size={16} aria-hidden="true" /> {copy.hearAgain}
                  </button>
                  {!typedOpen ? (
                    <button type="button" className="button button-secondary" onClick={() => setTypedOpen(true)}>
                      <Mic size={17} /> {copy.typeInstead}
                    </button>
                  ) : (
                    <button type="button" className="button button-ghost" onClick={() => { typedOpenRef.current = false; setTypedOpen(false); resumeAfterGate(); }}>{copy.hideTyping}</button>
                  )}
                </div>
                <p className="auto-listen-note">
                  <ShieldCheck size={14} />
                  {micStatus === 'unsupported'
                    ? copy.micUnsupportedNote
                    : copy.autoListenNote(TUTOR_NAME)}
                </p>
              </>
            )}
          </article>

          <section className="recite-conversation" aria-label={copy.conversationLabel}>
            <div className="recite-conversation-head">
              <span className="soft-note">
                {conversation.length ? copy.savedToSession : copy.firstQuestionWaiting}
              </span>
            </div>
            <div
              className="recite-conversation-body"
              ref={transcriptRef}
              role="log"
              aria-live="polite"
              aria-relevant="additions text"
              aria-label={copy.conversationSoFar}
              tabIndex={0}
            >
              <ConversationTurns
                turns={conversation}
                studentName={user?.name ?? 'You'}
                tutorName={TUTOR_NAME}
                emptyText={copy.conversationEmpty(TUTOR_NAME)}
              />
            </div>
          </section>
        </div>

        <aside className="recite-side">
          <section className="recite-side-card personal-card">
            <p className="eyebrow">{copy.yourTutor}</p>
            <div className="recite-tutor-row">
              <TaraAvatar size="small" speaking={isSpeaking} />
              <div>
                <strong>{TUTOR_NAME}</strong>
                <p className="muted">{copy.tutorBlurb}</p>
              </div>
            </div>
            <p className="muted">
              {sttProvider === 'deepgram'
                ? copy.providerDeepgram
                : sttProvider === 'sarvam'
                  ? copy.providerSarvamBoth
                  : voiceProvider === 'sarvam'
                    ? copy.providerSarvamVoice
                    : copy.providerBrowser}
            </p>
          </section>

          <section className="safe-card">
            <span className="safe-icon">
              <ShieldCheck size={21} />
            </span>
            <div>
              <h3>{copy.noExamVoice}</h3>
              <p>{copy.noExamVoiceBody}</p>
            </div>
          </section>
        </aside>
      </div>

      <Modal
        open={endOpen}
        onClose={() => { endOpenRef.current = false; setEndOpen(false); resumeAfterGate(); }}
        title={copy.notices.endPracticeTitle}
      >
        <p className="muted">{copy.notices.endPracticeBody}</p>
        <div className="modal-actions">
          <button type="button" className="button button-secondary" onClick={() => { endOpenRef.current = false; setEndOpen(false); resumeAfterGate(); }}>
            {copy.notices.keepGoing}
          </button>
          <button type="button" className="button button-primary" onClick={requestEnd}>
            {copy.notices.endAndSummary}
          </button>
        </div>
      </Modal>

      <Modal
        open={transcriptOpen}
        onClose={() => setTranscriptOpen(false)}
        title={copy.conversationLabel}
      >
        <div className="recite-transcript-sheet" role="log" aria-label={copy.conversationSoFar}>
          <ConversationTurns
            turns={conversation}
            studentName={user?.name ?? 'You'}
            tutorName={TUTOR_NAME}
            emptyText={copy.conversationEmpty(TUTOR_NAME)}
            keyPrefix="sheet-"
          />
        </div>
      </Modal>

      {summary && (
        <div className="recite-summary-toast" role="status">
          <CheckCircle2 size={18} /> {copy.notices.summarySaved}
        </div>
      )}
    </div>
  );
}
