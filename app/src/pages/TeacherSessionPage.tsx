import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { ArrowLeft, ChevronDown } from 'lucide-react';
import {
  teacherSessionRequest,
  withAudioToken,
  type TeacherSessionDetail,
  type TeacherTurn,
} from '../lib/api';
import { Link } from '../lib/router';
import { StudioError, StudioLoading } from '../components/StudioBits';
import {
  formatClockIST,
  formatDateTimeIST,
  formatDuration,
} from '../lib/time';
import { plural } from '../lib/plural';

const SPEEDS = [1, 1.5, 2];

function speakerName(turn: TeacherTurn, studentName: string): string {
  if (turn.speaker === 'student') return studentName;
  if (turn.speaker === 'assistant') return 'Senpai';
  return 'System';
}

function pauseLabel(ms?: number | null): string | null {
  if (!ms || ms < 3000) return null;
  return `Paused ${formatDuration(ms)}`;
}

function TurnLine({ turn, studentName }: { turn: TeacherTurn; studentName: string }) {
  const pause = pauseLabel(turn.pause_before_ms);
  return (
    <li className={`studio-turn is-${turn.speaker}`}>
      <div className="studio-turn-meta">
        <strong>{speakerName(turn, studentName)}</strong>
        {turn.at && <span>{formatClockIST(turn.at)}</span>}
        {pause && <span className="studio-turn-pause">{pause}</span>}
      </div>
      {turn.question && turn.question !== turn.text && (
        <p className="studio-turn-question">{turn.question}</p>
      )}
      <p className="studio-turn-text">{turn.text}</p>
    </li>
  );
}

