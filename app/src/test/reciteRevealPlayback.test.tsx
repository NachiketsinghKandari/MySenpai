// @vitest-environment happy-dom
import { act } from 'react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { RecitePage } from '../pages/RecitePage';
import { speakText } from '../lib/speech';
import { pcmToBase64 } from '../lib/recitationAudio';
import { resolveWordStarts, type WordMarks } from '../lib/wordTiming';
import { flushAsync, mountReact } from './renderRoot';

const h = vi.hoisted(() => {
  interface FakeSource {
    buffer: unknown;
    onended: (() => void) | null;
    started: boolean;
    startCalls: number;
    stopCalls: number;
    connect: () => void;
    start: () => void;
    stop: () => void;
  }
  interface FakeSocket {
    url: string;
    readyState: number;
    onopen: (() => void) | null;
    onmessage: ((event: { data: string }) => void) | null;
    onerror: (() => void) | null;
    onclose: (() => void) | null;
    send: (data: string) => void;
    close: () => void;
  }

  const sources: FakeSource[] = [];
  const sockets: FakeSocket[] = [];
  const sent: Array<Record<string, unknown>> = [];
  const recognizers: unknown[] = [];
  let reducedMotion = false;
  // A real recognizer resolves the permission prompt asynchronously; tests
  // that care about the prompt set this so start() does not fire onstart.
  let deferRecognizerStart = false;

  class FakeAudioContext {
    state = 'running';
    currentTime = 0;
    destination = {};
    sampleRate = 24000;
    onstatechange: unknown = null;
    audioWorklet = { addModule: async () => undefined };
    resume = async () => {
      this.state = 'running';
    };
    close = async () => undefined;
    createBuffer(_channels: number, length: number, rate: number) {
      return { duration: rate > 0 ? length / rate : 0, getChannelData: () => new Float32Array(length) };
    }
    createBufferSource(): FakeSource {
      const source: FakeSource = {
        buffer: null,
        onended: null,
        started: false,
        startCalls: 0,
        stopCalls: 0,
        connect: () => undefined,
        start: () => {
          source.started = true;
          source.startCalls += 1;
        },
        stop: () => {
          source.stopCalls += 1;
        },
      };
      sources.push(source);
      return source;
    }
    createGain() {
      return { gain: { value: 0 }, connect: () => undefined, disconnect: () => undefined };
    }
    createMediaStreamSource() {
      return { connect: () => undefined, disconnect: () => undefined };
    }
  }

  class FakeWebSocket {
    static OPEN = 1;
    static CONNECTING = 0;
    static CLOSING = 2;
    static CLOSED = 3;
    readyState = 1;
    onopen: (() => void) | null = null;
    onmessage: ((event: { data: string }) => void) | null = null;
    onerror: (() => void) | null = null;
    onclose: (() => void) | null = null;
    constructor(public url: string) {
      sockets.push(this as unknown as FakeSocket);
    }
    send(data: string) {
      sent.push(JSON.parse(data) as Record<string, unknown>);
    }
    close() {
      this.readyState = 3;
    }
  }

  const question = {
    id: 'q-photo',
    number: 1,
    kind: 'short',
    prompt: 'What do plants make?',
    prompt_hi: null,
    prompt_hinglish: null,
    prompt_mr: null,
    follow_up: null,
  };
  const chapter = {
    id: 'ch-1',
    title: 'Plants',
    summary: 'How plants make food.',
    language: 'en',
    emoji: '',
    class_level: 'Class 7',
    subject_id: 'bio',
    ncert_ref: null,
    question_count: 1,
  };
  const progress = {
    question_id: 'q-photo',
    stage: 'collect',
    attempts: 0,
    landed: [] as string[],
    missing: ['make food'],
    chunks: [{ label: 'make food', text: 'make food', state: 'missing' as const }],
    complete: false,
  };

  return {
    sources,
    sockets,
    sent,
    recognizers,
    FakeAudioContext,
    FakeWebSocket,
    get reducedMotion() {
      return reducedMotion;
    },
    set reducedMotion(value: boolean) {
      reducedMotion = value;
    },
    get deferRecognizerStart() {
      return deferRecognizerStart;
    },
    set deferRecognizerStart(value: boolean) {
      deferRecognizerStart = value;
    },
    user: {
      id: 'student-1',
      name: 'Asha',
      email: 'asha@example.com',
      role: 'student' as const,
      avatar_tone: '',
      class_level: 'Class 7',
      primary_language: 'en' as const,
      streak_weeks: 0,
      this_week_days: 0,
      xp: 0,
    },
    detail: {
      chapter,
      subject: { id: 'bio', name: 'Science', code: 'bio', is_language: false, configurable: false },
      questions: [question],
      assignment: null,
    },
    created: {
      session_id: 'sess-1',
      chapter,
      question,
      progress,
      language: 'en',
      voice_provider: 'sarvam' as const,
      stt_provider: 'browser' as const,
    },
  };
});

