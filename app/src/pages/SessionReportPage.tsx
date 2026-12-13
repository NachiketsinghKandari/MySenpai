import { useEffect, useRef, useState, type ReactNode } from 'react';
import { ArrowLeft, ChevronDown, Pause, Play } from 'lucide-react';
import { Link } from '../lib/router';
import {
  sessionRequest,
  withAudioToken,
  type ApiAudioSegment,
  type ApiSession,
  type RecitationSummary,
} from '../lib/api';
import { formatDateIST } from '../lib/time';

type SummaryQuestion = RecitationSummary['questions'][number];

function recordingLength(ms?: number | null): string {
  const seconds = Math.max(0, Math.round((ms ?? 0) / 1000));
  const minutes = Math.floor(seconds / 60);
  return `${minutes}:${String(seconds % 60).padStart(2, '0')}`;
}

function pointsLabel(question: SummaryQuestion): string {
  const total = question.landed.length + question.missing.length;
  return total > 0
    ? `${question.landed.length} of ${total} points`
    : 'No answer yet';
}

function summaryLine(complete: number, pending: number, total: number): string {
  if (complete === total) return `All ${total} questions complete.`;
  if (complete === 0) {
    return `No questions complete yet. ${pending} need${pending === 1 ? 's' : ''} one more pass.`;
  }
  return `${complete} question${complete === 1 ? '' : 's'} complete. ${pending} need${
    pending === 1 ? 's' : ''
  } one more pass.`;
}

function chunkTextByLabel(questions: SummaryQuestion[]): Map<string, string> {
  const byLabel = new Map<string, string>();
  for (const question of questions) {
    for (const chunk of question.chunks ?? []) {
      byLabel.set(chunk.label, chunk.text);
    }
  }
  return byLabel;
}

function listenBackSegments(session: ApiSession): ApiAudioSegment[] {
  return session.audio_segments
    .filter(
      (segment) =>
        segment.track === 'mix' &&
        Boolean(segment.question_number) &&
        Boolean(segment.id) &&
        Boolean(segment.url),
    )
    .sort((a, b) => (a.question_number ?? 0) - (b.question_number ?? 0));
}

function useSessionReport(sessionId: string) {
  const [session, setSession] = useState<ApiSession | null>(null);
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const [playingId, setPlayingId] = useState<string | null>(null);
  const playerRef = useRef<HTMLAudioElement | null>(null);

  useEffect(() => {
    let cancelled = false;
    sessionRequest(sessionId)
      .then((result) => {
        if (!cancelled) setSession(result);
      })
      .catch(() => {
        if (!cancelled) setFailed(true);
      });
    return () => {
      cancelled = true;
    };
  }, [sessionId, attempt]);

  useEffect(() => {
    return () => {
      playerRef.current?.pause();
      playerRef.current = null;
    };
  }, []);

  function retry() {
    setFailed(false);
    setSession(null);
    setAttempt((value) => value + 1);
  }

  function toggleRecording(segment: ApiAudioSegment) {
    const source = withAudioToken(segment.url);
    if (!segment.id || !source) return;
    const player = playerRef.current ?? new Audio();
    playerRef.current = player;
    if (playingId === segment.id && !player.paused) {
      player.pause();
      setPlayingId(null);
      return;
    }
    player.pause();
    player.src = source;
    player.onended = () => setPlayingId(null);
    player.onerror = () => setPlayingId(null);
    void player
      .play()
      .then(() => setPlayingId(segment.id))
      .catch(() => setPlayingId(null));
  }

  return { session, failed, retry, playingId, toggleRecording };
}

function HomeLink() {
  return (
    <Link to="/home" className="ink-link ink-report-back">
      <ArrowLeft size={16} aria-hidden="true" /> Home
    </Link>
  );
}

function ReportLoading() {
  return (
    <div className="ink-page ink-report-page" aria-busy="true">
      <p className="ink-report-visually-hidden" role="status">
        Loading your report.
      </p>
      <div className="ink-report-skeleton-title" aria-hidden="true" />
      <div className="ink-report-skeleton-summary" aria-hidden="true" />
      {Array.from({ length: 6 }, (_, index) => (
        <div key={index} className="ink-report-skeleton-row" aria-hidden="true" />
      ))}
    </div>
  );
}

function ReportError({ onRetry }: { onRetry: () => void }) {
  return (
    <div className="ink-page ink-report-page">
      <section className="ink-report-state">
        <h1 className="ink-page-title ink-report-title">
          This report did not load. Try again.
        </h1>
        <div className="ink-report-state-actions">
          <button type="button" className="ink-quiet" onClick={onRetry}>
            Try again
          </button>
          <Link to="/home" className="ink-link">
            Back to home
          </Link>
        </div>
      </section>
    </div>
  );
}

function isReviewSession(session: ApiSession): boolean {
  return (session.kind ?? session.summary?.kind) === 'review';
}