export function TeacherSessionPage({ sessionId }: { sessionId: string }) {
  const [detail, setDetail] = useState<TeacherSessionDetail | null>(null);
  const [loadFailed, setLoadFailed] = useState(false);
  const [speed, setSpeed] = useState(1);
  const [segment, setSegment] = useState(0);
  const audioRef = useRef<HTMLAudioElement>(null);

  const load = useCallback(async () => {
    setLoadFailed(false);
    try {
      setDetail(await teacherSessionRequest(sessionId));
    } catch {
      setLoadFailed(true);
    }
  }, [sessionId]);

  useEffect(() => {
    void load();
  }, [load]);

  const turnsByQuestion = useMemo(() => {
    const map = new Map<string, TeacherTurn[]>();
    for (const turn of detail?.turns ?? []) {
      if (!turn.question_id || turn.speaker === 'system') continue;
      const list = map.get(turn.question_id);
      if (list) list.push(turn);
      else map.set(turn.question_id, [turn]);
    }
    return map;
  }, [detail]);

  useEffect(() => {
    if (audioRef.current) audioRef.current.playbackRate = speed;
  }, [speed, segment, detail]);

  function chooseSpeed(value: number) {
    setSpeed(value);
    if (audioRef.current) {
      audioRef.current.playbackRate = value;
    }
  }

  if (loadFailed) {
    return (
      <StudioError
        title="This recitation did not load"
        message="Try again."
        backTo="/teacher"
        backLabel="Back to studio"
        onRetry={() => void load()}
      />
    );
  }

  if (!detail) return <StudioLoading label="Opening the recitation" />;

  const { session, summary, progress, turns, audio } = detail;
  // Internal system turns ("Read-back cap reached.") belong in the stored
  // transcript, not in the teacher's reading view.
  const visibleTurns = turns.filter((turn) => turn.speaker !== 'system');
  const activeAudio = audio[segment];
  const duration = audio.reduce((total, part) => total + part.duration_ms, 0);
  const mixOnly = audio.length > 0 && audio.every((part) => part.track === 'mix');
  const landedTotal = progress.reduce((total, item) => total + item.landed.length, 0);
  const pointsTotal = progress.reduce(
    (total, item) => total + item.landed.length + item.missing.length,
    0,
  );
  const isReview = session.kind === 'review';
  const headTitle = session.chapter_title ?? (isReview ? 'Spaced review' : '');

  return (
    <div className="page studio-page studio-review-page teacher-session-page">
      <Link to={`/teacher/students/${session.student_id}`} className="back-link">
        <ArrowLeft size={17} aria-hidden="true" /> {session.student_name}
      </Link>

      <header className="studio-review-head">
        <div>
          <p className="learn-kicker">Recitation, {formatDateTimeIST(session.started_at)}</p>
          <h1>{headTitle}</h1>
          {isReview && <span className="studio-review-tag">Senpai recommended</span>}
          <p className="studio-facts">
            <span>{session.student_name}</span>
            {session.classroom_name && <span>{session.classroom_name}</span>}
            <span>
              {session.completed_questions} of {session.total_questions} questions
            </span>
            {duration > 0 && <span>{formatDuration(duration)}</span>}
          </p>
        </div>
        {session.status === 'active' && (
          <span className="studio-tag is-open">Still in progress</span>
        )}
      </header>

      <div className="teacher-session-layout">
        <div className="teacher-session-main">
          {summary && (
            <section className="teacher-summary-sheet" aria-labelledby="summary-heading">
              <h2 id="summary-heading">{summary.headline}</h2>
              <div className="teacher-summary-group">
                <p className="studio-mini-heading">Complete</p>
                {summary.strengths.length ? (
                  <div className="studio-chip-row">
                    {summary.strengths.map((item) => (
                      <span key={item} className="studio-chip is-landed">
                        {item}
                      </span>
                    ))}
                  </div>
                ) : (
                  <p className="muted">No point landed in this session yet.</p>
                )}
              </div>
              <div className="teacher-summary-group">
                <p className="studio-mini-heading">One more pass</p>
                {summary.grow.length ? (
                  <div className="studio-chip-row">
                    {summary.grow.slice(0, 18).map((item) => (
                      <span key={item} className="studio-chip">
                        {item}
                      </span>
                    ))}
                  </div>
                ) : (
                  <p className="muted">Every point in this chapter landed.</p>
                )}
              </div>
              {pointsTotal > 0 && (
                <p className="teacher-summary-score">
                  Key points {landedTotal} of {pointsTotal}
                </p>
              )}
              <p className="studio-next-step">
                <strong>Next step:</strong> {summary.next_step}
              </p>
            </section>
          )}

          <section className="studio-player" aria-labelledby="player-heading">
            <div className="studio-player-head">
              <h2 id="player-heading">Recording</h2>
              {audio.length > 0 && (
                <span className="soft-note">
                  {audio.length} {plural(audio.length, mixOnly ? 'question' : 'part')},{' '}
                  {formatDuration(duration)}
                </span>
              )}
              {audio.length > 0 && (
                <div className="studio-speed" role="group" aria-label="Playback speed">
                  {SPEEDS.map((value) => (
                    <button
                      key={value}
                      type="button"
                      className={`studio-speed-button ${speed === value ? 'is-on' : ''}`}
                      aria-pressed={speed === value}
                      onClick={() => chooseSpeed(value)}
                    >
                      {value}×
                    </button>
                  ))}
                </div>
              )}
            </div>

            {activeAudio ? (
              <>
                <audio
                  key={activeAudio.id}
                  ref={audioRef}
                  className="studio-audio"
                  controls
                  preload="none"
                  src={withAudioToken(activeAudio.url) ?? undefined}
                  aria-label={`Recording of ${session.student_name} reciting ${headTitle}`}
                />
                {audio.length > 1 && (
                  <div className="studio-segments" aria-label="Recording parts">
                    {audio.map((part, index) => (
                      <button
                        key={part.id}
                        type="button"
                        className={`studio-segment ${index === segment ? 'is-on' : ''}`}
                        aria-pressed={index === segment}
                        onClick={() => setSegment(index)}
                      >
                        {part.label ?? `Part ${index + 1}`}
                        <span>{formatDuration(part.duration_ms)}</span>
                      </button>
                    ))}
                  </div>
                )}
              </>
            ) : (
              <p className="studio-empty">No recording was saved for this session.</p>
            )}
          </section>
        </div>

        <div className="teacher-session-side">
          {progress.length > 0 && (
            <section className="studio-section" aria-labelledby="questions-heading">
              <div className="studio-section-head">
                <h2 id="questions-heading">
                  Question by question{' '}
                  <span className="soft-note">
                    {progress.filter((item) => item.complete).length} of {progress.length}{' '}
                    complete
                  </span>
                </h2>
              </div>
              <div className="studio-question-list">
                {progress.map((item, index) => {
                  const questionTurns = turnsByQuestion.get(item.question_id) ?? [];
                  const itemTotal = item.landed.length + item.missing.length;
                  return (
                    <details
                      key={item.question_id}
                      className={`studio-question ${item.complete ? 'is-done' : ''}`}
                      open={index === 0}
                    >
                      <summary>
                        <span className="studio-question-number">{item.number}</span>
                        <span className="studio-question-prompt">{item.prompt}</span>
                        <span
                          className={
                            item.complete
                              ? 'studio-question-status is-complete'
                              : 'studio-question-status'
                          }
                        >
                          {item.complete
                            ? 'Complete'
                            : `${item.landed.length} of ${itemTotal} key points`}
                        </span>
                      </summary>
                      <div className="studio-question-body">
                        <div>
                          <p className="studio-mini-heading">Landed</p>
                          {item.landed.length ? (
                            <div className="studio-chip-row">
                              {item.landed.map((label) => (
                                <span key={label} className="studio-chip is-landed">
                                  {label}
                                </span>
                              ))}
                            </div>
                          ) : (
                            <p className="muted">Nothing landed for this question.</p>
                          )}
                        </div>
                        <div>
                          <p className="studio-mini-heading">Still missing</p>
                          {item.missing.length ? (
                            <div className="studio-chip-row">
                              {item.missing.map((label) => (
                                <span key={label} className="studio-chip">
                                  {label}
                                </span>
                              ))}
                            </div>
                          ) : (
                            <p className="muted">No missing point.</p>
                          )}
                        </div>
                        {item.attempts > 0 && (
                          <p className="studio-question-attempts">
                            {item.attempts} {plural(item.attempts, 'attempt')}
                          </p>
                        )}
                        <div className="studio-question-transcript">
                          <p className="studio-mini-heading">Transcript</p>
                          {questionTurns.length ? (
                            <ol className="studio-question-turns">
                              {questionTurns.map((turn) => (
                                <li
                                  key={turn.id}
                                  className={`studio-question-turn is-${turn.speaker}`}
                                >
                                  <span className="studio-question-turn-head">
                                    <strong>
                                      {speakerName(turn, session.student_name)}
                                    </strong>
                                    {turn.at && <span>{formatClockIST(turn.at)}</span>}
                                  </span>
                                  <span className="studio-question-turn-text">{turn.text}</span>
                                </li>
                              ))}
                            </ol>
                          ) : (
                            <p className="muted">
                              No transcript lines were saved for this question.
                            </p>
                          )}
                        </div>
                      </div>
                    </details>
                  );
                })}
              </div>
            </section>
          )}

          <details className="studio-fold studio-transcript-fold">
            <summary className="studio-fold-summary">
              <span className="studio-fold-title">Full transcript</span>
              <span className="studio-fold-meta">
                {visibleTurns.length} {plural(visibleTurns.length, 'line')}
                <ChevronDown
                  size={18}
                  className="studio-fold-chevron"
                  aria-hidden="true"
                />
              </span>
            </summary>
            {visibleTurns.length === 0 ? (
              <p className="studio-empty">
                {audio.length > 0
                  ? 'No transcript was saved. The recording is still here.'
                  : 'No transcript was saved for this session.'}
              </p>
            ) : (
              <div className="studio-transcript-scroll" tabIndex={0}>
                <ol className="studio-transcript">
                  {visibleTurns.map((turn) => (
                    <TurnLine key={turn.id} turn={turn} studentName={session.student_name} />
                  ))}
                </ol>
              </div>
            )}
          </details>
        </div>
      </div>
    </div>
  );
}
