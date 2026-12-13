import { messageOf } from '../lib/errors';
import { useEffect, useRef, useState } from 'react';
import { ArrowLeft, ArrowRight, ChevronDown, Mic, Pause, Play } from 'lucide-react';
import { Link } from '../lib/router';
import { sessionRequest, withAudioToken, type ApiAudioSegment, type ApiSession } from '../lib/api';
import { useUiCopy } from '../lib/useUiCopy';
import { TUTOR_NAME } from '../lib/tutor';
import { formatDateIST, formatDateTimeIST } from '../lib/time';

function friendlyDate(iso?: string | null): string {
  return formatDateTimeIST(iso);
}

function recordingLength(ms?: number | null): string {
  const seconds = Math.max(0, Math.round((ms ?? 0) / 1000));
  const minutes = Math.floor(seconds / 60);
  return `${minutes}:${String(seconds % 60).padStart(2, '0')}`;
}

export function SessionReportPage({ sessionId }: { sessionId: string }) {
  const [session, setSession] = useState<ApiSession | null>(null);
  const [error, setError] = useState('');
  const [playingId, setPlayingId] = useState<string | null>(null);
  const uiCopy = useUiCopy();
  const playerRef = useRef<HTMLAudioElement | null>(null);

  useEffect(() => {
    let cancelled = false;
    sessionRequest(sessionId)
      .then((result) => {
        if (!cancelled) setSession(result);
      })
      .catch((err) => {
        if (!cancelled) setError(messageOf(err, 'Could not open the summary.'));
      });
    return () => {
      cancelled = true;
    };
  }, [sessionId]);

  useEffect(() => {
    return () => {
      playerRef.current?.pause();
      playerRef.current = null;
    };
  }, []);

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

  if (error) {
    return (
      <div className="ink-page">
        <article className="ink-card ink-focus-card">
          <h1 className="ink-page-title">This report did not load</h1>
          <p className="ink-meta">{error}</p>
          <Link to="/" className="ink-primary">
            Back to home
          </Link>
        </article>
      </div>
    );
  }

  if (!session) {
    return (
      <div className="ink-page" aria-busy="true">
        <div className="skeleton skeleton-title" />
        <div className="skeleton skeleton-line" />
        <div className="skeleton skeleton-card" />
      </div>
    );
  }

  const summary = session.summary;
  if (!summary) {
    return (
      <div className="ink-page">
        <article className="ink-card ink-focus-card">
          <p className="ink-kicker">Practice still open</p>
          <h1 className="ink-page-title">This practice is still open</h1>
          <p className="ink-meta">
            Finish the conversation and the summary will appear here.
          </p>
          <Link
            to={`/recite/${session.chapter.id}?session=${session.session_id}`}
            className="ink-primary"
          >
            Continue practice <ArrowRight size={17} aria-hidden="true" />
          </Link>
          <Link to="/" className="ink-link">
            <ArrowLeft size={15} aria-hidden="true" /> Back home
          </Link>
        </article>
      </div>
    );
  }

  const total = summary.total_questions;
  const complete = summary.completed_questions;
  const pending = Math.max(total - complete, 0);
  const rows = [...summary.questions].sort(
    (a, b) => Number(a.complete) - Number(b.complete),
  );

  const chunkTextByLabel = new Map<string, string>();
  for (const question of summary.questions) {
    for (const chunk of question.chunks ?? []) {
      chunkTextByLabel.set(chunk.label, chunk.text);
    }
  }

  const recordings = session.audio_segments
    .filter(
      (segment) =>
        segment.track === 'mix' &&
        Boolean(segment.question_number) &&
        Boolean(segment.id) &&
        Boolean(segment.url),
    )
    .sort((a, b) => (a.question_number ?? 0) - (b.question_number ?? 0));

  const summaryLine =
    complete === total
      ? `All ${total} questions complete.`
      : complete === 0
        ? 'You ended before the first answer. Nothing is lost. Start again when you are ready.'
        : `${complete} question${complete === 1 ? '' : 's'} complete. ${pending} need${
            pending === 1 ? 's' : ''
          } one more pass.`;

  return (
    <div className="ink-page">
      <Link to="/" className="ink-link">
        <ArrowLeft size={15} aria-hidden="true" /> Home
      </Link>

      <header className="ink-report-head">
        <p className="ink-kicker">Practice summary · {formatDateIST(session.completed_at)}</p>
        <h1 className="ink-page-title">Your recitation</h1>
        <p className="ink-meta">
          {session.chapter.title} · {complete} of {total} answered
        </p>
      </header>

      <p className="ink-report-summary">{summaryLine}</p>
      {summary.next_step && (
        <p className="ink-meta">Next: {summary.next_step}</p>
      )}

      <ul className="ink-report-list">
        {rows.map((question) => {
          const questionNumber =
            summary.questions.findIndex((item) => item.question_id === question.question_id) + 1;
          const pointTotal = question.landed.length + question.missing.length;
          return (
            <li key={question.question_id}>
              <details className="ink-report-row">
                <summary>
                  <span
                    className={`ink-node ${question.complete ? 'is-complete' : 'is-partial'}`}
                    aria-hidden="true"
                  >
                    {questionNumber}
                  </span>
                  <span className="ink-report-row-copy">
                    <h3>{question.prompt}</h3>
                    <span
                      className={`ink-report-status ${
                        question.complete ? 'is-complete' : 'is-partial'
                      }`}
                    >
                      {question.complete ? 'Complete' : 'One more pass'}
                    </span>
                  </span>
                  <span className="ink-report-count">
                    {pointTotal > 0
                      ? `${question.landed.length} of ${pointTotal} points`
                      : 'No answer yet'}
                  </span>
                  <ChevronDown size={17} aria-hidden="true" />
                </summary>
                <div className="ink-report-detail">
                  <div>
                    <h4>Landed</h4>
                    {question.landed.length > 0 ? (
                      <ul className="ink-chip-row">
                        {question.landed.map((item) => (
                          <li key={item} className="ink-chip is-landed">
                            {chunkTextByLabel.get(item) ?? item}
                          </li>
                        ))}
                      </ul>
                    ) : (
                      <p className="ink-meta">Nothing yet. That is okay.</p>
                    )}
                  </div>
                  <div>
                    <h4>To practise</h4>
                    {question.missing.length > 0 ? (
                      <>
                        <ul className="ink-chip-row">
                          {question.missing.map((item) => (
                            <li key={item} className="ink-chip">
                              {chunkTextByLabel.get(item) ?? item}
                            </li>
                          ))}
                        </ul>
                        <Link
                          to={`/learn/${session.chapter.id}?q=${question.question_id}`}
                          className="ink-link"
                        >
                          Read the answer to question {questionNumber}
                        </Link>
                      </>
                    ) : (
                      <p className="ink-meta">You covered this question.</p>
                    )}
                  </div>
                  {question.follow_up && (
                    <p className="ink-followup">
                      Try this follow-up next time: {question.follow_up}
                    </p>
                  )}
                </div>
              </details>
            </li>
          );
        })}
      </ul>

      {recordings.length > 0 && (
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
                    onClick={() => toggleRecording(segment)}
                    aria-label={`${isPlaying ? 'Pause' : 'Play'} question ${
                      segment.question_number
                    } recording`}
                    aria-pressed={isPlaying}
                  >
                    {isPlaying ? (
                      <Pause size={16} aria-hidden="true" />
                    ) : (
                      <Play size={16} aria-hidden="true" />
                    )}{' '}
                    {isPlaying ? 'Pause' : 'Play'}
                  </button>
                </li>
              );
            })}
          </ul>
        </details>
      )}

      <div className="ink-report-actions">
        <Link to={`/recite/${session.chapter.id}`} className="ink-primary">
          <Mic size={17} aria-hidden="true" />
          {pending > 0
            ? `Practise the ${pending} pending question${pending === 1 ? '' : 's'}`
            : 'Recite it again'}
          <ArrowRight size={17} aria-hidden="true" />
        </Link>
        <Link to="/" className="ink-link">
          Back to home
        </Link>
      </div>

      <p className="ink-report-note">Your teacher can read this report.</p>
    </div>
  );
}
