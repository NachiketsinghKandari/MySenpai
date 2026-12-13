import { messageOf } from '../lib/errors';
import { useEffect, useRef, useState } from 'react';
import {
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  ChevronDown,
  CircleHelp,
  Clock3,
  Mic,
  Pause,
  Play,
  Sprout,
  Target,
} from 'lucide-react';
import { Link } from '../lib/router';
import { sessionRequest, withAudioToken, REVIEW_CHAPTER_ID, type ApiAudioSegment, type ApiSession, type RecitationSummary } from '../lib/api';
import { useUiCopy } from '../lib/useUiCopy';
import { TUTOR_NAME } from '../lib/tutor';
import { formatDateTimeIST } from '../lib/time';
import { plural } from '../lib/plural';

function friendlyDate(iso?: string | null): string {
  return formatDateTimeIST(iso);
}

function recordingLength(ms?: number | null): string {
  const seconds = Math.max(0, Math.round((ms ?? 0) / 1000));
  const minutes = Math.floor(seconds / 60);
  return `${minutes}:${String(seconds % 60).padStart(2, '0')}`;
}

function recordsLength(seconds: number): string {
  const minutes = Math.floor(seconds / 60);
  return minutes > 0 ? `${minutes} min ${seconds % 60} s` : `${seconds} s`;
}