function sessionRecitePath(session: ApiSession): string {
  // Completed-session actions only (StillOpen routes by kind, above): a
  // finished review's set is due again only in the future, so the review
  // route would re-select different (or no) questions. Repeat the chapter
  // when there is one; a multi-chapter review goes back to the picker.
  if (session.chapter) return `/recite/${session.chapter.id}`;
  return '/review';
}

function StillOpen({ session }: { session: ApiSession }) {
  const href = isReviewSession(session)
    ? `/recite/review?session=${session.session_id}`
    : session.chapter
      ? `/recite/${session.chapter.id}?session=${session.session_id}`
      : `/recite/review?session=${session.session_id}`;
  return (
    <div className="ink-page ink-report-page">
      <HomeLink />
      <section className="ink-report-state">
        <h1 className="ink-page-title ink-report-title">This practice is still open.</h1>
        <p className="ink-report-state-body">
          Finish the conversation and the summary will appear here.
        </p>
        <div className="ink-report-actions">
          <Link to={href} className="ink-primary">
            Continue practice
          </Link>
        </div>
      </section>
    </div>
  );
}

function joinSubjectNames(names: string[]): string {
  if (names.length <= 1) return names[0] ?? '';
  if (names.length === 2) return `${names[0]} and ${names[1]}`;
  return `${names.slice(0, -1).join(', ')} and ${names[names.length - 1]}`;
}

function ReportHead({
  session,
  complete,
  total,
}: {
  session: ApiSession;
  complete: number;
  total: number;
}) {
  const date = formatDateIST(session.completed_at);
  const isReview = (session.kind ?? session.summary?.kind) === 'review';
  const subjectLine = joinSubjectNames(
    session.summary?.subject_names ?? session.subject_names ?? [],
  );
  const lead =
    session.chapter?.title ?? (subjectLine || (isReview ? 'Spaced review' : null));
  const meta = [lead, `${complete} of ${total} answered`, date || null]
    .filter(Boolean)
    .join(' · ');
  return (
    <header className="ink-report-head">
      <h1 className="ink-page-title ink-report-title">Your recitation</h1>
      <p className="ink-report-meta">{meta}</p>
      {isReview && <span className="ink-review-tag">Senpai recommended</span>}
    </header>
  );
}

function PointChips({
  items,
  byLabel,
  landed,
}: {
  items: string[];
  byLabel: Map<string, string>;
  landed: boolean;
}) {
  return (
    <ul className="ink-chip-row">
      {items.map((item) => (
        <li key={item} className={`ink-chip ${landed ? 'is-landed' : ''}`}>
          {byLabel.get(item) ?? item}
        </li>
      ))}
    </ul>
  );
}

function ChapterReciteLink({
  to,
  children,
}: {
  to: string;
  children: ReactNode;
}) {
  return (
    <Link to={to} className="ink-primary">
      {children}
    </Link>
  );
}

function ReportRow({
  question,
  questionNumber,
  chapterId,
  chunkTextByLabel,
}: {
  question: SummaryQuestion;
  questionNumber: number;
  chapterId: string | null;
  chunkTextByLabel: Map<string, string>;
}) {
  const status = question.complete ? 'Complete' : 'One more pass';
  return (
    <li>
      <details className="ink-report-row">
        <summary
          aria-label={`Question ${questionNumber}, ${question.prompt}, ${status}, ${pointsLabel(question)}`}
        >
          <span
            className={`ink-report-node ${question.complete ? 'is-complete' : 'is-partial'}`}
            aria-hidden="true"
          >
            {questionNumber}
          </span>
          <span className="ink-report-row-copy">
            <h3>{question.prompt}</h3>
            <span
              className={`ink-report-status ${question.complete ? 'is-complete' : 'is-partial'}`}
            >
              {status}
            </span>
          </span>
          <span className="ink-report-count">{pointsLabel(question)}</span>
          <span className="ink-report-chevron" aria-hidden="true">
            <ChevronDown size={17} aria-hidden="true" />
          </span>
        </summary>
        <ReportDetail
          question={question}
          questionNumber={questionNumber}
          chapterId={chapterId}
          chunkTextByLabel={chunkTextByLabel}
        />
      </details>
    </li>
  );
}

