import type {
  ApiProgress,
  ApiProgressChunk,
  ApiQuestion,
  RecitationSummary,
} from './api/types';
import type { AnswerLanguage } from './languages';
import { marksForWords, type WordMarks } from './wordTiming';

/** Wire contracts for a recitation reveal and its playback acknowledgement. */

export type PlaybackDoneReason = 'ended' | 'skipped';

export interface PlaybackDoneMessage {
  type: 'playback.done';
  question_id: string;
  reveal_id: string;
  reason: PlaybackDoneReason;
}

export interface AnswerRevealState {
  questionId: string;
  /** Server correlation id for this reveal (`answer.reveal.reveal_id`). */
  revealId?: string;
  answer: string;
  points: string[];
  words: string[];
  activeWord: number;
  wordStartsMs?: number[];
  /** The server's canonical marks, only when they validate against `words`. */
  marks?: WordMarks;
  exiting?: boolean;
  /** "say" means the tutor is modelling an answer the child could not give. */
  mode: 'show' | 'say';
  /** "read" is the tutor reading; "say" is the child reading it back. */
  phase: 'read' | 'say';
  heard: string;
  done: boolean;
}

export interface RecitationEvent {
  type: string;
  text?: string;
  answer?: string;
  points?: string[];
  question_id?: string;
  reveal_id?: string;
  audio?: string | null;
  mime?: string | null;
  streaming?: boolean;
  reveal?: boolean;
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
  marks?: WordMarks;
  duration_ms?: number;
  text_sha256?: string;
  marks_source?: string;
  voice_provider?: 'sarvam' | 'browser';
  stt_provider?: 'sarvam' | 'deepgram' | 'browser';
  /** Spaced-review ready/question framing (SR2), absent on chapter frames. */
  kind?: string;
  review_scope?: string | null;
  review_scope_id?: string | null;
  minutes?: number | null;
  chapters?: Array<{ id: string; title: string }>;
  chapter?: { id: string; title: string } | null;
  chapter_id?: string | null;
  chapter_title?: string | null;
  subject_id?: string | null;
  subject_name?: string | null;
  /** L3 continuation, present only on spoken frames that carry new words. */
  continuation?: unknown;
  language?: string;
  error?: string;
  mode?: 'show' | 'say';
}

export function localizedPrompt(
  question: ApiQuestion | null | undefined,
  language: AnswerLanguage,
): string {
  if (!question) return '';
  if (language === 'hi' && question.prompt_hi) return question.prompt_hi;
  if (language === 'mr' && question.prompt_mr) return question.prompt_mr;
  if (language === 'hinglish' && question.prompt_hinglish) return question.prompt_hinglish;
  return question.prompt;
}

/**
 * Whether two reveal ids refer to the same reveal. A missing id on either
 * side can never validate a server-driven transition (reveal.end, stops):
 * those events must carry the current reveal's id to be honoured.
 */
export function isCurrentRevealId(
  revealId: string | undefined,
  currentRevealId: string | undefined,
): boolean {
  return Boolean(revealId) && revealId === currentRevealId;
}

export interface AssistantRevealRef {
  isReveal: boolean;
  revealId?: string;
}

/**
 * Correlate an `assistant` event with the mounted reveal.
 *
 * A carried `reveal_id` must match the mounted reveal; a mismatched (stale)
 * id is never a reveal clip. Without a carried id, the explicit reveal flag
 * or an exact answer-text match identifies the clip of the mounted reveal.
 */
export function revealRefForAssistantEvent(
  event: Pick<RecitationEvent, 'reveal_id' | 'reveal' | 'text'>,
  current: Pick<AnswerRevealState, 'revealId' | 'answer'> | null,
): AssistantRevealRef {
  if (!current) return { isReveal: false };
  if (event.reveal_id) {
    if (current.revealId) {
      return current.revealId === event.reveal_id
        ? { isReveal: true, revealId: event.reveal_id }
        : { isReveal: false };
    }
    const matchesAnswer = Boolean(event.reveal) || event.text?.trim() === current.answer;
    return matchesAnswer ? { isReveal: true, revealId: event.reveal_id } : { isReveal: false };
  }
  const matchesAnswer = Boolean(event.reveal) || event.text?.trim() === current.answer;
  return matchesAnswer ? { isReveal: true, revealId: current.revealId } : { isReveal: false };
}

export interface BuiltReveal {
  state: AnswerRevealState;
  /** Server marks were present but did not validate against the answer. */
  marksInvalid: boolean;
}

/**
 * Build the mounted reveal state from an `answer.reveal` event. Invalid
 * server marks are reported (`marksInvalid`) so the caller can log once and
 * fall back to PCM-derived or estimated timing; they never suppress the
 * underline.
 */
export function buildRevealState(
  event: Pick<RecitationEvent, 'answer' | 'points' | 'question_id' | 'reveal_id' | 'mode' | 'marks'>,
  fallbackQuestionId: string,
): BuiltReveal {
  const answer = (event.answer ?? '').trim();
  const answerWords = answer.split(/\s+/).filter(Boolean);
  const accepted = marksForWords(event.marks, answerWords);
  const words = accepted ? accepted.words.map((word) => word.text) : answerWords;
  return {
    marksInvalid: Boolean(event.marks) && accepted === null,
    state: {
      questionId: event.question_id ?? fallbackQuestionId,
      revealId: event.reveal_id,
      answer,
      points: event.points ?? [],
      words,
      activeWord: -1,
      marks: accepted ?? undefined,
      mode: event.mode === 'say' ? 'say' : 'show',
      phase: 'read',
      heard: '',
      done: false,
    },
  };
}

