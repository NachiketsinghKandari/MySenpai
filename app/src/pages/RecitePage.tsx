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
  Send,
  ShieldCheck,
  Sprout,
  Square,
  Volume2,
  X,
} from 'lucide-react';
import { AnswerReveal } from '../components/AnswerReveal';
import { Readback } from '../components/Readback';
import { ChapterModes } from '../components/ChapterModes';
import { Modal } from '../components/Modal';
import { TaraAvatar } from '../components/TaraAvatar';
import { Link, navigate, useLocation } from '../lib/router';
import { useAuth } from '../lib/auth';
import { TUTOR_NAME } from '../lib/tutor';
import {
  chapterRequest,
  createSessionRequest,
  endSessionRequest,
  recitationSocketUrl,
  type ApiChapterDetail,
  type ApiProgress,
  type ApiQuestion,
  type ApiSessionCreated,
  type RecitationSummary,
} from '../lib/api';
import {
  createRecognizer,
  isTtsSupported,
  languageLabel,
  speakText,
  stopSpeaking,
  type SpeechRecognitionLike,
} from '../lib/speech';
import type { AnswerLanguage } from '../types';
import { estimateWordStarts, wordStartsFromPcm } from '../lib/wordTiming';
import { mergeHeard } from '../lib/readback';

type ReciteStage = 'setup' | 'live' | 'ended';
type VoiceStatus = 'connecting' | 'ready' | 'speaking' | 'listening' | 'thinking' | 'error';

interface AnswerRevealState {
  questionId: string;
  answer: string;
  points: string[];
  words: string[];
  activeWord: number;
  wordStartsMs?: number[];
  exiting?: boolean;
  /** "say" means Tara is modelling an answer the child could not give. */
  mode: 'show' | 'say';
  /** "read" is Tara reading; "say" is the child reading it back. */
  phase: 'read' | 'say';
  heard: string;
  done: boolean;
}

interface RecitationEvent {
  type: string;
  text?: string;
  answer?: string;
  points?: string[];
  question_id?: string;
  audio?: string | null;
  mime?: string | null;
  streaming?: boolean;
  data?: string;
  sampleRate?: number;
  tts_error?: string | null;
  message?: string;
  fatal?: boolean;
  source?: string;
  session_id?: string;
  summary?: RecitationSummary;
  question?: ApiQuestion;
  progress?: ApiProgress;
  index?: number;
  total?: number;
  voice_provider?: 'sarvam' | 'browser';
  stt_provider?: 'sarvam' | 'deepgram' | 'browser';
  language?: string;
  error?: string;
  mode?: 'show' | 'say';
}

const SUPPORTED_ANSWER_LANGUAGES: AnswerLanguage[] = ['en', 'hi', 'hinglish', 'mr', 'kn'];

function asAnswerLanguage(language: string | undefined): AnswerLanguage {
  return SUPPORTED_ANSWER_LANGUAGES.includes(language as AnswerLanguage)
    ? (language as AnswerLanguage)
    : 'en';
}

function localizedPrompt(
  question: ApiQuestion | null | undefined,
  language: AnswerLanguage,
): string {
  if (!question) return '';
  if (language === 'hi' && question.prompt_hi) return question.prompt_hi;
  if (language === 'mr' && question.prompt_mr) return question.prompt_mr;
  if (language === 'hinglish' && question.prompt_hinglish) return question.prompt_hinglish;
  return question.prompt;
}

function floatToPcm16(input: Float32Array): Int16Array {
  const output = new Int16Array(input.length);
  for (let index = 0; index < input.length; index += 1) {
    const sample = Math.max(-1, Math.min(1, input[index]));
    output[index] = sample < 0 ? sample * 0x8000 : sample * 0x7fff;
  }
  return output;
}

function pcmToBase64(samples: Int16Array): string {
  const bytes = new Uint8Array(samples.buffer, samples.byteOffset, samples.byteLength);
  let binary = '';
  const chunk = 0x8000;
  for (let index = 0; index < bytes.length; index += chunk) {
    binary += String.fromCharCode(...bytes.subarray(index, index + chunk));
  }
  return btoa(binary);
}

function mergePcm(buffers: Int16Array[]): Int16Array {
  const length = buffers.reduce((sum, buffer) => sum + buffer.length, 0);
  const merged = new Int16Array(length);
  let offset = 0;
  for (const buffer of buffers) {
    merged.set(buffer, offset);
    offset += buffer.length;
  }
  return merged;
}

function base64ToPcm16(encoded: string): Int16Array {
  const binary = atob(encoded);
  const bytes = new Uint8Array(binary.length);
  for (let index = 0; index < binary.length; index += 1) {
    bytes[index] = binary.charCodeAt(index);
  }
  return new Int16Array(bytes.buffer, 0, Math.floor(bytes.length / 2));
}

/**
 * Open the playback graph at the rate the clips are synthesised at.
 *
 * Some WebKit/Android builds reject a hardware-independent sample rate. The
 * graph resamples our 24 kHz buffers when it runs at 44.1/48 kHz, so the
 * default rate is a correct fallback and much better than a silent tutor.
 */