vi.mock('../lib/api', () => ({
  chapterRequest: vi.fn(async () => h.detail),
  createSessionRequest: vi.fn(async () => h.created),
  endSessionRequest: vi.fn(async () => undefined),
  recitationSocketUrl: () => 'ws://test/recite',
  prefetchChapter: vi.fn(async () => undefined),
  prefetchStudy: vi.fn(async () => undefined),
}));

vi.mock('../lib/auth', () => ({
  useAuth: () => ({ user: h.user, refresh: vi.fn(async () => undefined) }),
}));

vi.mock('../lib/router', async () => {
  const React = await import('react');
  return {
    Link: ({ to, children, ...rest }: { to: string; children?: unknown }) =>
      React.createElement('a', { href: to, ...rest }, children as never),
    navigate: vi.fn(),
    useLocation: () => ({ pathname: '/learn/ch-1', search: '', query: new URLSearchParams() }),
  };
});

vi.mock('../lib/speech', () => ({
  createRecognizer: () => {
    const recognizer = {
      lang: 'en-IN',
      continuous: false,
      interimResults: true,
      maxAlternatives: 1,
      onstart: null as (() => void) | null,
      onend: null as (() => void) | null,
      onerror: null as ((event: { error: string }) => void) | null,
      onresult: null as ((event: unknown) => void) | null,
      stopCalls: 0,
      abortCalls: 0,
      interimText: '',
      start() {
        if (h.deferRecognizerStart) return;
        this.onstart?.();
      },
      stop() {
        this.stopCalls += 1;
        // A real recognizer flushes its interim words as a final on stop().
        if (this.interimText && this.onresult) {
          const text = this.interimText;
          this.onresult({
            resultIndex: 0,
            results: [Object.assign([{ transcript: text }], { isFinal: true })],
          });
        }
        this.onend?.();
      },
      abort() {
        this.abortCalls += 1;
      },
    };
    h.recognizers.push(recognizer);
    return recognizer;
  },
  isTtsSupported: () => false,
  // This mock models a browser with a working recognizer (Chrome-like).
  isSpeechSupported: () => true,
  primeSpeechSynthesis: vi.fn(),
  languageLabel: () => 'English',
  browserRate: () => 1.15,
  speakText: vi.fn(() => 0),
  stopSpeaking: vi.fn(),
  voiceNeedsSecureOrigin: () => false,
}));

vi.mock('../lib/liveOpening', () => ({
  waitForPlayable: async () => undefined,
}));

const ANSWER = 'Plants make food.';
const validMarks: WordMarks = {
  schema: 2,
  unit: 'ms',
  epoch: 'clip',
  end: 'exclusive',
  duration_ms: 3000,
  text_sha256: 'test',
  token_count: 3,
  words: [
    { index: 0, text: 'Plants', start_ms: 0, end_ms: 900 },
    { index: 1, text: 'make', start_ms: 900, end_ms: 2000 },
    { index: 2, text: 'food.', start_ms: 2000, end_ms: 3000 },
  ],
};
const malformedMarks: WordMarks = {
  ...validMarks,
  words: validMarks.words.map((word) =>
    word.index === 1 ? { ...word, text: 'MAKES' } : word,
  ),
};