export function playbackDoneMessage(
  questionId: string,
  revealId: string,
  reason: PlaybackDoneReason,
): PlaybackDoneMessage {
  return { type: 'playback.done', question_id: questionId, reveal_id: revealId, reason };
}

/** One buffered PCM line waiting for the single playback source. */
export interface QueuedPcmAudio {
  samples: Int16Array;
  sampleRate: number;
  isReveal?: boolean;
  revealId?: string;
  wordStartsMs?: number[];
}

/** Log the invalid-marks diagnostic once per reveal key. */
export function logInvalidMarksOnce(keys: Set<string>, key: string): void {
  if (keys.has(key)) return;
  keys.add(key);
  console.warn(
    'Answer word marks did not match the answer; falling back to PCM-derived or estimated word timing.',
  );
}

/** L3 continuation as it arrives on a spoken `assistant` frame. */
export interface ContinuationWire {
  tokens: string[];
  heard_up_to: number;
  span_start: number;
  span_end: number;
}

/** Validated continuation the L3 strip renders. Indices address `tokens`. */
export interface ContinuationView {
  tokens: string[];
  heardUpTo: number;
  spanStart: number;
  spanEnd: number;
}

/**
 * Parse the optional `continuation` field into a strip-ready view.
 *
 * Defensive by design: absent or malformed input yields `null` (no strip)
 * and never throws. The backend guarantees
 * `0 <= span_start <= heard_up_to <= span_end <= tokens.length` with a
 * non-empty spoken span; anything else is rejected rather than clamped, so
 * a corrupt frame can never fabricate heard or next-word zones. No coverage
 * number is derived here.
 */
export function parseContinuation(raw: unknown): ContinuationView | null {
  if (!raw || typeof raw !== 'object' || Array.isArray(raw)) return null;
  const wire = raw as Partial<ContinuationWire>;
  const { tokens, heard_up_to, span_start, span_end } = wire;
  if (!Array.isArray(tokens) || tokens.length === 0) return null;
  if (!tokens.every((token) => typeof token === 'string' && token.trim().length > 0)) {
    return null;
  }
  if (![heard_up_to, span_start, span_end].every((value) => Number.isInteger(value))) {
    return null;
  }
  const heardUpTo = heard_up_to as number;
  const spanStart = span_start as number;
  const spanEnd = span_end as number;
  const inOrder =
    spanStart >= 0 &&
    spanStart <= heardUpTo &&
    heardUpTo <= spanEnd &&
    spanEnd <= tokens.length &&
    spanEnd > spanStart;
  if (!inOrder) return null;
  return { tokens: [...tokens], heardUpTo, spanStart, spanEnd };
}

export interface ContinuationParts {
  heard: string[];
  justSpoken: string[];
  remainder: string[];
  spokenLine: string[];
}

/** Slice a validated continuation into the strip's word zones. */
export function continuationParts(view: ContinuationView): ContinuationParts {
  const { tokens, heardUpTo, spanStart, spanEnd } = view;
  return {
    heard: tokens.slice(0, heardUpTo),
    justSpoken: tokens.slice(heardUpTo, spanEnd),
    remainder: tokens.slice(spanEnd),
    spokenLine: tokens.slice(spanStart, spanEnd),
  };
}

export function displayPrompt(
  question: ApiQuestion | null | undefined,
  progress: ApiProgress | null | undefined,
  language: AnswerLanguage,
  fallbackQuestion: ApiQuestion | undefined,
): string {
  if (progress?.stage === 'followup' && question?.follow_up) return question.follow_up;
  return localizedPrompt(question, language) || localizedPrompt(fallbackQuestion, language);
}

export interface ProgressChunkView {
  visibleChunks: ApiProgressChunk[];
  correctCount: number;
  total: number;
}

/** Point chips for a progress frame, with only independent points as exact. */
export function progressChunkView(progress: ApiProgress | null | undefined): ProgressChunkView {
  const landed = (progress?.landed ?? []).filter(Boolean);
  const chunks: ApiProgressChunk[] = progress?.chunks?.length
    ? progress.chunks
    : [
        ...landed.map((label) => ({ label, text: label, state: 'correct' as const })),
        ...(progress?.missing ?? []).map((label) => ({
          label,
          text: label,
          state: 'missing' as const,
        })),
      ];
  return {
    visibleChunks: chunks.filter((chunk) => chunk.state !== 'missing'),
    correctCount: chunks.filter((chunk) => chunk.state === 'correct').length,
    total: chunks.length,
  };
}

/**
 * Display state for a point chip. Assisted and practiced points reuse the
 * existing near (partial) treatment; they are never shown as exact.
 */
export function chunkDisplayState(
  state: ApiProgressChunk['state'],
): ApiProgressChunk['state'] {
  return state === 'assisted' || state === 'practiced' ? 'near' : state;
}
