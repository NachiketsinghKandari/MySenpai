// @vitest-environment happy-dom
import { act } from 'react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { RecitePage } from '../pages/RecitePage';
import {
  formatReviewDueLine,
  isNothingDueError,
  parseReviewRouteParams,
  reviewEyebrowText,
  type ReviewRouteParams,
} from '../lib/reviewSession';
import { flushAsync, mountReact } from './renderRoot';

const h = vi.hoisted(() => {
  interface FakeSource {
    buffer: unknown;
    onended: (() => void) | null;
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

  const sockets: FakeSocket[] = [];
  const sent: Array<Record<string, unknown>> = [];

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
        connect: () => undefined,
        start: () => undefined,
        stop: () => undefined,
      };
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

  return {
    sockets,
    sent,
    FakeAudioContext,
    FakeWebSocket,
    chapterRequest: vi.fn(),
    createSessionRequest: vi.fn(),
    createReviewSessionRequest: vi.fn(),
    sessionRequest: vi.fn(),
    user: {
      id: 'student-1',
      name: 'Asha',
      email: 'asha@example.com',
      role: 'student' as const,
      avatar_tone: '',
      class_level: 'Class 7',
      primary_language: 'en' as 'en' | 'hi' | 'hinglish' | 'mr',
      streak: 0,
      xp: 0,
    },
  };
});

vi.mock('../lib/api', () => ({
  chapterRequest: h.chapterRequest,
  createSessionRequest: h.createSessionRequest,
  createReviewSessionRequest: h.createReviewSessionRequest,
  sessionRequest: h.sessionRequest,
  endSessionRequest: vi.fn(async () => undefined),
  dropCached: vi.fn(),
  HOME_CACHE_KEY: 'home',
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
    useLocation: () => ({ pathname: '/recite/review', search: '', query: new URLSearchParams() }),
  };
});

vi.mock('../lib/feedbackAudio', () => ({
  unlockFeedbackAudio: vi.fn(),
}));

vi.mock('../lib/useFeedbackCues', () => ({
  useFeedbackCues: () => ({
    muted: false,
    toggleMuted: vi.fn(),
    cueCorrect: vi.fn(),
    cueComplete: vi.fn(),
  }),
}));

vi.mock('../lib/speech', () => ({
  createRecognizer: () => ({
    lang: 'en-IN',
    continuous: false,
    interimResults: true,
    maxAlternatives: 1,
    onstart: null as (() => void) | null,
    onend: null as (() => void) | null,
    onerror: null as ((event: { error: string }) => void) | null,
    onresult: null as ((event: unknown) => void) | null,
    start() {
      this.onstart?.();
    },
    stop() {},
    abort() {},
  }),
  isTtsSupported: () => false,
  isSpeechSupported: () => true,
  primeSpeechSynthesis: vi.fn(),
  voiceNeedsSecureOrigin: () => false,
  languageLabel: () => 'English',
  browserRate: () => 1.15,
  speakText: vi.fn(() => 0),
  stopSpeaking: vi.fn(),
}));

vi.mock('../lib/liveOpening', () => ({
  waitForPlayable: async () => undefined,
}));

const DAY_MS = 86_400_000;

function daysAgo(days: number): string {
  return new Date(Date.now() - days * DAY_MS).toISOString();
}

function reviewQuestion(overrides: Record<string, unknown> = {}) {
  return {
    id: 'q1',
    number: 3,
    kind: 'short',
    prompt: 'What is chlorophyll?',
    prompt_hi: null,
    prompt_hinglish: null,
    prompt_mr: null,
    follow_up: null,
    chapter_id: 'ch-1',
    chapter_title: 'Nutrition in plants',
    subject_id: 'sub-sci',
    subject_name: 'Science',
    ...overrides,
  };
}

function reviewProgress(overrides: Record<string, unknown> = {}) {
  return {
    question_id: 'q1',
    stage: 'collect',
    attempts: 1,
    landed: [] as string[],
    missing: ['makes food'],
    complete: false,
    review_last_practised_at: daysAgo(3),
    review_repetitions: 1,
    ...overrides,
  };
}

function createdReview(overrides: Record<string, unknown> = {}) {
  return {
    session_id: 'sess-review',
    kind: 'review',
    review_scope: 'subject',
    review_scope_id: 'sub-sci',
    minutes: 10,
    total_questions: 5,
    chapter: null,
    chapters: [
      {
        id: 'ch-1',
        title: 'Nutrition in plants',
        summary: '',
        language: 'en',
        emoji: '',
        class_level: 'Class 7',
        subject_id: 'sub-sci',
        ncert_ref: null,
        question_count: 6,
      },
    ],
    question: reviewQuestion(),
    progress: reviewProgress(),
    language: 'en',
    voice_provider: 'browser' as const,
    stt_provider: 'browser' as const,
    ...overrides,
  };
}