function ReportDetail({
  question,
  questionNumber,
  chapterId,
  chunkTextByLabel,
}: {
  question: SummaryQuestion;
  questionNumber: number;
  chapterId: string | null;
  chunkTextByLabel: Map<string, string>;
}) {
  return (
    <div className="ink-report-detail">
      <section className="ink-report-block" aria-label={`Question ${questionNumber} landed points`}>
        <h4>Landed</h4>
        {question.landed.length > 0 ? (
          <PointChips items={question.landed} byLabel={chunkTextByLabel} landed />
        ) : (
          <p className="ink-report-block-empty">Nothing landed yet.</p>
        )}
      </section>
      <section className="ink-report-block" aria-label={`Question ${questionNumber} points to practise`}>
        <h4>To practise</h4>
        {question.missing.length > 0 ? (
          <>
            <PointChips items={question.missing} byLabel={chunkTextByLabel} landed={false} />
            {chapterId && (
              <Link
                to={`/learn/${chapterId}?q=${question.question_id}`}
                className="ink-link ink-report-answer-link"
              >
                Read the answer to question {questionNumber}
              </Link>
            )}
          </>
        ) : (
          <p className="ink-report-block-empty">You covered this question.</p>
        )}
      </section>
      {question.follow_up && (
        <p className="ink-followup">
          Try this follow-up next time: {question.follow_up}
        </p>
      )}
    </div>
  );
}

function ReportRows({
  summary,
  chapterId,
}: {
  summary: RecitationSummary;
  chapterId: string | null;
}) {
  const rows = [...summary.questions].sort(
    (a, b) => Number(a.complete) - Number(b.complete),
  );
  const byLabel = chunkTextByLabel(summary.questions);
  return (
    <ul className="ink-report-list">
      {rows.map((question) => (
        <ReportRow
          key={question.question_id}
          question={question}
          questionNumber={
            summary.questions.findIndex((item) => item.question_id === question.question_id) + 1
          }
          chapterId={question.chapter_id ?? chapterId}
          chunkTextByLabel={byLabel}
        />
      ))}
    </ul>
  );
}

function ListenBack({
  recordings,
  playingId,
  onToggle,
}: {
  recordings: ApiAudioSegment[];
  playingId: string | null;
  onToggle: (segment: ApiAudioSegment) => void;
}) {
  if (recordings.length === 0) return null;
  return (
    <details className="ink-listen">
      <summary>
        <span>Listen back</span>
        <ChevronDown size={17} aria-hidden="true" />
      </summary>
      <ul className="ink-listen-list">
        {recordings.map((segment) => {
          const isPlaying = playingId === segment.id;
          return (
            <li className="ink-listen-row" key={segment.id}>
              <span>Question {segment.question_number}</span>
              <span>{recordingLength(segment.duration_ms)}</span>
              <button
                type="button"
                onClick={() => onToggle(segment)}
                aria-label={`${isPlaying ? 'Pause' : 'Play'} question ${
                  segment.question_number
                } recording`}
                aria-pressed={isPlaying}
              >
                {isPlaying ? (
                  <Pause size={20} aria-hidden="true" />
                ) : (
                  <Play size={20} aria-hidden="true" />
                )}{' '}
                {isPlaying ? 'Pause' : 'Play'}
              </button>
            </li>
          );
        })}
      </ul>
    </details>
  );
}

export function SessionReportPage({ sessionId }: { sessionId: string }) {
  const { session, failed, retry, playingId, toggleRecording } = useSessionReport(sessionId);

  if (failed) return <ReportError onRetry={retry} />;
  if (!session) return <ReportLoading />;
  if (!session.summary) return <StillOpen session={session} />;

  const summary = session.summary;
  const total = summary.total_questions;
  const complete = summary.completed_questions;
  const pending = Math.max(total - complete, 0);
  const isEmpty =
    complete === 0 && summary.questions.every((question) => question.landed.length === 0);
  const recordings = listenBackSegments(session);

  return (
    <div className="ink-page ink-report-page">
      <HomeLink />
      <ReportHead session={session} complete={complete} total={total} />
      {isEmpty ? (
        <>
          <p className="ink-report-summary">You ended before the first answer.</p>
          <p className="ink-report-state-body">
            Nothing is lost. Start again when you are ready.
          </p>
          <div className="ink-report-actions">
            <ChapterReciteLink to={sessionRecitePath(session)}>
              {session.chapter ? `Start: Question 1 of ${total}` : 'Start a new review'}
            </ChapterReciteLink>
            <Link to="/home" className="ink-link">
              Back to home
            </Link>
          </div>
        </>
      ) : (
        <>
          <p className="ink-report-summary">{summaryLine(complete, pending, total)}</p>
          {summary.next_step && (
            <p className="ink-report-next">Next: {summary.next_step}</p>
          )}
          <ReportRows summary={summary} chapterId={session.chapter?.id ?? null} />
        </>
      )}
      <ListenBack recordings={recordings} playingId={playingId} onToggle={toggleRecording} />
      {!isEmpty && (
        <div className="ink-report-actions">
          <ChapterReciteLink to={sessionRecitePath(session)}>
            {!session.chapter
              ? 'Start a new review'
              : pending > 0
                ? 'Practise the chapter again'
                : 'Recite it again'}
          </ChapterReciteLink>
          <Link to="/home" className="ink-link">
            Back to home
          </Link>
        </div>
      )}
      <p className="ink-report-note">Your teacher can read this report.</p>
    </div>
  );
}