beforeEach(() => {
  h.sources.length = 0;
  h.sockets.length = 0;
  h.sent.length = 0;
  h.recognizers.length = 0;
  h.reducedMotion = false;
  h.deferRecognizerStart = false;
  (globalThis as { AudioContext?: unknown }).AudioContext = h.FakeAudioContext;
  (window as unknown as { AudioContext?: unknown }).AudioContext = h.FakeAudioContext;
  (globalThis as { WebSocket?: unknown }).WebSocket = h.FakeWebSocket;
  (window as unknown as { WebSocket?: unknown }).WebSocket = h.FakeWebSocket;
  Object.defineProperty(window.navigator, 'mediaDevices', {
    configurable: true,
    value: {
      getUserMedia: async () => ({ getTracks: () => [], getAudioTracks: () => [] }),
    },
  });
  Object.defineProperty(window, 'isSecureContext', { configurable: true, value: true });
  window.matchMedia = ((query: string) => ({
    matches: query.includes('prefers-reduced-motion') ? h.reducedMotion : false,
    media: query,
    onchange: null,
    addEventListener: () => undefined,
    removeEventListener: () => undefined,
    addListener: () => undefined,
    removeListener: () => undefined,
    dispatchEvent: () => false,
  })) as typeof window.matchMedia;
});

afterEach(() => {
  vi.restoreAllMocks();
});

type FakeSocketHandle = (typeof h.sockets)[number];

async function startLiveSession(): Promise<FakeSocketHandle> {
  mountReact(<RecitePage chapterId="ch-1" />);
  await flushAsync();
  // The Marigold & Ink setup (L1) names the next thing instead of the old
  // generic "Start practice" step, which the spec retired.
  const startButton = [...document.querySelectorAll('button')].find((button) =>
    button.textContent?.includes('Start: Question'),
  );
  expect(startButton, 'start practice button').toBeTruthy();
  act(() => startButton?.click());
  await flushAsync();
  await flushAsync();
  const socket = h.sockets[h.sockets.length - 1];
  expect(socket, 'recitation socket').toBeTruthy();
  act(() => socket?.onopen?.());
  await flushAsync();
  return socket;
}

function emit(socket: FakeSocketHandle, event: Record<string, unknown>) {
  act(() => {
    socket.onmessage?.({ data: JSON.stringify(event) });
  });
}

function playbackAcks() {
  return h.sent.filter((message) => message.type === 'playback.done');
}

/** One second of PCM: voiced bursts separated by short silences. */
function makePcm(): Int16Array {
  const samples = new Int16Array(24000);
  for (const [start, end] of [[0, 8000], [10000, 18000], [20000, 24000]] as const) {
    samples.fill(12000, start, end);
  }
  return samples;
}

function startReveal(
  socket: FakeSocketHandle,
  revealId = 'rev-1',
  marks: WordMarks = validMarks,
  mode: 'say' | 'show' = 'say',
) {
  emit(socket, {
    type: 'answer.reveal',
    question_id: 'q-photo',
    reveal_id: revealId,
    answer: ANSWER,
    points: ['make food'],
    mode,
    marks,
  });
  emit(socket, {
    type: 'assistant',
    text: ANSWER,
    reveal: true,
    reveal_id: revealId,
    streaming: true,
  });
  emit(socket, {
    type: 'assistant.audio',
    data: pcmToBase64(makePcm()),
    sampleRate: 24000,
  });
  emit(socket, { type: 'assistant.end', reveal_id: revealId });
  const source = h.sources[h.sources.length - 1];
  expect(source, 'reveal PCM source').toBeTruthy();
  return source;
}

