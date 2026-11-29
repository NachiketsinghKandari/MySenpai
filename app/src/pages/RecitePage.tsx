import { useEffect, useRef, useState } from 'react';
import {
  ArrowLeft,
  ArrowRight,
  Check,
  CheckCircle2,
  CircleHelp,
  Headphones,
  Lightbulb,
  Loader2,
  Mic,
  Send,
  ShieldCheck,
  Sparkles,
  Square,
  Volume2,
  X,
} from 'lucide-react';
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
  speakText,
  stopSpeaking,
  type SpeechRecognitionLike,
} from '../lib/speech';
import type { AnswerLanguage } from '../types';

type ReciteStage = 'setup' | 'live' | 'ended';
type VoiceStatus = 'connecting' | 'ready' | 'speaking' | 'listening' | 'thinking' | 'error';
type LanguageChoice = 'en' | 'hi' | 'hinglish';

interface RecitationEvent {
  type: string;
  text?: string;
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
}

const LANGUAGES: Array<{ value: LanguageChoice; label: string; helper: string; native: string }> = [
  { value: 'en', label: 'English', helper: 'Question and answer in English', native: 'A' },
  { value: 'hi', label: 'हिन्दी', helper: 'सवाल और जवाब हिन्दी में', native: 'अ' },
  { value: 'hinglish', label: 'Hinglish', helper: 'Sawal aur jawab Hinglish mein', native: 'H' },
];

function languageLabel(language: LanguageChoice): string {
  return LANGUAGES.find((item) => item.value === language)?.label ?? 'English';
}

function localizedHint(question: ApiQuestion | null | undefined, language: LanguageChoice): string {
  if (!question) return '';
  if (language === 'hi') return question.hint_hi ?? question.hint;
  if (language === 'hinglish') return question.hint_hinglish ?? question.hint;
  return question.hint;
}