/** The personal-best line: this session against the student's own history. */
function ReportRecords({ summary, isReview }: { summary: RecitationSummary; isReview: boolean }) {
  const records = summary.records;
  if (!records || records.previous_fastest_seconds === null) return null;
  const scope = isReview ? 'for the mixed review' : 'of this chapter';
  return (
    <p className="summary-records" data-testid="report-records">
      {records.is_fastest ? (
        <>New personal best {scope} — {recordsLength(records.duration_seconds)} (the old one: {recordsLength(records.previous_fastest_seconds)}).</>
      ) : (
        <>Your fastest {scope} is still {recordsLength(records.previous_fastest_seconds)}; this one took {recordsLength(records.duration_seconds)}.</>
      )}
      {records.previous_most_exact !== null && (
        <>
          {' '}{records.is_most_exact
            ? `You said ${records.points_exact} points exactly — your most so far.`
            : `Your most is still ${records.previous_most_exact} points said exactly; this one: ${records.points_exact}.`}
        </>
      )}
    </p>
  );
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
      <section className="page narrow-page centered-empty">
        <span className="empty-illustration" aria-hidden="true">
          <Sprout size={38} />
        </span>
        <h1>We could not open that summary</h1>
        <p className="muted">{error}</p>
        <Link to="/" className="button button-primary">
          {uiCopy.backHome}
        </Link>
      </section>
    );
  }

  if (!session) {
    return (
      <div className="page summary-page summary-loading">
        <div className="skeleton skeleton-title" />
        <div className="skeleton skeleton-line" />
        <div className="skeleton skeleton-card" />
      </div>
    );
  }

  const summary = session.summary;
  // A review session reports as the synthesized mixed-review card; its links
  // go back to the review flow, never to a chapter page.
  const isReview = session.chapter.id === REVIEW_CHAPTER_ID;
  if (!summary) {
    return (
      <section className="page narrow-page centered-empty">
        <span className="empty-illustration" aria-hidden="true">
          <Mic size={38} />
        </span>
        <h1>This practice is still open</h1>
        <p className="muted">
          Finish the conversation with {TUTOR_NAME} and the summary will appear here.
        </p>
        <Link to={`/recite/${session.chapter.id}?session=${session.session_id}`} className="button button-primary">
          Continue practice <ArrowRight size={17} />
        </Link>
        <Link to="/" className="text-link">
          <ArrowLeft size={15} /> {uiCopy.backHome}
        </Link>
      </section>
    );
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

  // A weak point is a label on one question. Carry the question id so the chip
  // can open the reading page at that answer, not just the chapter top.
  const weakSpotTargets = new Map<string, string>();
  const chunkTextByLabel = new Map<string, string>();
  for (const question of summary.questions) {
    for (const chunk of question.chunks ?? []) {
      chunkTextByLabel.set(chunk.label, chunk.text);
    }
    for (const label of question.missing) {
      if (!weakSpotTargets.has(label)) {
        weakSpotTargets.set(label, question.question_id);
      }
    }
  }

  return (
    <div className="page summary-page">
      <Link to="/" className="back-link">
        <ArrowLeft size={17} /> {uiCopy.backHome}
      </Link>

      <section className="summary-hero">
        <div className="summary-hero-copy">
          <p className="eyebrow">
            Practice summary · {friendlyDate(session.completed_at)}
          </p>
          <h1>
            {summary.completed_questions === summary.total_questions ? (
              <>
                You recited the whole{' '}
                <span className="highlighter">{isReview ? 'review.' : 'chapter.'}</span>
              </>
            ) : summary.completed_questions > 0 ? (
              <>
                A <span className="highlighter">strong start</span>, not the whole chapter.
              </>
            ) : (
              <>
                You made a <span className="highlighter">start.</span>
              </>
            )}
          </h1>
          <p className="page-lead">Here is what landed, and what to try next.</p>
          <ReportRecords summary={summary} isReview={isReview} />
          <div className="summary-meta">
            <span>
              <CheckCircle2 size={16} /> {summary.completed_questions} of {summary.total_questions} questions answered
            </span>
            <span>
              <Clock3 size={16} /> {session.xp_earned} XP
            </span>
            <span>
              <Mic size={16} /> {session.chapter.title}
            </span>
          </div>
        </div>
        <div
          className="summary-badge"
          aria-label={`${summary.completed_questions} of ${summary.total_questions} questions answered`}
        >
          <span className="summary-badge-ring" aria-hidden="true" />
          <span className="summary-badge-score">
            <strong>{summary.completed_questions}</strong>
            <span>of {summary.total_questions}</span>
          </span>
          <small>questions answered</small>
        </div>
      </section>

      <section className="summary-next-card">
        <div className="summary-next-icon">
          <Target size={24} />
        </div>
        <div>
          <p className="eyebrow">Next step</p>
          <h2>{summary.next_step}</h2>
          {summary.completed_questions < 2 && (
            <p className="muted">
              One answer, said out loud, is enough for today.
            </p>
          )}
        </div>
        <Link to={`/recite/${session.chapter.id}`} className="button button-primary">
          {isReview ? 'Start review practice' : 'Start chapter practice'} <ArrowRight size={17} />
        </Link>
      </section>

      <div className="summary-grid">
        <section className="summary-card">
          <div className="summary-card-head">
            <span className="summary-icon tone-teal">
              <CheckCircle2 size={20} />
            </span>
            <div>
              <p className="eyebrow">What landed</p>
              <h2>{summary.strengths.length} {plural(summary.strengths.length, 'point')} said exactly</h2>
            </div>
          </div>
          {summary.strengths.length ? (
            <div className="summary-chips">
              {summary.strengths.map((item) => (
                <span key={item} className="summary-chip is-landed">
                  <CheckCircle2 size={14} /> {chunkTextByLabel.get(item) ?? item}
                </span>
              ))}
            </div>
          ) : (
            <p className="muted">You started the conversation. That is the first real step.</p>
          )}
        </section>

        <section className="summary-card">
          <div className="summary-card-head">
            <span className="summary-icon tone-amber">
              <Sprout size={20} />
            </span>
            <div>
              <p className="eyebrow">To practise next</p>
              <h2>{summary.grow.length ? 'Points to practise' : 'Keep going'}</h2>
            </div>
          </div>
          {summary.grow.length ? (
            <div className="summary-chips">
              {summary.grow.slice(0, 6).map((item) => {
                const target = weakSpotTargets.get(item);
                return target && !isReview ? (
                  <Link
                    key={item}
                    to={`/learn/${session.chapter.id}?q=${encodeURIComponent(target)}`}
                    className="summary-chip is-link"
                  >
                    {chunkTextByLabel.get(item) ?? item}
                  </Link>
                ) : (
                  <span key={item} className="summary-chip">
                    {chunkTextByLabel.get(item) ?? item}
                  </span>
                );
              })}
            </div>
          ) : (
            <p className="muted">Say each answer once on your own. That is how the points become yours.</p>
          )}
        </section>
      </div>

      {recordings.length > 0 && (
        <details className="summary-listen">
          <summary>
            <span className="summary-listen-copy">
              <span className="summary-listen-title">Listen back, question by question</span>
              <span className="summary-listen-meta">
                {recordings.length} {plural(recordings.length, 'recording')}. Tara and you
                in each.
              </span>
            </span>
            <ChevronDown className="summary-listen-chevron" size={18} aria-hidden="true" />
          </summary>
          <div className="summary-listen-scroll">
            <ul className="summary-listen-list">
              {recordings.map((segment) => {
                const isPlaying = playingId === segment.id;
                return (
                  <li key={segment.id}>
                    <span className="summary-listen-number">Question {segment.question_number}</span>
                    <span className="summary-listen-duration">
                      {recordingLength(segment.duration_ms)}
                    </span>
                    <button
                      type="button"
                      className={`summary-listen-play${isPlaying ? ' is-playing' : ''}`}
                      onClick={() => toggleRecording(segment)}
                      aria-label={`${isPlaying ? 'Pause' : 'Play'} question ${segment.question_number} recording`}
                      aria-pressed={isPlaying}
                    >
                      {isPlaying ? <Pause size={16} /> : <Play size={16} />}
                    </button>
                  </li>
                );
              })}
            </ul>
          </div>
        </details>
      )}

      <details className="summary-question-list">
        <summary className="summary-section-head summary-question-head">
          <div>
            <p className="eyebrow">Question by question</p>
            <h2>What you explained</h2>
          </div>
          <span className="summary-section-toggle">
            <span className="soft-note">
              {summary.questions.length} {plural(summary.questions.length, 'question')}
            </span>
            <ChevronDown size={18} aria-hidden="true" />
          </span>
        </summary>
        <div
          className="summary-question-scroll"
          tabIndex={0}
          role="region"
          aria-label="Question by question answers"
        >
          {summary.questions.map((question, index) => (
            <article key={question.question_id} className={`summary-question ${question.complete ? 'is-complete' : ''}`}>
              <span className="summary-question-number">{question.complete ? <CheckCircle2 size={18} /> : index + 1}</span>
              <div className="summary-question-body">
                <h3>{question.prompt}</h3>
                <div className="summary-question-grid">
                  <div>
                    <p className="eyebrow">Landed</p>
                    {question.landed.length ? (
                      <div className="summary-chips">
                        {question.landed.map((item) => (
                          <span key={item} className="summary-chip is-landed">
                            {chunkTextByLabel.get(item) ?? item}
                          </span>
                        ))}
                      </div>
                    ) : (
                      <p className="muted small-copy">Nothing yet. That is okay.</p>
                    )}
                  </div>
                  <div>
                    <p className="eyebrow">To practise</p>
                    {question.missing.length ? (
                      <div className="summary-chips">
                        {question.missing.map((item) => (
                          <Link
                            key={item}
                            to={
                              isReview
                                ? '/recite/review'
                                : `/learn/${session.chapter.id}?q=${encodeURIComponent(question.question_id)}`
                            }
                            className="summary-chip is-link"
                          >
                            {chunkTextByLabel.get(item) ?? item}
                          </Link>
                        ))}
                      </div>
                    ) : (
                      <p className="muted small-copy">You covered this question.</p>
                    )}
                  </div>
                </div>
                {question.follow_up && (
                  <p className="summary-followup">
                    <CircleHelp size={15} /> Try this follow-up next time: {question.follow_up}
                  </p>
                )}
              </div>
            </article>
          ))}
        </div>
      </details>

      <div className="summary-actions">
        <Link to={`/recite/${session.chapter.id}`} className="button button-primary button-large">
          <Mic size={19} /> Recite it again <ArrowRight size={18} />
        </Link>
        <Link to="/" className="button button-secondary button-large">
          {uiCopy.backHome}
        </Link>
      </div>
    </div>
  );
}