describe('RecitePage reveal playback authority', () => {
  it('1. assistant.end keeps AnswerReveal mounted: no Readback, no ack', async () => {
    const socket = await startLiveSession();
    const source = startReveal(socket);
    emit(socket, { type: 'speech.end' });
    emit(socket, { type: 'speech.stop' });

    expect(source.started).toBe(true);
    expect(document.querySelector('.answer-reveal')).not.toBeNull();
    expect(document.querySelector('.sayback')).toBeNull();
    expect(playbackAcks()).toEqual([]);
  });

  it('2. source start begins highlighting; malformed marks still underline via fallback', async () => {
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    const socket = await startLiveSession();
    const source = startReveal(socket, 'rev-1', malformedMarks);

    expect(source.started).toBe(true);
    expect(warn).toHaveBeenCalledTimes(1);
    expect(String(warn.mock.calls[0]?.[0])).toContain('falling back');
    for (let attempt = 0; attempt < 20; attempt += 1) {
      if (document.querySelectorAll('.answer-reveal-text .is-said').length > 0) break;
      await act(async () => {
        await new Promise((resolve) => setTimeout(resolve, 60));
      });
    }
    expect(document.querySelectorAll('.answer-reveal-text .is-said').length).toBeGreaterThan(0);
    expect(document.querySelector('.sayback')).toBeNull();
    expect(playbackAcks()).toEqual([]);
  });

  it('3. the source onended sends one correlated playback.done and mounts Readback', async () => {
    const socket = await startLiveSession();
    const source = startReveal(socket);

    act(() => source.onended?.());

    expect(playbackAcks()).toEqual([
      { type: 'playback.done', question_id: 'q-photo', reveal_id: 'rev-1', reason: 'ended' },
    ]);
    expect(document.querySelector('.sayback')).not.toBeNull();
    expect(document.querySelector('.answer-reveal')).toBeNull();
  });

  it('4. duplicate onended and generic audio/speech events cannot ack again', async () => {
    const socket = await startLiveSession();
    const source = startReveal(socket);

    act(() => source.onended?.());
    act(() => source.onended?.());
    emit(socket, { type: 'assistant.end', reveal_id: 'rev-1' });
    emit(socket, { type: 'speech.start' });
    emit(socket, { type: 'speech.end' });
    emit(socket, { type: 'speech.stop' });

    expect(playbackAcks()).toEqual([
      { type: 'playback.done', question_id: 'q-photo', reveal_id: 'rev-1', reason: 'ended' },
    ]);
    expect(document.querySelector('.sayback')).not.toBeNull();
  });

  it('5. reduced motion shows all words said but still waits for onended', async () => {
    const socket = await startLiveSession();
    h.reducedMotion = true;
    const source = startReveal(socket);

    expect(document.querySelectorAll('.answer-reveal-text .is-said')).toHaveLength(3);
    expect(document.querySelector('.sayback')).toBeNull();
    expect(playbackAcks()).toEqual([]);

    act(() => source.onended?.());
    expect(playbackAcks()).toEqual([
      { type: 'playback.done', question_id: 'q-photo', reveal_id: 'rev-1', reason: 'ended' },
    ]);
    expect(document.querySelector('.sayback')).not.toBeNull();
  });

  it('6. stale reveal ids are ignored; a matched reveal.end completes as fallback', async () => {
    const socket = await startLiveSession();
    const staleSource = startReveal(socket, 'rev-1');

    emit(socket, { type: 'answer.reveal.end', reveal_id: 'rev-stale' });
    expect(document.querySelector('.answer-reveal')).not.toBeNull();
    expect(playbackAcks()).toEqual([]);

    emit(socket, {
      type: 'answer.reveal',
      question_id: 'q-photo',
      reveal_id: 'rev-2',
      answer: ANSWER,
      points: ['make food'],
      mode: 'say',
      marks: validMarks,
    });
    act(() => staleSource.onended?.());
    emit(socket, { type: 'answer.reveal.end', reveal_id: 'rev-1' });
    expect(document.querySelector('.answer-reveal')).not.toBeNull();
    expect(document.querySelector('.sayback')).toBeNull();
    expect(playbackAcks()).toEqual([]);

    emit(socket, { type: 'answer.reveal.end', reveal_id: 'rev-2' });
    expect(playbackAcks()).toEqual([
      { type: 'playback.done', question_id: 'q-photo', reveal_id: 'rev-2', reason: 'ended' },
    ]);
    expect(document.querySelector('.sayback')).not.toBeNull();
  });

  it('explicit mic tap stops audio first, then completes once as skipped', async () => {
    const socket = await startLiveSession();
    const source = startReveal(socket);
    const mic = document.querySelector('.mic-orb') as HTMLButtonElement | null;
    expect(mic, 'mic button').toBeTruthy();

    act(() => mic?.click());

    expect(source.stopCalls).toBeGreaterThan(0);
    expect(playbackAcks()).toEqual([
      { type: 'playback.done', question_id: 'q-photo', reveal_id: 'rev-1', reason: 'skipped' },
    ]);
    expect(document.querySelector('.sayback')).not.toBeNull();

    act(() => mic?.click());
    expect(playbackAcks()).toHaveLength(1);
  });

  it('ignores read-back input received before playback completes', async () => {
    const socket = await startLiveSession();
    const source = startReveal(socket);

    emit(socket, { type: 'transcript.partial', text: ANSWER });
    emit(socket, { type: 'readback.result', text: ANSWER });
    act(() => source.onended?.());

    expect(document.querySelector('.sayback')).not.toBeNull();
    expect(document.querySelectorAll('.sayback-word.is-said')).toHaveLength(0);
    expect(document.querySelector('.sayback-status')?.textContent).toContain(
      'Start reading when you are ready',
    );
  });

  it('7. speech.start during the model read keeps the reveal source alive to ack', async () => {
    const socket = await startLiveSession();
    const source = startReveal(socket);
    const onended = source.onended;

    emit(socket, { type: 'speech.start' });

    expect(source.onended).toBe(onended);
    expect(source.stopCalls).toBe(0);
    expect(playbackAcks()).toEqual([]);

    act(() => source.onended?.());
    expect(playbackAcks()).toEqual([
      { type: 'playback.done', question_id: 'q-photo', reveal_id: 'rev-1', reason: 'ended' },
    ]);
    expect(document.querySelector('.sayback')).not.toBeNull();
  });

  it('8. audio-less assistant frame in a Sarvam session never reaches speechSynthesis', async () => {
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    const mockedSpeak = vi.mocked(speakText);
    mockedSpeak.mockClear();
    mockedSpeak.mockImplementation(() => 0);
    const socket = await startLiveSession();

    emit(socket, { type: 'ready', voice_provider: 'sarvam', stt_provider: 'browser' });
    emit(socket, { type: 'assistant', text: 'Plants make food in sunlight.', streaming: false });

    expect(mockedSpeak).not.toHaveBeenCalled();
    expect(warn.mock.calls.some((call) => String(call[0]).includes('server-voice'))).toBe(true);
    expect(document.querySelector('.recite-conversation-body')?.textContent).toContain(
      'Plants make food in sunlight.',
    );

    emit(socket, { type: 'provider.error', fatal: true, message: 'provider down' });
    emit(socket, { type: 'assistant', text: 'Plants make food in sunlight.', streaming: false });
    expect(mockedSpeak).toHaveBeenCalledTimes(1);
  });

  it('9. listening for a minute never sends a browser silence nudge', async () => {
    const socket = await startLiveSession();
    emit(socket, { type: 'ready', voice_provider: 'browser', stt_provider: 'browser' });
    vi.useFakeTimers();
    try {
      const mic = document.querySelector('.mic-orb') as HTMLButtonElement | null;
      expect(mic, 'mic button').toBeTruthy();
      act(() => mic?.click());
      expect(document.querySelector('.mic-orb')?.className).toContain('is-listening');
      act(() => {
        vi.advanceTimersByTime(60_000);
      });
      expect(h.sent.filter((message) => message.type === 'silence')).toEqual([]);
    } finally {
      vi.useRealTimers();
    }
  });

  it('10. a browser mic prompt is opening until the recognizer really starts', async () => {
    const socket = await startLiveSession();
    emit(socket, { type: 'ready', voice_provider: 'browser', stt_provider: 'browser' });
    // The permission prompt is unresolved: start() returns without onstart.
    h.deferRecognizerStart = true;
    const mic = document.querySelector('.mic-orb') as HTMLButtonElement | null;
    act(() => mic?.click());
    await flushAsync();

    const inputs = () => h.sent.filter((message) => message.type === 'input');
    // The tutor must stay paused while the prompt is open, even though the
    // listening badge is already showing.
    expect(inputs().at(-1)).toEqual({ type: 'input', state: 'opening' });

    const recognizer = h.recognizers.at(-1) as { onstart: (() => void) | null };
    act(() => recognizer.onstart?.());
    expect(inputs().at(-1)).toEqual({ type: 'input', state: 'ready' });
  });

  it('12. tapping the mic while listening stops and checks what was heard', async () => {
    const socket = await startLiveSession();
    emit(socket, { type: 'ready', voice_provider: 'browser', stt_provider: 'browser' });
    act(() => (document.querySelector('.mic-orb') as HTMLButtonElement | null)?.click());
    await flushAsync();
    expect(document.querySelector('.mic-orb')?.getAttribute('data-state')).toBe('listening');

    const recognizer = h.recognizers.at(-1) as {
      onresult: ((event: unknown) => void) | null;
      stopCalls: number;
      abortCalls: number;
      interimText: string;
    };
    recognizer.interimText = 'plants make food';
    act(() => {
      recognizer.onresult?.({
        resultIndex: 0,
        results: [Object.assign([{ transcript: 'plants make food' }], { isFinal: false })],
      });
    });
    expect(document.querySelector('.live-transcript')?.textContent).toContain('plants make food');

    act(() => (document.querySelector('.mic-orb') as HTMLButtonElement | null)?.click());

    expect(recognizer.stopCalls).toBe(1);
    expect(recognizer.abortCalls).toBe(0);
    expect(h.sent.filter((message) => message.type === 'transcript')).toEqual([
      { type: 'transcript', text: 'plants make food', final: true, source: 'browser' },
    ]);
    const dock = document.querySelector('.mic-orb');
    expect(dock?.getAttribute('data-state')).toBe('checking');
    expect(dock?.className).not.toContain('is-listening');
  });

  it('11. show reveal exits only on ack, never on generic end or speech events', async () => {    const socket = await startLiveSession();
    const source = startReveal(socket, 'rev-show', validMarks, 'show');
    const onended = source.onended;

    expect(document.querySelector('.answer-reveal')).not.toBeNull();
    expect(document.querySelector('.answer-reveal.is-exiting')).toBeNull();
    expect(playbackAcks()).toEqual([]);

    emit(socket, { type: 'speech.end' });
    emit(socket, { type: 'speech.start' });
    emit(socket, { type: 'speech.stop' });
    expect(source.onended).toBe(onended);
    expect(document.querySelector('.answer-reveal')).not.toBeNull();
    expect(playbackAcks()).toEqual([]);

    act(() => source.onended?.());
    expect(playbackAcks()).toEqual([
      { type: 'playback.done', question_id: 'q-photo', reveal_id: 'rev-show', reason: 'ended' },
    ]);
    expect(document.querySelector('.answer-reveal.is-exiting')).not.toBeNull();

    act(() => source.onended?.());
    emit(socket, { type: 'assistant.end', reveal_id: 'rev-show' });
    emit(socket, { type: 'answer.reveal.end', reveal_id: 'rev-show' });
    expect(playbackAcks()).toHaveLength(1);

    await act(async () => {
      await new Promise((resolve) => setTimeout(resolve, 300));
    });
    expect(document.querySelector('.answer-reveal')).toBeNull();
    expect(document.querySelector('.sayback')).toBeNull();
    expect(playbackAcks()).toHaveLength(1);
  });
});