function openPlaybackContext(rate = 24000): AudioContext {
  try {
    return new AudioContext({ sampleRate: rate });
  } catch {
    return new AudioContext();
  }
}

export function RecitePage({ chapterId }: { chapterId: string }) {
  const { user } = useAuth();
  const { query } = useLocation();
  const [detail, setDetail] = useState<ApiChapterDetail | null>(null);
  const [loadError, setLoadError] = useState('');
  const [stage, setStage] = useState<ReciteStage>('setup');
  const [language, setLanguage] = useState<AnswerLanguage>('en');
  const [session, setSession] = useState<ApiSessionCreated | null>(null);
  const [question, setQuestion] = useState<ApiQuestion | null>(null);
  const [progress, setProgress] = useState<ApiProgress | null>(null);
  const [index, setIndex] = useState(0);
  const [total, setTotal] = useState(0);
  const [status, setStatus] = useState<VoiceStatus>('ready');
  const [notice, setNotice] = useState('');
  const [voiceNotice, setVoiceNotice] = useState('');
  const [liveTranscript, setLiveTranscript] = useState('');
  const [conversation, setConversation] = useState<Array<{ role: 'assistant' | 'student'; text: string }>>([]);
  const transcriptRef = useRef<HTMLDivElement | null>(null);
  const [typedOpen, setTypedOpen] = useState(false);
  const [draft, setDraft] = useState('');
  const [micStatus, setMicStatus] = useState<'idle' | 'requesting' | 'listening' | 'denied' | 'unsupported'>('idle');
  const [endOpen, setEndOpen] = useState(false);
  const [isSpeaking, setIsSpeaking] = useState(false);
  const [reveal, setReveal] = useState<AnswerRevealState | null>(null);
  const [readbackTyped, setReadbackTyped] = useState(false);
  const [summary, setSummary] = useState<RecitationSummary | null>(null);
  const [voiceProvider, setVoiceProvider] = useState<'sarvam' | 'browser'>('browser');
  const [sttProvider, setSttProvider] = useState<'sarvam' | 'deepgram' | 'browser'>('browser');
  // The socket handlers and startListening are bound on the first live render,
  // before setSttProvider has re-rendered. Reading the provider from state
  // there always saw "browser", so a Deepgram/Sarvam session silently ran
  // Web Speech instead of the persistent PCM stream. That is fatal in Brave,
  // whose Web Speech backend is absent. The refs are the source of truth.
  const sttProviderRef = useRef<'sarvam' | 'deepgram' | 'browser'>('browser');

  const socketRef = useRef<WebSocket | null>(null);
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const audioUrlRef = useRef<string | null>(null);
  const playbackContextRef = useRef<AudioContext | null>(null);
  const playbackSourceRef = useRef<AudioBufferSourceNode | null>(null);
  const playbackChunksRef = useRef<Int16Array[]>([]);
  const playbackSampleRateRef = useRef(24000);
  // Utterances arrive faster than real time, so they are played one after
  // another. Starting a second source while the first is still audible is what
  // made Senpai talk over himself.
  const playbackQueueRef = useRef<
    { samples: Int16Array; sampleRate: number; isReveal?: boolean; wordStartsMs?: number[] }[]
  >([]);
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
  const silenceTimerRef = useRef<number | null>(null);
  const stageRef = useRef<ReciteStage>('setup');
  const listeningRef = useRef(false);
  const speakingRef = useRef(false);
  const finalSentRef = useRef(false);
  const autoListenRef = useRef(true);
  const typedOpenRef = useRef(false);
  const endOpenRef = useRef(false);
  const browserMicWantedRef = useRef(false);
  const recognitionRestartRef = useRef<number | null>(null);
  const recognitionFailuresRef = useRef(0);
  const revealRef = useRef<AnswerRevealState | null>(null);
  const revealIntervalRef = useRef<number | null>(null);
  const revealStartedRef = useRef(false);
  const revealExitTimerRef = useRef<number | null>(null);
  const revealFocusRef = useRef(false);
  const revealClipRef = useRef(false);
  const revealSectionRef = useRef<HTMLElement | null>(null);
  const readbackFinishTimerRef = useRef<number | null>(null);
  // The recognizer rebuilds every result of its current run. Remember what was
  // already heard when the run started so a revised word replaces the run's
  // earlier guess instead of being appended to it.
  const readbackBaselineRef = useRef('');
  const voiceWatchdogRef = useRef<number | null>(null);
  const voiceHeardRef = useRef(false);
  const micRef = useRef<HTMLButtonElement | null>(null);

  useEffect(() => {
    stageRef.current = stage;
  }, [stage]);

  useEffect(() => {
    typedOpenRef.current = typedOpen;
  }, [typedOpen]);

  useEffect(() => {
    endOpenRef.current = endOpen;
  }, [endOpen]);

  useEffect(() => {
    let cancelled = false;
    chapterRequest(chapterId)
      .then((result) => {
        if (cancelled) return;
        setDetail(result);
        setLanguage(asAnswerLanguage(result.chapter.language));
      })
      .catch((err) => {
        if (!cancelled) setLoadError(err instanceof Error ? err.message : 'Chapter not found.');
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
    if (silenceTimerRef.current) window.clearTimeout(silenceTimerRef.current);
    silenceTimerRef.current = null;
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
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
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
      let activeWord = -1;
      for (let index = 0; index < starts.length; index += 1) {
        if (elapsed >= starts[index]) activeWord = index;
        else break;
      }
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
        reportVoiceIssue(
          'The browser is still holding the audio. Check the site sound settings, or type your answer.',
        );
        return;
      }
      setVoiceNotice('');
      send({ type: 'repeat' });
    } catch {
      reportVoiceIssue(
        'The browser is still holding the audio. Check the site sound settings, or type your answer.',
      );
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
          reportVoiceIssue(
            "Your browser is holding Tara's voice. Tap the page to allow sound, or type your answer.",
          );
        }
      })
      .catch(() => {
        reportVoiceIssue(
          "Your browser is holding Tara's voice. Tap the page to allow sound, or type your answer.",
        );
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
      reportVoiceIssue(
        "Tara's voice did not start. Her words are on screen — you can type your answer, or tap the mic to speak.",
      );
      speakingRef.current = false;
      setIsSpeaking(false);
      setStatus('ready');
      if (revealRef.current?.mode === 'say' && revealRef.current.phase === 'read') {
        maybeBeginReadback();
      }
    }, 5000);
  }

  // After the model answer has played for a stuck turn, the card becomes a
  // read-along: the same words, now waiting for the child's voice.
  function maybeBeginReadback() {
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
    if (!current || current.mode !== 'say') return;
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
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current.currentTime = 0;
      audioRef.current = null;
    }
    if (audioUrlRef.current) {
      URL.revokeObjectURL(audioUrlRef.current);
      audioUrlRef.current = null;
    }
    if (playbackSourceRef.current) {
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
    playbackSampleRateRef.current = 24000;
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
        reportVoiceIssue(
          "Your browser is holding Tara's voice. Tap the page to allow sound, or type your answer.",
        );
      });
    } catch {
      reportVoiceIssue(
        "Your browser could not open the audio player. Reload the page, or type your answer.",
      );
    }
  }

  function primeCaptureGraph() {
    // Must run synchronously inside the Start click. A 16 kHz context created
    // later (in socket.onopen) can start suspended, and `await resume()` then
    // never settles — no worklet callbacks, no audio, microphone looks dead
    // until the child clicks the mic again.
    try {
      const context = audioContextRef.current ?? new AudioContext({ sampleRate: 16000 });
      audioContextRef.current = context;
      void context.resume().catch(() => undefined);
    } catch {
      // ensurePcmCapture retries and surfaces a real error if this fails.
    }
  }

  function queueAssistantAudio(encoded: string, sampleRate = 24000) {
    if (!encoded) return;
    try {
      const samples = base64ToPcm16(encoded);
      if (revealClipRef.current) {
        // The reveal's word clock reads the finished clip, so it stays whole.
        playbackChunksRef.current.push(samples);
        playbackSampleRateRef.current = sampleRate || 24000;
      } else {
        scheduleStreamChunk(samples, sampleRate || 24000);
      }
      speakingRef.current = true;
      setIsSpeaking(true);
      setStatus('speaking');
    } catch {
      reportVoiceIssue(
        "Tara's voice could not play. You can still read the question and type your answer.",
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
    if (revealRef.current?.mode === 'say') {
      maybeBeginReadback();
      return;
    }
    if (stageRef.current === 'live' && autoListenRef.current && !revealRef.current) {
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
    revealClipRef.current = false;
    if (!chunks.length) {
      if (isReveal && revealRef.current && !revealStartedRef.current) {
        // Server TTS missing: still walk the words at reading pace.
        revealStartedRef.current = true;
        const words = revealRef.current.words;
        startRevealHighlight(() => 0, Math.max(2000, words.length * 380));
      }
      finishPlaybackQueue();
      return;
    }
    const samples = mergePcm(chunks);
    const sampleRate = playbackSampleRateRef.current;
    let wordStartsMs: number[] | undefined;
    if (isReveal && revealRef.current) {
      wordStartsMs = wordStartsFromPcm(samples, sampleRate, revealRef.current.words) ?? undefined;
    }
    playbackQueueRef.current.push({ samples, sampleRate, isReveal, wordStartsMs });
    playNextAssistantAudio();
  }

  function finishPlaybackQueue() {
    // A streamed clip owns the mic restart; it ends in finishStreamedAudio.
    if (streamActiveRef.current) return;
    if (playbackSourceRef.current || playbackQueueRef.current.length) return;
    speakingRef.current = false;
    setIsSpeaking(false);
    if (revealRef.current?.mode === 'say') {
      maybeBeginReadback();
      return;
    }
    if (stageRef.current === 'live' && autoListenRef.current && !revealRef.current) {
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
    const { samples, sampleRate, isReveal, wordStartsMs } = next;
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
      const complete = () => {
        if (playbackTimerRef.current) {
          window.clearTimeout(playbackTimerRef.current);
          playbackTimerRef.current = null;
        }
        if (playbackSourceRef.current === source) playbackSourceRef.current = null;
        playNextAssistantAudio();
      };
      source.onended = complete;
      // Some browsers throttle audio callbacks in background tabs. Keep the
      // conversation moving even if onended never fires.
      playbackTimerRef.current = window.setTimeout(
        complete,
        Math.ceil((samples.length / sampleRate) * 1000) + 600,
      );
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
        "Tara's voice could not play. You can still read the question and type your answer.",
      );
      if (isReveal && revealRef.current && !revealStartedRef.current) {
        revealStartedRef.current = true;
        const words = revealRef.current.words;
        startRevealHighlight(() => 0, Math.max(2000, words.length * 380));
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
    if (silenceTimerRef.current) window.clearTimeout(silenceTimerRef.current);
    silenceTimerRef.current = null;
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

  function send(message: Record<string, unknown>) {
    if (socketRef.current?.readyState === WebSocket.OPEN) {
      socketRef.current.send(JSON.stringify(message));
    }
  }

  function submitTyped() {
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

  function sendSilence() {
    // A nudge, not an end: the mic stays open so the child can keep going.
    stopAllAudio();
    setStatus('thinking');
    send({ type: 'silence' });
  }

  function clearSilenceTimer() {
    if (silenceTimerRef.current) window.clearTimeout(silenceTimerRef.current);
    silenceTimerRef.current = null;
  }

  function startSilenceTimer() {
    // The server offers the next coaching rung after ~6 s of silence. This
    // timer is only a net for a socket that stopped sending events, so it sits
    // well beyond the server's own nudge.
    clearSilenceTimer();
    silenceTimerRef.current = window.setTimeout(() => {
      if (listeningRef.current) {
        sendSilence();
      }
    }, 20000);
  }

  function voiceNeedsSecureOrigin(): boolean {
    // localhost is a secure context, so this only fires on a LAN address or a
    // plain-http domain — the usual first VPS deploy. getUserMedia and
    // SpeechRecognition are both blocked there, and the browser's own error
    // ("not allowed", "audio-capture") sends people looking at permissions.
    return typeof window !== 'undefined' && !window.isSecureContext;
  }

  function explainInsecureOrigin(): void {
    setMicStatus('denied');
    setNotice(
      'Voice needs a secure connection. Open this page over https:// (or on localhost), or type your answer.',
    );
    setTypedOpen(true);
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
              setNotice('The mic paused while the device switched. It resumes on its own.');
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
        setMicStatus('denied');
        setNotice('Mic access was not granted. You can still type your answer.');
        setTypedOpen(true);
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
      setNotice('No microphone permission was shown. Tap the mic to try again.');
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
      context = new AudioContext({ sampleRate: 16000 });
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
    worklet.port.onmessage = (event: MessageEvent<Float32Array>) => {
      lastAudioFrameRef.current = Date.now();
      if (!captureActiveRef.current) return;
      const pcm = floatToPcm16(event.data);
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
      setMicStatus('unsupported');
      setTypedOpen(true);
      setNotice('This browser does not support live speech recognition. Type your answer instead.');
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
      startSilenceTimer();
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
        setMicStatus('denied');
        setNotice('The mic was blocked. Type your answer instead.');
        setTypedOpen(true);
        return;
      }
      // A recognizer backend can disappear mid-session (Brave has no Google
      // speech service). Retry with backoff instead of showing a dead mic.
      recognitionFailuresRef.current += 1;
      if (recognitionFailuresRef.current >= 4) {
        browserMicWantedRef.current = false;
        setMicStatus('unsupported');
        setNotice('Live speech recognition stopped in this browser. Type your answer, or reload to retry voice.');
        setTypedOpen(true);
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
        setStatus('listening');
        lastAudioFrameRef.current = Date.now();
        startCaptureWatchdog();
        startSilenceTimer();
      } else {
        // The browser recognizer owns the mic; drop the server capture flags
        // so the worklet cannot also stream this audio.
        stopCapture();
        browserMicWantedRef.current = true;
        setMicStatus('listening');
        setStatus('listening');
        startBrowserRecognition();
      }
    } catch {
      setNotice('The mic could not start. Type your answer instead.');
      setTypedOpen(true);
      setMicStatus('idle');
      setStatus('ready');
    }
  }

  function bargeIn() {
    if (revealRef.current?.mode === 'say') {
      // The answer is on screen. Tapping the mic during the model read skips
      // the rest of the clip and opens the read-along immediately.
      stopAllAudio();
      stopSpeaking();
      maybeBeginReadback();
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
  ) {
    // The mic stays open: barge-in is handled by stopping playback, not by
    // closing the capture stream.
    if (!base64) {
      speakFallback(fallbackText, isReveal);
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
          const durationMs =
            Number.isFinite(audio.duration) && audio.duration > 0
              ? audio.duration * 1000
              : Math.max(2000, revealRef.current.words.length * 380);
          startRevealHighlight(() => audio.currentTime * 1000, durationMs);
        }
      };
      audio.onended = () => {
        speakingRef.current = false;
        setIsSpeaking(false);
        if (audioUrlRef.current) URL.revokeObjectURL(audioUrlRef.current);
        audioUrlRef.current = null;
        audioRef.current = null;
        if (revealRef.current?.mode === 'say') {
          maybeBeginReadback();
          return;
        }
        if (stageRef.current === 'live' && autoListenRef.current && !revealRef.current) {
          void startListening();
        }
      };
      audio.onerror = () => {
        reportVoiceIssue(
          "Tara's voice could not play. You can still read the question and type your answer.",
        );
        stopAllAudio();
        speakFallback(fallbackText, isReveal);
      };
      void audio.play().catch(() => {
        reportVoiceIssue(
          "Your browser blocked Tara's voice. Tap the page to allow sound, or type your answer.",
        );
        stopAllAudio();
        speakFallback(fallbackText, isReveal);
      });
    } catch {
      reportVoiceIssue(
        "Tara's voice could not play. You can still read the question and type your answer.",
      );
      speakFallback(fallbackText, isReveal);
    }
  }

  function speakFallback(text: string, isReveal = false) {
    if (!isTtsSupported()) {
      reportVoiceIssue(
        "This browser cannot play Tara's voice. You can still read the question and type every answer.",
      );
    }
    if (isReveal && revealRef.current && !revealStartedRef.current) {
      revealStartedRef.current = true;
      startRevealHighlight(() => 0, Math.max(2000, text.split(/\s+/).length * 380));
    }
    speakingRef.current = true;
    setIsSpeaking(true);
    setStatus('speaking');
    speakText(
      text,
      asAnswerLanguage(language),
      1.2,
      () => {
        clearVoiceWatchdog();
        speakingRef.current = false;
        setIsSpeaking(false);
        if (revealRef.current?.mode === 'say') {
          maybeBeginReadback();
          return;
        }
        if (stageRef.current === 'live' && autoListenRef.current) void startListening();
      },
      () => {
        clearVoiceWatchdog();
        reportVoiceIssue(
          "Tara's voice could not play. You can still read the question and type your answer.",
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
        setVoiceProvider(event.voice_provider ?? 'browser');
        setSttProvider(event.stt_provider ?? 'browser');
        setStatus('ready');
        return;
      case 'question':
        clearReveal();
        if (event.question) setQuestion(event.question);
        if (event.progress) setProgress(event.progress);
        if (typeof event.index === 'number') setIndex(event.index);
        if (typeof event.total === 'number') setTotal(event.total);
        setLiveTranscript('');
        typedOpenRef.current = false;
        setTypedOpen(false);
        setDraft('');
        return;
      case 'assistant': {
        const text = event.text ?? '';
        const isReveal = Boolean(
          revealRef.current && text.trim() === revealRef.current.answer,
        );
        addConversation('assistant', text);
        if (event.streaming) {
          if (isReveal) revealClipRef.current = true;
          armVoiceWatchdog();
          speakingRef.current = true;
          setIsSpeaking(true);
          setStatus('speaking');
          return;
        }
        if (event.audio) {
          armVoiceWatchdog();
          playServerAudio(event.audio, event.mime ?? null, text, isReveal);
        } else {
          if (event.tts_error) {
            setNotice(
              `${TUTOR_NAME}'s voice is unavailable, so your browser voice is reading the question.`,
            );
          }
          armVoiceWatchdog();
          speakFallback(text, isReveal);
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
        queueAssistantAudio(event.data ?? '', event.sampleRate ?? 24000);
        return;
      case 'assistant.end':
        finishAssistantAudio();
        return;
      case 'answer.reveal.end':
        if (revealRef.current?.mode === 'say') {
          maybeBeginReadback();
          return;
        }
        beginRevealExit();
        return;
      case 'answer.reveal': {
        const answer = (event.answer ?? '').trim();
        const words = answer.split(/\s+/).filter(Boolean);
        if (revealExitTimerRef.current) {
          window.clearTimeout(revealExitTimerRef.current);
          revealExitTimerRef.current = null;
        }
        clearRevealTimer();
        revealStartedRef.current = false;
        revealFocusRef.current = false;
        revealClipRef.current = false;
        const next: AnswerRevealState = {
          questionId: event.question_id ?? question?.id ?? '',
          answer,
          points: event.points ?? [],
          words,
          activeWord: -1,
          mode: event.mode === 'say' ? 'say' : 'show',
          phase: 'read',
          heard: '',
          done: false,
        };
        revealRef.current = next;
        setReveal(next);
        setReadbackTyped(false);
        setLiveTranscript('');
        setStatus('speaking');
        return;
      }
      case 'assistant.stop':
        stopAllAudio();
        if (revealRef.current?.mode === 'say') {
          maybeBeginReadback();
          return;
        }
        if (revealRef.current) beginRevealExit();
        return;
      case 'readback.result': {
        const current = revealRef.current;
        if (!current || current.mode !== 'say') return;
        if (current.phase === 'read') {
          // The child started reading while Tara was still finishing. Keep the
          // words; the read-along begins the moment the clip ends.
          const next = { ...current, heard: event.text ?? current.heard };
          revealRef.current = next;
          setReveal(next);
          return;
        }
        updateReadbackHeard(event.text ?? current.heard);
        scheduleReadbackFinish(600);
        return;
      }
      case 'transcript.partial':
        if (revealRef.current?.mode === 'say') {
          clearSilenceTimer();
          updateReadbackHeard(event.text ?? '');
          return;
        }
        // Speech is arriving, so this turn is not stalling.
        clearSilenceTimer();
        setLiveTranscript(event.text ?? '');
        return;
      case 'transcript.final':
        if (event.text) addConversation('student', event.text);
        setLiveTranscript('');
        setStatus('thinking');
        return;
      case 'progress':
        if (event.progress) setProgress(event.progress);
        if (typeof event.index === 'number') setIndex(event.index);
        if (typeof event.total === 'number') setTotal(event.total);
        return;
      case 'thinking':
        setStatus('thinking');
        return;
      case 'speech.start':
        // The child is talking. Never let the silence nudge cut in mid-answer.
        clearSilenceTimer();
        stopAllAudio();
        if (revealRef.current?.mode === 'say') {
          clearReadbackFinishTimer();
          maybeBeginReadback();
        }
        return;
      case 'speech.end':
      case 'speech.stop':
        // A pause, not necessarily the end. Start the nudge countdown again.
        if (revealRef.current?.mode === 'say') {
          if (revealRef.current.phase === 'say') scheduleReadbackFinish();
          else maybeBeginReadback();
          return;
        }
        if (listeningRef.current) startSilenceTimer();
        stopAllAudio();
        return;
      case 'trap':
        setNotice('Let’s fix one answer. Read the correction and try again.');
        return;
      case 'summary':
        clearReveal();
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
        if (event.session_id) {
          window.setTimeout(() => navigate(`/report/session/${event.session_id}`, { replace: true }), 700);
        }
        return;
      case 'provider.error':
        setNotice(
          event.message ??
            'The speech provider had trouble. You can type your answer, or use the browser mic.',
        );
        reportVoiceIssue(
          event.message ??
            'The speech provider had trouble. You can type your answer, or use the browser mic.',
        );
        if (event.fatal) {
          sttProviderRef.current = 'browser';
          setSttProvider('browser');
          setVoiceProvider('browser');
          setTypedOpen(true);
        }
        return;
      case 'error':
      case 'provider_error':
        setNotice(event.message ?? 'Something went wrong. Type your answer or try again.');
        reportVoiceIssue(event.message ?? 'The voice connection failed. Type your answer or reload.');
        return;
      default:
        return;
    }
  }

  function connect(sessionId: string, provider: 'sarvam' | 'deepgram' | 'browser' = 'sarvam') {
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
    const socket = new WebSocket(recitationSocketUrl(sessionId, provider));
    socketRef.current = socket;
    socket.onopen = () => {
      setStatus('ready');
      setNotice('');
      // Duplex from the first frame: the child can interrupt the greeting or
      // the question, and every second of mic audio is recorded.
      void startListening(true);
    };
    socket.onmessage = (message) => {
      try {
        handleEvent(JSON.parse(message.data as string) as RecitationEvent);
      } catch {
        // Ignore malformed frames rather than breaking the session.
      }
    };
    socket.onerror = () => {
      setNotice('The voice connection had trouble. You can still type your answers.');
      reportVoiceIssue('The voice connection had trouble. You can still type your answers.');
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
        setNotice('The voice connection closed. Reload to start a new voice session.');
        reportVoiceIssue('The voice connection closed. Reload to start a new voice session.');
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
    void ensureMicrophone();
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
      connect(created.session_id, created.stt_provider);
    } catch (err) {
      setStage('setup');
      setLoadError(err instanceof Error ? err.message : 'Could not start the session.');
    }
  }

  function requestEnd() {
    stopAllAudio();
    stopRecognition();
    stopCapture();
    setEndOpen(false);
    setStage('ended');
    send({ type: 'end' });
    if (socketRef.current?.readyState !== WebSocket.OPEN && session) {
      void endSessionRequest(session.session_id)
        .catch(() => undefined)
        .finally(() => navigate(`/report/session/${session.session_id}`, { replace: true }));
    }
  }

  if (loadError) {
    return (
      <section className="page narrow-page centered-empty">
        <span className="empty-illustration" aria-hidden="true">
          <Sprout size={38} />
        </span>
        <h1>That chapter is not ready</h1>
        <p className="muted">{loadError}</p>
        <Link to="/" className="button button-primary">
          Back home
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
            <ArrowLeft size={17} /> Back home
          </Link>
          <ChapterModes chapterId={detail.chapter.id} active="practice" />
        </div>
        <section className="recite-setup-hero">
          <div>
            <p className="eyebrow">
              {detail.assignment ? "Assigned by Meera ma'am" : 'Practice chapter'}
            </p>
            <h1>
              Let&apos;s practise <span className="highlighter">{detail.chapter.title}.</span>
            </h1>
            <p className="page-lead">{detail.chapter.summary}</p>
            <div className="meta-row">
              <span>
                <Headphones size={15} /> {detail.chapter.question_count} questions
              </span>
              <span>
                <Mic size={15} /> Voice-first
              </span>
              <span>
                <ShieldCheck size={15} /> No timer
              </span>
            </div>
          </div>
        </section>

        <section className="recite-start-card">
          <div>
            <h2>{detail.chapter.question_count} questions, one conversation.</h2>
            <p className="muted">
              {TUTOR_NAME} will ask one question at a time, listen, and help you finish the answer.
              You can talk over him at any point, or type instead.
            </p>
          </div>
          <button type="button" className="button button-primary button-large" onClick={() => void startSession()}>
            <Mic size={20} /> Start practice <ArrowRight size={18} />
          </button>
          <p className="tiny-print">
            {session ? 'Continuing your open session.' : 'Your browser may ask for microphone permission.'}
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
  const prompt =
    progress?.stage === 'followup' && question?.follow_up
      ? question.follow_up
      : localizedPrompt(question, language) ||
        localizedPrompt(detail.questions[0], language);

  return (
    <div className="recite-live-page">
      <header className="exam-topbar recite-topbar">
        <Link to="/" className="exam-brand" aria-label="MySenpai home">
          <span className="mini-brand-mark" aria-hidden="true">
            <Sprout size={18} />
          </span>
          <span>
            <strong>MySenpai</strong>
            <small>practice with you</small>
          </span>
        </Link>
        <div className="exam-title">
          <span>{detail.chapter.class_level} · {detail.subject.name}</span>
          <strong>{detail.chapter.title}</strong>
        </div>
        <div className="exam-top-actions">
          <span className="soft-note">
            <Headphones size={14} /> {languageLabel(language)}
          </span>
          <button type="button" className="button button-quiet button-small" onClick={() => setEndOpen(true)}>
            <Square size={15} /> End session
          </button>
        </div>
      </header>

      {voiceNotice && (
        <div className="voice-notice" role="alert">
          <AlertTriangle size={17} aria-hidden="true" />
          <span>{voiceNotice}</span>
          <button
            type="button"
            className="voice-notice-action"
            onClick={() => void retryVoice()}
          >
            Try sound again
          </button>
          <button
            type="button"
            className="voice-notice-close"
            onClick={() => setVoiceNotice('')}
            aria-label="Dismiss voice message"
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
          aria-label={`Question ${currentNumber} of ${total || detail.chapter.question_count}`}
        >
          <span style={{ width: `${progressPercent}%` }} />
        </div>
        <div className="exam-progress-meta">
          <strong>Question {currentNumber} of {total || detail.chapter.question_count}</strong>
          <div className="progress-dots" aria-hidden="true">
            {Array.from({ length: total || detail.chapter.question_count }, (_, dot) => (
              <span key={dot} className={`progress-dot ${dot < index ? 'is-done' : ''} ${dot === index ? 'is-current' : ''}`}>
                {dot < index ? <Check size={11} /> : dot + 1}
              </span>
            ))}
          </div>
        </div>
      </div>

      <div className="recite-layout">
        <main className="recite-main">
          <article className={`exam-question-card recite-question-card ${isSpeaking ? 'tara-is-speaking' : ''} ${reveal ? 'is-revealing' : ''}`}>
            <div className="question-speaker">
              <TaraAvatar size="medium" speaking={isSpeaking} />
              <div>
                <span className="speaker-name">{TUTOR_NAME}</span>
                <span className="speaker-status">
                  {status === 'speaking'
                    ? 'Speaking'
                    : status === 'listening'
                      ? 'Listening'
                      : status === 'thinking'
                        ? 'Thinking'
                        : 'Ready'}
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
                      ? 'Finish'
                      : 'Next question'
                  }
                  sectionRef={revealSectionRef}
                  onHeard={updateReadbackHeard}
                  onSubmit={submitReadback}
                  onRetry={retryReadback}
                  onToggleTyping={() => setReadbackTyped((open) => !open)}
                />
              ) : (
                <AnswerReveal
                  answer={reveal.answer}
                  points={reveal.points}
                  activeWord={reveal.activeWord}
                  exiting={reveal.exiting}
                  sectionRef={revealSectionRef}
                />
              )
            ) : (
              <div className="question-copy">
                <h1 className="exam-question-text">{prompt}</h1>
                {isSpeaking && (
                  <p className="speaking-hint">
                    Start speaking any time and I will stop.
                  </p>
                )}
              </div>
            )}

            <div className="recite-voice-zone">
              <button
                ref={micRef}
                type="button"
                className={`mic-orb ${micStatus === 'listening' ? 'is-listening' : ''}`}
                onClick={bargeIn}
                tabIndex={reveal ? -1 : 0}
                aria-label={
                  isSpeaking
                    ? 'Interrupt and speak'
                    : micStatus === 'listening'
                      ? 'Listening'
                      : 'Start speaking'
                }
              >
                <span className="mic-ring ring-one" aria-hidden="true" />
                <span className="mic-ring ring-two" aria-hidden="true" />
                <Mic size={34} />
              </button>
              {!reveal && (
                <div className="voice-copy">
                  <strong>
                    {micStatus === 'requesting'
                      ? 'Opening the mic…'
                      : micStatus === 'listening'
                        ? 'Listening — speak naturally'
                        : isSpeaking
                          ? 'Speaking — talk over me any time'
                          : 'Tap to answer'}
                  </strong>
                  <p>
                    {micStatus === 'listening'
                      ? 'Pause when you finish. The question stays open until you do.'
                      : 'You can also type below if the mic is not available.'}
                  </p>
                  {liveTranscript && (
                    <div className="live-transcript" aria-live="polite">
                      <span className="live-dot" />
                      {liveTranscript}
                    </div>
                  )}
                  {status === 'thinking' && (
                    <span className="recite-thinking">
                      <Loader2 size={15} className="spin" /> Let me think with you…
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
                    <label htmlFor="recite-typed">Type your answer instead</label>
                    <textarea
                      id="recite-typed"
                      value={draft}
                      onChange={(event) => setDraft(event.target.value)}
                      placeholder="Say what you remember, in your own words…"
                      rows={4}
                    />
                    <div className="typing-actions">
                      <span className="soft-note">
                        <ShieldCheck size={14} /> The answer matters, not spelling or accent.
                      </span>
                      <button type="button" className="button button-primary" onClick={submitTyped}>
                        <Send size={16} /> Send answer
                      </button>
                    </div>
                  </div>
                )}

                <div className="exam-controls recite-controls">
                  {!typedOpen ? (
                    <button type="button" className="button button-secondary" onClick={() => setTypedOpen(true)}>
                      <Mic size={17} /> Type instead
                    </button>
                  ) : (
                    <button type="button" className="button button-ghost" onClick={() => setTypedOpen(false)}>
                      Hide typing
                    </button>
                  )}
                </div>
                <p className="auto-listen-note">
                  <ShieldCheck size={14} />
                  {micStatus === 'unsupported'
                    ? 'This browser does not support live speech recognition. Typing is always available.'
                    : `${TUTOR_NAME} never talks over you. Start speaking at any time and he will stop.`}
                </p>
              </>
            )}
          </article>

          <section className="recite-conversation" aria-label="Conversation">
            <div className="recite-conversation-head">
              <span className="soft-note">{conversation.length ? 'Saved to this session' : 'Your first question is waiting'}</span>
            </div>
            <div
              className="recite-conversation-body"
              ref={transcriptRef}
              role="log"
              aria-live="polite"
              aria-relevant="additions text"
              aria-label="Conversation so far"
              tabIndex={0}
            >
              {conversation.length === 0 ? (
                <p className="muted">{TUTOR_NAME}&apos;s greeting and your answers will appear here.</p>
              ) : (
                conversation.map((turn, turnIndex) => (
                  <div key={`${turn.role}-${turnIndex}`} className={`recite-turn ${turn.role === 'student' ? 'is-student' : 'is-tutor'}`}>
                    <span>{turn.role === 'student' ? user?.name ?? 'You' : TUTOR_NAME}</span>
                    <p>{turn.text}</p>
                  </div>
                ))
              )}
            </div>
          </section>
        </main>

        <aside className="recite-side">
          <section className="recite-side-card personal-card">
            <p className="eyebrow">Your tutor</p>
            <div className="recite-tutor-row">
              <TaraAvatar size="small" speaking={isSpeaking} />
              <div>
                <strong>{TUTOR_NAME}</strong>
                <p className="muted">Patient, curious, and on your side.</p>
              </div>
            </div>
            <p className="muted">
              {sttProvider === 'deepgram'
                ? 'Deepgram is listening. Sarvam is speaking.'
                : sttProvider === 'sarvam'
                  ? 'Sarvam is listening and speaking.'
                  : voiceProvider === 'sarvam'
                    ? 'Sarvam voice is connected.'
                    : 'Browser voice is active for this session.'}
            </p>
          </section>

          <section className="safe-card">
            <span className="safe-icon">
              <ShieldCheck size={21} />
            </span>
            <div>
              <h3>No exam voice here</h3>
              <p>You can stop, pause, or say “I don’t know” without losing the session.</p>
            </div>
          </section>
        </aside>
      </div>

      <Modal open={endOpen} onClose={() => setEndOpen(false)} title="End this practice?">
        <p className="muted">
          We will save the answers you gave and show you a short summary. You can continue the
          chapter another time.
        </p>
        <div className="modal-actions">
          <button type="button" className="button button-secondary" onClick={() => setEndOpen(false)}>
            Keep going
          </button>
          <button type="button" className="button button-primary" onClick={requestEnd}>
            End and see my summary
          </button>
        </div>
      </Modal>

      {summary && (
        <div className="recite-summary-toast" role="status">
          <CheckCircle2 size={18} /> Saved. Opening your summary…
        </div>
      )}
    </div>
  );
}