beforeEach(() => {
  h.sockets.length = 0;
  h.sent.length = 0;
  h.user.primary_language = 'en';
  h.chapterRequest.mockReset();
  h.createSessionRequest.mockReset();
  h.createReviewSessionRequest.mockReset();
  h.sessionRequest.mockReset();
  h.createReviewSessionRequest.mockResolvedValue(createdReview());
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
    matches: false,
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

const PARAMS: ReviewRouteParams = {
  scope: 'subject',
  scopeId: 'sub-sci',
  minutes: 10,
  sessionId: null,
};

async function startReview(params: ReviewRouteParams = PARAMS): Promise<FakeSocketHandle> {
  mountReact(<RecitePage mode="review" review={params} />);
  await flushAsync();
  const startButton = [...document.querySelectorAll('button')].find((button) =>
    button.textContent?.includes('Start review'),
  );
  expect(startButton, 'review start button').toBeTruthy();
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

describe('review route param parsing', () => {
  it('defaults to the mix 5-minute set with no session', () => {
    expect(parseReviewRouteParams(new URLSearchParams())).toEqual({
      scope: 'mix',
      scopeId: '',
      minutes: 5,
      sessionId: null,
    });
  });

  it('reads subject, scope id, 10 minutes and a resume session', () => {
    const query = new URLSearchParams('scope=subject&scope_id=sub-sci&minutes=10&session=sess-9');
    expect(parseReviewRouteParams(query)).toEqual({
      scope: 'subject',
      scopeId: 'sub-sci',
      minutes: 10,
      sessionId: 'sess-9',
    });
  });

  it('falls back on an unknown scope or minutes value', () => {
    const query = new URLSearchParams('scope=bogus&minutes=7');
    expect(parseReviewRouteParams(query)).toEqual({
      scope: 'mix',
      scopeId: '',
      minutes: 5,
      sessionId: null,
    });
  });
});

describe('SR2 label helpers', () => {
  it('builds the source eyebrow from whatever parts exist', () => {
    expect(reviewEyebrowText(reviewQuestion())).toBe('Science · Nutrition in plants');
    expect(reviewEyebrowText(reviewQuestion({ chapter_title: null }))).toBe('Science');
    expect(reviewEyebrowText(null)).toBe('');
  });

  it('words the due line exactly as SR2, by days and repetitions', () => {
    expect(
      formatReviewDueLine({
        review_last_practised_at: daysAgo(3),
        review_repetitions: 1,
      }),
    ).toBe('Last practised 3 days ago · landed once before');
    expect(
      formatReviewDueLine({
        review_last_practised_at: daysAgo(0),
        review_repetitions: 3,
      }),
    ).toBe('Last practised today · landed 3 times before');
    expect(
      formatReviewDueLine({
        review_last_practised_at: daysAgo(1),
        review_repetitions: 0,
      }),
    ).toBe('Last practised yesterday');
    expect(formatReviewDueLine(null)).toBe('');
  });

  it('recognises only the 409 nothing-due failure', () => {
    expect(isNothingDueError(Object.assign(new Error('x'), { status: 409 }))).toBe(true);
    expect(isNothingDueError(Object.assign(new Error('x'), { status: 500 }))).toBe(false);
    expect(isNothingDueError(new Error('x'))).toBe(false);
    expect(isNothingDueError(null)).toBe(false);
  });
});

describe('RecitePage review mode', () => {
  it('creates from the route params, skips the chapter fetch, and takes the total from total_questions', async () => {
    const socket = await startReview();
    emit(socket, {
      type: 'ready',
      kind: 'review',
      review_scope: 'subject',
      review_scope_id: 'sub-sci',
      minutes: 10,
      total: 5,
      voice_provider: 'browser',
      stt_provider: 'browser',
    });

    expect(h.chapterRequest).not.toHaveBeenCalled();
    expect(h.createSessionRequest).not.toHaveBeenCalled();
    expect(h.createReviewSessionRequest).toHaveBeenCalledTimes(1);
    expect(h.createReviewSessionRequest).toHaveBeenCalledWith({
      scope: 'subject',
      scopeId: 'sub-sci',
      minutes: 10,
      language: 'en',
    });
    const text = document.body.textContent ?? '';
    expect(text).toContain('Review · 1 of 5');
    expect(text).toContain('Question 1 of 5');
    expect(document.querySelectorAll('.progress-dot')).toHaveLength(5);
  });

  it('sends the student primary language when creating a review session', async () => {
    h.user.primary_language = 'hi';
    await startReview();
    expect(h.createReviewSessionRequest).toHaveBeenCalledWith(
      expect.objectContaining({ language: 'hi' }),
    );
  });

  it('renders the SR2 eyebrow and due line, updating them per question, with no gold in the live shell', async () => {
    const socket = await startReview();
    let text = document.body.textContent ?? '';
    expect(text).toContain('Science · Nutrition in plants');
    expect(text).toContain('Last practised 3 days ago · landed once before');
    expect(document.querySelector('.ink-primary')).toBeNull();

    emit(socket, {
      type: 'question',
      index: 1,
      total: 5,
      question: reviewQuestion({
        id: 'q2',
        number: 1,
        prompt: 'What is a half?',
        chapter_id: 'ch-3',
        chapter_title: 'Fractions',
        subject_id: 'sub-math',
        subject_name: 'Mathematics',
      }),
      progress: reviewProgress({
        question_id: 'q2',
        review_last_practised_at: daysAgo(0),
        review_repetitions: 3,
      }),
    });

    text = document.body.textContent ?? '';
    expect(text).toContain('Mathematics · Fractions');
    expect(text).toContain('Last practised today · landed 3 times before');
    expect(text).toContain('Review · 2 of 5');
    expect(document.querySelector('.ink-primary')).toBeNull();
  });

  it('holds the SR3 review card from the review summary, with one gold to the report', async () => {
    const socket = await startReview();
    emit(socket, {
      type: 'summary',
      summary: {
        headline: '',
        completed_questions: 5,
        total_questions: 5,
        strengths: [],
        grow: [],
        next_step: '',
        kind: 'review',
        review_scope: 'mix',
        subject_names: ['Science', 'Mathematics'],
        words_said: 128,
        questions: [
          {
            question_id: 'q1',
            prompt: 'What is chlorophyll?',
            landed: ['green pigment'],
            missing: [],
            complete: true,
            follow_up: null,
            chapter_id: 'ch-1',
            chapter_title: 'Nutrition in plants',
            subject_name: 'Science',
          },
        ],
      },
    });

    const text = document.body.textContent ?? '';
    expect(text).toContain('Review complete');
    expect(text).toContain('Five questions. Said out loud.');
    expect(text).toContain('Spaced review · Science and Mathematics');
    expect(text).toContain('5 of 5 answered · 128 words said');
    const gold = document.querySelector('a.ink-primary');
    expect(gold?.getAttribute('href')).toBe('/report/session/sess-review');
    expect(gold?.textContent).toContain('See my summary');
    expect(text).toContain('Back to home');
    expect(document.querySelector('a.ink-quiet')?.getAttribute('href')).toBe('/home');
  });

  it('shows the quiet nothing-due notice with a way back on a 409, never the raw detail', async () => {
    h.createReviewSessionRequest.mockRejectedValue(
      Object.assign(new Error('Nothing is due for review right now.'), { status: 409 }),
    );
    mountReact(<RecitePage mode="review" review={PARAMS} />);
    await flushAsync();
    const startButton = [...document.querySelectorAll('button')].find((button) =>
      button.textContent?.includes('Start review'),
    );
    act(() => startButton?.click());
    await flushAsync();
    await flushAsync();

    const text = document.body.textContent ?? '';
    expect(text).toContain('Nothing is due right now.');
    expect(text).toContain('Senpai will bring the next question back here when it is due.');
    expect(text).not.toContain('for review right now');
    expect(document.querySelector('a[href="/review"]')?.textContent).toContain('Back to review');
    expect(
      [...document.querySelectorAll('button')].some((button) =>
        button.textContent?.includes('Start review'),
      ),
    ).toBe(false);
  });

  it('resumes by reusing the open review session scope on create-or-reuse', async () => {
    h.sessionRequest.mockResolvedValue({
      kind: 'review',
      review_scope: 'subject',
      review_scope_id: 'sub-math',
      minutes: 10,
    });
    await startReview({ scope: 'mix', scopeId: '', minutes: 5, sessionId: 'sess-old' });

    expect(h.sessionRequest).toHaveBeenCalledWith('sess-old');
    expect(h.createReviewSessionRequest).toHaveBeenCalledWith({
      scope: 'subject',
      scopeId: 'sub-math',
      minutes: 10,
      language: 'en',
    });
  });

  it('falls through to the route params when the resume fetch fails', async () => {
    h.sessionRequest.mockRejectedValue(new Error('gone'));
    await startReview({ scope: 'mix', scopeId: '', minutes: 5, sessionId: 'sess-old' });

    expect(h.createReviewSessionRequest).toHaveBeenCalledWith({
      scope: 'mix',
      scopeId: '',
      minutes: 5,
      language: 'en',
    });
  });
});
