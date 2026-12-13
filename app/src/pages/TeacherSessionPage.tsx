import { messageOf } from '../lib/errors';
import { useEffect, useMemo, useRef, useState } from 'react';
import {
  ArrowLeft,
  CheckCircle2,
  ChevronDown,
  Clock3,
  FileText,
  Headphones,
  Mic,
} from 'lucide-react';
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

const SPEEDS = [1, 1.5, 2];

function speakerName(turn: TeacherTurn, studentName: string): string {
  if (turn.speaker === 'student') return studentName;
  if (turn.speaker === 'assistant') return 'Tara';
  return 'System';
}

function pauseLabel(ms?: number | null): string | null {
  if (!ms || ms < 3000) return null;
  return `Paused ${formatDuration(ms)}`;
}

export function TeacherSessionPage({ sessionId }: { sessionId: string }) {
  const [detail, setDetail] = useState<TeacherSessionDetail | null>(null);
  const [error, setError] = useState('');
  const [speed, setSpeed] = useState(1);
  const [segment, setSegment] = useState(0);
  const audioRef = useRef<HTMLAudioElement>(null);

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
    let cancelled = false;
    teacherSessionRequest(sessionId)
      .then((result) => {
        if (!cancelled) setDetail(result);
      })
      .catch((err) => {
        if (!cancelled) {
          setError(messageOf(err, 'Could not open the recitation.'));
        }
      });
    return () => {
      cancelled = true;
    };
  }, [sessionId]);

  useEffect(() => {
    if (audioRef.current) audioRef.current.playbackRate = speed;
  }, [speed, segment, detail]);

  function chooseSpeed(value: number) {
    setSpeed(value);
    if (audioRef.current) {
      audioRef.current.playbackRate = value;
    }
  }

  if (error) {
    return (
      <StudioError
        title="That recitation is not here"
        message={error}
        backTo="/teacher"
        backLabel="Back to studio"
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

  return (
    <div className="page studio-page studio-review-page">
      <Link
        to={`/teacher/students/${session.student_id}`}
        className="back-link"
      >
        <ArrowLeft size={17} aria-hidden="true" /> {session.student_name}
      </Link>

      <header className="studio-review-head">
        <div>
          <p className="eyebrow">
            Recitation, {formatDateTimeIST(session.started_at)}
          </p>
          <h1>{session.chapter_title}</h1>
          <p className="studio-facts">
            {session.student_name}
            {session.classroom_name ? `, ${session.classroom_name}` : ''},{' '}
            {session.completed_questions} of {session.total_questions} questions
            answered
          </p>
        </div>
        {session.status === 'active' && (
          <span className="studio-tag is-open">Still in progress</span>
        )}
      </header>

      <section className="studio-player" aria-labelledby="player-heading">
        <div className="studio-player-head">
          <h2 id="player-heading">
            <Headphones size={19} aria-hidden="true" /> Recording
          </h2>
          {audio.length > 0 && (
            <span className="soft-note">
              {audio.length} {mixOnly ? 'question' : 'part'}
              {audio.length === 1 ? '' : 's'}, {formatDuration(duration)}
            </span>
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
              aria-label={`Recording of ${session.student_name} reciting ${session.chapter_title}`}
            />
            <div className="studio-player-controls">
              <div className="studio-speed" role="group" aria-label="Playback speed">
                <span>Speed</span>
                {SPEEDS.map((value) => (
                  <button
                    key={value}
                    type="button"
                    className={`studio-speed-button ${
                      speed === value ? 'is-on' : ''
                    }`}
                    aria-pressed={speed === value}
                    onClick={() => chooseSpeed(value)}
                  >
                    {value}×
                  </button>
                ))}
              </div>
              {audio.length > 1 && (
                <div className="studio-segments" aria-label="Recording parts">
                  {audio.map((part, index) => (
                    <button
                      key={part.id}
                      type="button"
                      className={`studio-segment ${
                        index === segment ? 'is-on' : ''
                      }`}
                      aria-pressed={index === segment}
                      onClick={() => setSegment(index)}
                    >
                      {part.label ?? `Part ${index + 1}`}
                      <span>{formatDuration(part.duration_ms)}</span>
                    </button>
                  ))}
                </div>
              )}
            </div>
          </>
        ) : (
          <p className="studio-empty">
            No recording was saved for this session.
          </p>
        )}
      </section>

      <details className="studio-fold studio-transcript-fold">
        <summary className="studio-fold-summary">
          <span className="studio-fold-title">
            <FileText size={19} aria-hidden="true" /> Full transcript
          </span>
          <span className="studio-fold-meta">
            {visibleTurns.length} line{visibleTurns.length === 1 ? '' : 's'}
            <ChevronDown
              size={18}
              className="studio-fold-chevron"
              aria-hidden="true"
            />
          </span>
        </summary>
        {visibleTurns.length === 0 ? (
          <p className="studio-empty">
            No transcript was saved for this session.
          </p>
        ) : (
          <div className="studio-transcript-scroll" tabIndex={0}>
            <ol className="studio-transcript">
              {visibleTurns.map((turn) => {
                const pause = pauseLabel(turn.pause_before_ms);
                return (
                  <li
                    key={turn.id}
                    className={`studio-turn is-${turn.speaker}`}
                  >
                    <div className="studio-turn-meta">
                      <strong>{speakerName(turn, session.student_name)}</strong>
                      <span>
                        <Clock3 size={13} aria-hidden="true" />
                        {formatClockIST(turn.at)}
                      </span>
                      {pause && (
                        <span className="studio-turn-pause">{pause}</span>
                      )}
                    </div>
                    {turn.question && turn.question !== turn.text && (
                      <p className="studio-turn-question">{turn.question}</p>
                    )}
                    <p className="studio-turn-text">{turn.text}</p>
                  </li>
                );
              })}
            </ol>
          </div>
        )}
      </details>

      {summary && (
        <details className="studio-fold studio-summary-fold">
          <summary className="studio-fold-summary">
            <span className="studio-fold-title">Session summary</span>
            <span className="studio-fold-meta">
              {session.completed_questions} of {session.total_questions}{' '}
              questions
              <ChevronDown
                size={18}
                className="studio-fold-chevron"
                aria-hidden="true"
              />
            </span>
          </summary>
          <div className="studio-fold-body studio-fold-scroll" tabIndex={0}>
            <div className="studio-note-grid">
              <div>
                <p className="studio-mini-heading">Landed</p>
                {summary.strengths.length ? (
                  <div className="studio-chip-row">
                    {summary.strengths.map((item) => (
                      <span key={item} className="studio-chip is-landed">
                        <CheckCircle2 size={13} aria-hidden="true" /> {item}
                      </span>
                    ))}
                  </div>
                ) : (
                  <p className="muted">No point landed in this session yet.</p>
                )}
              </div>
              <div>
                <p className="studio-mini-heading">To revisit</p>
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
            </div>
            <p className="studio-next-step">
              <strong>Next step for {session.student_name}:</strong>{' '}
              {summary.next_step}
            </p>
          </div>
        </details>
      )}

      {progress.length > 0 && (
        <section className="studio-section" aria-labelledby="questions-heading">
          <div className="studio-section-head">
            <h2 id="questions-heading">
              <Mic size={19} aria-hidden="true" /> Question by question
            </h2>
            <span className="soft-note">
              {progress.filter((item) => item.complete).length} of{' '}
              {progress.length} complete
            </span>
          </div>
          <div className="studio-question-list">
            {progress.map((item) => {
              const questionTurns =
                turnsByQuestion.get(item.question_id) ?? [];
              return (
                <details
                  key={item.question_id}
                  className={`studio-question ${item.complete ? 'is-done' : ''}`}
                >
                  <summary>
                    <span className="studio-question-number">
                      {item.complete ? (
                        <CheckCircle2 size={17} aria-hidden="true" />
                      ) : (
                        item.number
                      )}
                    </span>
                    <span className="studio-question-prompt">{item.prompt}</span>
                    <span className="studio-question-status">
                      {item.complete
                        ? 'Complete'
                        : `${item.landed.length} point${
                            item.landed.length === 1 ? '' : 's'
                          }`}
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
                        <p className="muted">
                          Nothing landed for this question.
                        </p>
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
                        {item.attempts} attempt{item.attempts === 1 ? '' : 's'}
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
                                <span>{formatClockIST(turn.at)}</span>
                              </span>
                              <span className="studio-question-turn-text">
                                {turn.text}
                              </span>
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

    </div>
  );
}