describe('resolveWordStarts fallback order', () => {
  const words = ['Plants', 'make', 'food.'];
  const pcm = makePcm();

  function assertMonotonic(starts: number[]) {
    expect(starts).toHaveLength(words.length);
    for (let index = 1; index < starts.length; index += 1) {
      expect(starts[index]).toBeGreaterThanOrEqual(starts[index - 1]);
    }
  }

  it('uses valid server marks first', () => {
    const resolved = resolveWordStarts({ words, marks: validMarks, pcmSamples: pcm, sampleRate: 24000 });
    expect(resolved.source).toBe('marks');
    expect(resolved.marksInvalid).toBe(false);
    expect(resolved.starts).toEqual([0, 900, 2000]);
  });

  it('falls back to PCM-derived starts when marks are invalid', () => {
    const resolved = resolveWordStarts({ words, marks: malformedMarks, pcmSamples: pcm, sampleRate: 24000 });
    expect(resolved.source).toBe('pcm');
    expect(resolved.marksInvalid).toBe(true);
    assertMonotonic(resolved.starts);
  });

  it('falls back to estimates when marks are invalid and no PCM is available', () => {
    const resolved = resolveWordStarts({ words, marks: malformedMarks, durationMs: 3000 });
    expect(resolved.source).toBe('estimate');
    expect(resolved.marksInvalid).toBe(true);
    expect(resolved.starts[0]).toBe(0);
    assertMonotonic(resolved.starts);
  });

  it('falls back to estimates when marks are missing', () => {
    const resolved = resolveWordStarts({ words, durationMs: 3000 });
    expect(resolved.source).toBe('estimate');
    expect(resolved.marksInvalid).toBe(false);
    assertMonotonic(resolved.starts);
  });
});