function asAnswerLanguage(language: LanguageChoice): AnswerLanguage {
  return language;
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

export function RecitePage({ chapterId }: { chapterId: string }) {
  const { user } = useAuth();
  const { query } = useLocation();
  const [detail, setDetail] = useState<ApiChapterDetail | null>(null);
  const [loadError, setLoadError] = useState('');
  const [stage, setStage] = useState<ReciteStage>('setup');
  const [language, setLanguage] = useState<LanguageChoice>('en');
  const [session, setSession] = useState<ApiSessionCreated | null>(null);
  const [question, setQuestion] = useState<ApiQuestion | null>(null);
  const [progress, setProgress] = useState<ApiProgress | null>(null);
  const [index, setIndex] = useState(0);
  const [total, setTotal] = useState(0);
  const [status, setStatus] = useState<VoiceStatus>('ready');
  const [notice, setNotice] = useState('');
  const [assistantText, setAssistantText] = useState('');
  const [liveTranscript, setLiveTranscript] = useState('');
  const [conversation, setConversation] = useState<Array<{ role: 'assistant' | 'student'; text: string }>>([]);
  const [typedOpen, setTypedOpen] = useState(false);
  const [draft, setDraft] = useState('');
  const [hintOpen, setHintOpen] = useState(false);
  const [micStatus, setMicStatus] = useState<'idle' | 'requesting' | 'listening' | 'denied' | 'unsupported'>('idle');
  const [endOpen, setEndOpen] = useState(false);
  const [isSpeaking, setIsSpeaking] = useState(false);
  const [summary, setSummary] = useState<RecitationSummary | null>(null);
  const [voiceProvider, setVoiceProvider] = useState<'sarvam' | 'browser'>('browser');
  const [sttProvider, setSttProvider] = useState<'sarvam' | 'deepgram' | 'browser'>('browser');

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
  const playbackQueueRef = useRef<{ samples: Int16Array; sampleRate: number }[]>([]);
  const playbackTimerRef = useRef<number | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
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
  const hintHandledRef = useRef(false);
  const hintFallbackTimerRef = useRef<number | null>(null);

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
        if (result.assignment) setLanguage('en');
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
    if (hintFallbackTimerRef.current) window.clearTimeout(hintFallbackTimerRef.current);
    hintFallbackTimerRef.current = null;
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
    setConversation((previous) => [...previous.slice(-7), { role, text: text.trim() }]);
  }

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
    playbackChunksRef.current = [];
    playbackQueueRef.current = [];
    stopSpeaking();
    speakingRef.current = false;
    setIsSpeaking(false);
  }

  function primePlayback() {
    try {
      const context = playbackContextRef.current ?? new AudioContext({ sampleRate: 24000 });
      playbackContextRef.current = context;
      void context.resume().catch(() => undefined);
    } catch {
      // Audio will fall back to a fresh context when the first chunk arrives.
    }
  }

  function queueAssistantAudio(encoded: string, sampleRate = 24000) {
    if (!encoded) return;
    try {
      playbackChunksRef.current.push(base64ToPcm16(encoded));
      playbackSampleRateRef.current = sampleRate || 24000;
      speakingRef.current = true;
      setIsSpeaking(true);
      setStatus('speaking');
    } catch {
      // Ignore a malformed frame; the next one can still play.
    }
  }

  function finishAssistantAudio() {
    const chunks = playbackChunksRef.current;
    playbackChunksRef.current = [];
    if (!chunks.length) {
      finishPlaybackQueue();
      return;
    }
    playbackQueueRef.current.push({
      samples: mergePcm(chunks),
      sampleRate: playbackSampleRateRef.current,
    });
    playNextAssistantAudio();
  }

  function finishPlaybackQueue() {
    if (playbackSourceRef.current || playbackQueueRef.current.length) return;
    speakingRef.current = false;
    setIsSpeaking(false);
    if (stageRef.current === 'live' && autoListenRef.current) void startListening();
  }

  function playNextAssistantAudio() {
    // One source at a time: a queued sentence waits for the current one.
    if (playbackSourceRef.current) return;
    const next = playbackQueueRef.current.shift();
    if (!next) {
      finishPlaybackQueue();
      return;
    }
    const { samples, sampleRate } = next;
    try {
      const context =
        playbackContextRef.current ??
        new AudioContext({ sampleRate });
      playbackContextRef.current = context;
      void context.resume().catch(() => undefined);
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
    } catch {
      playbackSourceRef.current = null;
      playNextAssistantAudio();
    }
  }

  function stopRecognition() {
    if (recognitionRef.current) {
      try {
        recognitionRef.current.abort();
      } catch {
        // The recognizer may already be stopped.
      }
      recognitionRef.current = null;
    }
  }

  function stopCapture() {
    captureActiveRef.current = false;
    pcmBuffersRef.current = [];
    pcmSamplesRef.current = 0;
    listeningRef.current = false;
    setMicStatus((current) => (current === 'denied' || current === 'unsupported' ? current : 'idle'));
    if (silenceTimerRef.current) window.clearTimeout(silenceTimerRef.current);
    silenceTimerRef.current = null;
  }

  function finishListening() {
    stopRecognition();
    stopCapture();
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
    stopAllAudio();
    stopRecognition();
    stopCapture();
    setStatus('thinking');
    send({ type: 'silence' });
  }

  function clearHintFallback() {
    if (hintFallbackTimerRef.current) {
      window.clearTimeout(hintFallbackTimerRef.current);
      hintFallbackTimerRef.current = null;
    }
  }

  function playHint() {
    const hint = localizedHint(question ?? detail?.questions[0] ?? null, language);
    if (!hint) return;
    stopAllAudio();
    stopRecognition();
    stopCapture();
    setHintOpen(true);
    setStatus('ready');
    hintHandledRef.current = false;
    clearHintFallback();
    if (socketRef.current?.readyState === WebSocket.OPEN) {
      send({ type: 'hint' });
      // The server answers with the tutor's own voice. If the socket is quiet
      // (older server, provider failure), fall back to the browser voice so
      // the hint is never only text.
      hintFallbackTimerRef.current = window.setTimeout(() => {
        if (!hintHandledRef.current) speakFallback(hint);
      }, 1800);
    } else {
      speakFallback(hint);
    }
  }

  function toggleHint() {
    if (hintOpen) {
      setHintOpen(false);
      stopAllAudio();
      if (speakingRef.current) send({ type: 'interrupt' });
      clearHintFallback();
      return;
    }
    playHint();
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

  async function ensureMicrophone(): Promise<boolean> {
    if (streamRef.current) return true;
    try {
      setMicStatus('requesting');
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          channelCount: 1,
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true,
        },
      });
      streamRef.current = stream;
      return true;
    } catch {
      setMicStatus('denied');
      setNotice('Mic access was not granted. You can still type your answer.');
      setTypedOpen(true);
      return false;
    }
  }

  async function ensurePcmCapture(): Promise<void> {
    if (workletRef.current) return;
    if (!(await ensureMicrophone())) return;
    const context = new AudioContext({ sampleRate: 16000 });
    await context.audioWorklet.addModule('/pcm-worklet.js');
    const source = context.createMediaStreamSource(streamRef.current as MediaStream);
    const worklet = new AudioWorkletNode(context, 'mysenpai-pcm');
    const gain = context.createGain();
    gain.gain.value = 0;
    source.connect(worklet);
    worklet.connect(gain);
    gain.connect(context.destination);
    worklet.port.onmessage = (event: MessageEvent<Float32Array>) => {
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
    await context.resume();
  }

  function startBrowserRecognition() {
    const recognition = createRecognizer(asAnswerLanguage(language));
    if (!recognition) {
      setMicStatus('unsupported');
      setTypedOpen(true);
      setNotice('This browser does not support live speech recognition. Type your answer instead.');
      return;
    }
    recognitionRef.current = recognition;
    finalSentRef.current = false;
    recognition.onstart = () => {
      setMicStatus('listening');
      setStatus('listening');
      listeningRef.current = true;
      startSilenceTimer();
    };
    recognition.onresult = (event) => {
      let interim = '';
      for (let i = event.resultIndex; i < event.results.length; i += 1) {
        const result = event.results[i];
        const transcript = result[0]?.transcript ?? '';
        if (result.isFinal) {
          if (finalSentRef.current) continue;
          finalSentRef.current = true;
          setLiveTranscript('');
          finishListening();
          send({ type: 'transcript', text: transcript, final: true, source: 'browser' });
        } else {
          interim += transcript;
          if (speakingRef.current) {
            stopAllAudio();
          }
        }
      }
      setLiveTranscript(interim);
    };
    recognition.onerror = (event) => {
      const code = event.error;
      if (code === 'no-speech' || code === 'aborted') return;
      if (code === 'not-allowed' || code === 'service-not-allowed') {
        setMicStatus('denied');
        setNotice('The mic was blocked. Type your answer instead.');
        setTypedOpen(true);
      } else {
        setNotice('The mic had trouble. Tap to try again, or type your answer.');
      }
      stopCapture();
    };
    recognition.onend = () => {
      if (!finalSentRef.current && listeningRef.current) {
        listeningRef.current = false;
        setMicStatus('idle');
      }
    };
    try {
      recognition.start();
    } catch {
      setNotice('The mic is already starting. Give it a moment.');
    }
  }

  async function startListening(force = false) {
    if (stageRef.current !== 'live' || summary) return;
    if (!force && (typedOpenRef.current || endOpenRef.current)) {
      setStatus('ready');
      return;
    }
    stopAllAudio();
    setNotice('');
    if (force) setTypedOpen(false);
    try {
      if (sttProvider === 'sarvam' || sttProvider === 'deepgram') {
        const ready = await ensureMicrophone();
        if (!ready) {
          setStatus('ready');
          return;
        }
        await ensurePcmCapture();
        captureActiveRef.current = true;
        listeningRef.current = true;
        setMicStatus('listening');
        setStatus('listening');
        startSilenceTimer();
      } else {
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
    if (isSpeaking) {
      stopAllAudio();
      send({ type: 'interrupt' });
      void startListening(true);
      return;
    }
    if (micStatus === 'listening') {
      finishListening();
      return;
    }
    void startListening(true);
  }

  function playServerAudio(base64: string, mime: string | null, fallbackText: string) {
    // Never keep capturing while the tutor is speaking. The child can interrupt
    // with the big mic, which stops playback and opens the microphone again.
    stopRecognition();
    stopCapture();
    if (!base64) {
      speakFallback(fallbackText);
      return;
    }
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
      audio.onended = () => {
        speakingRef.current = false;
        setIsSpeaking(false);
        if (audioUrlRef.current) URL.revokeObjectURL(audioUrlRef.current);
        audioUrlRef.current = null;
        audioRef.current = null;
        if (stageRef.current === 'live' && autoListenRef.current) void startListening();
      };
      audio.onerror = () => {
        stopAllAudio();
        speakFallback(fallbackText);
      };
      void audio.play().catch(() => {
        stopAllAudio();
        speakFallback(fallbackText);
      });
    } catch {
      speakFallback(fallbackText);
    }
  }

  function speakFallback(text: string) {
    stopRecognition();
    stopCapture();
    speakingRef.current = true;
    setIsSpeaking(true);
    setStatus('speaking');
    speakText(text, asAnswerLanguage(language), 1.2, () => {
      speakingRef.current = false;
      setIsSpeaking(false);
      if (stageRef.current === 'live' && autoListenRef.current) void startListening();
    });
  }

  function handleEvent(event: RecitationEvent) {
    if (event.type === 'assistant' || event.type === 'assistant.start' || event.type === 'assistant.end') {
      if (hintFallbackTimerRef.current) {
        hintHandledRef.current = true;
        clearHintFallback();
      }
    }
    switch (event.type) {
      case 'ready':
        setVoiceProvider(event.voice_provider ?? 'browser');
        setSttProvider(event.stt_provider ?? 'browser');
        setStatus('ready');
        return;
      case 'question':
        if (event.question) setQuestion(event.question);
        if (event.progress) setProgress(event.progress);
        if (typeof event.index === 'number') setIndex(event.index);
        if (typeof event.total === 'number') setTotal(event.total);
        setHintOpen(false);
        setLiveTranscript('');
        setTypedOpen(false);
        setDraft('');
        return;
      case 'assistant': {
        const text = event.text ?? '';
        setAssistantText(text);
        addConversation('assistant', text);
        if (event.streaming) {
          stopRecognition();
          stopCapture();
          speakingRef.current = true;
          setIsSpeaking(true);
          setStatus('speaking');
          return;
        }
        if (event.audio) {
          playServerAudio(event.audio, event.mime ?? null, text);
        } else {
          if (event.tts_error) {
            setNotice(
              `${TUTOR_NAME}'s voice is unavailable, so your browser voice is reading the question.`,
            );
          }
          speakFallback(text);
        }
        return;
      }
      case 'assistant.start':
        stopRecognition();
        stopCapture();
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
      case 'assistant.stop':
        stopAllAudio();
        return;
      case 'transcript.partial':
        // Speech is arriving, so this turn is not stalling.
        clearSilenceTimer();
        setLiveTranscript(event.text ?? '');
        if (speakingRef.current) stopAllAudio();
        return;
      case 'transcript.final':
        if (event.text) addConversation('student', event.text);
        setLiveTranscript('');
        setStatus('thinking');
        stopCapture();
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
        return;
      case 'speech.end':
      case 'speech.stop':
        // A pause, not necessarily the end. Start the nudge countdown again.
        if (listeningRef.current) startSilenceTimer();
        stopAllAudio();
        return;
      case 'trap':
        setNotice('Let’s fix one answer. Read the correction and try again.');
        return;
      case 'summary':
        if (event.summary) setSummary(event.summary);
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
        if (event.fatal) {
          setSttProvider('browser');
          setVoiceProvider('browser');
          setTypedOpen(true);
        }
        return;
      case 'error':
      case 'provider_error':
        setNotice(event.message ?? 'Something went wrong. Type your answer or try again.');
        return;
      default:
        return;
    }
  }

  function connect(sessionId: string, provider: 'sarvam' | 'deepgram' | 'browser' = 'sarvam') {
    const socket = new WebSocket(recitationSocketUrl(sessionId, provider));
    socketRef.current = socket;
    socket.onopen = () => {
      setStatus('ready');
      setNotice('');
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
      setTypedOpen(true);
    };
    socket.onclose = () => {
      if (stageRef.current === 'live') {
        setStatus('error');
      }
    };
  }

  async function startSession() {
    if (!detail) return;
    primePlayback();
    setStage('live');
    setStatus('connecting');
    setNotice('');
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
        <span className="empty-illustration">🌱</span>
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
        <Link to="/" className="back-link">
          <ArrowLeft size={17} /> Back home
        </Link>
        <section className="recite-setup-hero">
          <div>
            <p className="eyebrow">
              <Sparkles size={15} /> {detail.assignment ? "Assigned by Meera ma'am" : 'Practice chapter'}
            </p>
            <h1>
              Let&apos;s recite <span className="highlighter">{detail.chapter.title}.</span>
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
          <div className="recite-setup-art" aria-hidden="true">
            <span className="chapter-emoji">{detail.chapter.emoji}</span>
            <span className="recite-orbit" />
            <span className="recite-spark">✦</span>
          </div>
        </section>

        <section className="recite-language-card">
          <div>
            <p className="eyebrow">How should we talk?</p>
            <h2>Choose your language</h2>
            <p className="muted">The question and feedback change language. You can still answer in another language.</p>
          </div>
          <div className="recite-language-grid">
            {LANGUAGES.map((option) => (
              <button
                key={option.value}
                type="button"
                className={`language-option ${language === option.value ? 'is-selected' : ''}`}
                onClick={() => setLanguage(option.value)}
                aria-pressed={language === option.value}
              >
                <span className={`language-letter tone-${option.value === 'en' ? 'teal' : option.value === 'hi' ? 'amber' : 'coral'}`}>
                  {option.native}
                </span>
                <span className="language-copy">
                  <strong>{option.label}</strong>
                  <small>{option.helper}</small>
                </span>
                {language === option.value && <Check size={18} className="choice-check" />}
              </button>
            ))}
          </div>
        </section>

        <section className="recite-start-card">
          <div>
            <p className="eyebrow">Ready when you are</p>
            <h2>{detail.chapter.question_count} questions, one conversation.</h2>
            <p className="muted">
              {TUTOR_NAME} will ask one question at a time, listen, and help you complete the answer. If
              you are stuck, you can ask for a hint or type instead.
            </p>
          </div>
          <button type="button" className="button button-primary button-large" onClick={() => void startSession()}>
            <Mic size={20} /> Start reciting <ArrowRight size={18} />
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
  const prompt = question?.prompt ?? detail.questions[0]?.prompt ?? '';
  const hint = localizedHint(question ?? detail.questions[0], language);
  const landed = progress?.landed ?? [];
  const missing = progress?.missing ?? [];

  return (
    <div className="recite-live-page">
      <header className="exam-topbar recite-topbar">
        <Link to="/" className="exam-brand" aria-label="MySenpai home">
          <span className="mini-brand-mark">🌿</span>
          <span>
            <strong>MySenpai</strong>
            <small>recitation with you</small>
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
          <span className="exam-answered-count">{landed.length} points landed</span>
        </div>
      </div>

      <div className="recite-layout">
        <main className="recite-main" aria-live="polite">
          <article className={`exam-question-card recite-question-card ${isSpeaking ? 'tara-is-speaking' : ''}`}>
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

            <div className="question-copy">
              <p className="eyebrow">Say it in your own words</p>
              <h1 className="exam-question-text">{prompt}</h1>
              {isSpeaking && (
                <p className="speaking-hint">
                  Tap the mic to interrupt, or let me finish. There is no rush.
                </p>
              )}
            </div>

            {hintOpen && (
              <div className={`hint-callout is-spoken ${isSpeaking ? 'is-speaking' : ''}`}>
                <Lightbulb size={20} />
                <div>
                  <strong>{isSpeaking ? `${TUTOR_NAME} is saying it…` : 'A small nudge'}</strong>
                  <p className="hint-listen">
                    {isSpeaking ? 'Listen once. You do not need to read.' : 'Listen once, then say it your way.'}
                  </p>
                  <details className="hint-words">
                    <summary>Show the words</summary>
                    <p>{hint}</p>
                  </details>
                  <button type="button" className="text-button" onClick={playHint}>
                    <Volume2 size={14} /> Play again
                  </button>
                </div>
                <button type="button" className="icon-button" onClick={toggleHint} aria-label="Hide hint">
                  <X size={17} />
                </button>
              </div>
            )}

            <div className="recite-voice-zone">
              <button
                type="button"
                className={`mic-orb ${micStatus === 'listening' ? 'is-listening' : ''}`}
                onClick={bargeIn}
                aria-label={
                  micStatus === 'listening'
                    ? 'Finish my answer'
                    : isSpeaking
                      ? 'Interrupt and speak'
                      : 'Start speaking'
                }
              >
                <span className="mic-ring ring-one" aria-hidden="true" />
                <span className="mic-ring ring-two" aria-hidden="true" />
                {micStatus === 'listening' ? <Square size={30} /> : <Mic size={36} />}
              </button>
              <div className="voice-copy">
                <strong>
                  {micStatus === 'requesting'
                    ? 'Opening the mic…'
                    : micStatus === 'listening'
                      ? 'Listening — speak naturally'
                      : isSpeaking
                        ? 'Tap to interrupt'
                        : 'Tap to answer'}
                </strong>
                <p>
                  {micStatus === 'listening'
                    ? `Tap the mic again when you are done. ${TUTOR_NAME} will respond.`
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
            </div>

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
              <button
                type="button"
                className={`button button-hint ${hintOpen ? 'is-on' : ''}`}
                onClick={toggleHint}
              >
                <Lightbulb size={17} /> {hintOpen ? 'Hide hint' : 'Give me a hint'}
              </button>
              <button type="button" className="button button-ghost" onClick={sendSilence}>
                <CircleHelp size={17} /> I&apos;m stuck
              </button>
            </div>
            <p className="auto-listen-note">
              <ShieldCheck size={14} />
              {micStatus === 'unsupported'
                ? 'This browser does not support live speech recognition. Typing is always available.'
                : `${TUTOR_NAME} never talks over you. Tap the mic to interrupt at any time.`}
            </p>
          </article>

          <section className="recite-conversation" aria-label="Conversation">
            <div className="recite-conversation-head">
              <p className="eyebrow">The conversation so far</p>
              <span className="soft-note">{conversation.length ? 'Saved to this session' : 'Your first question is waiting'}</span>
            </div>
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
          </section>
        </main>

        <aside className="recite-side">
          <section className="recite-side-card">
            <p className="eyebrow">What is landing</p>
            <h2>{landed.length ? `${landed.length} point${landed.length === 1 ? '' : 's'} landed` : 'Start with what you know'}</h2>
            {landed.length > 0 ? (
              <div className="recite-chips">
                {landed.map((label) => (
                  <span key={label} className="recite-chip is-landed">
                    <CheckCircle2 size={14} /> {label}
                  </span>
                ))}
              </div>
            ) : (
              <p className="muted">No answer is marked wrong here. Say the part you remember and we will build from there.</p>
            )}
            {missing.length > 0 && (
              <>
                <p className="eyebrow recite-grow-label">Next to add</p>
                <div className="recite-chips">
                  {missing.slice(0, 3).map((label) => (
                    <span key={label} className="recite-chip">{label}</span>
                  ))}
                </div>
              </>
            )}
          </section>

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
              <p>You can stop, ask for a hint, or say “I don’t know” without losing the session.</p>
            </div>
          </section>
        </aside>
      </div>

      <Modal open={endOpen} onClose={() => setEndOpen(false)} title="End this recitation?">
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
