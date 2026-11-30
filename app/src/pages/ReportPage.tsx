import { useMemo, useState } from 'react';
import type { CSSProperties } from 'react';
import {
  ArrowLeft,
  ArrowRight,
  BookOpen,
  Check,
  CheckCircle2,
  CircleHelp,
  Download,
  Flame,
  Lightbulb,
  Link2,
  Mic,
  RotateCcw,
  Share2,
  Sparkles,
  Sprout,
  Target,
  Trophy,
} from 'lucide-react';
import { Link, navigate } from '../lib/router';
import {
  createAttempt,
  getAttempt,
  getCurrentStudent,
  getMaterial,
  percent,
  useStore,
} from '../lib/store';
import { useToast } from '../components/Toast';
import { TaraAvatar } from '../components/TaraAvatar';
import type { AnswerRecord, Attempt, Material, Question } from '../types';

function verdictLabel(record: AnswerRecord | undefined): string {
  if (!record) return 'Not answered';
  if (record.verdict === 'correct') return 'Got it';
  if (record.verdict === 'partial') return 'Almost';
  return 'Needs a rethink';
}

function overallCopy(percentage: number, traps: number): { title: string; body: string; grade: string } {
  if (percentage >= 85) {
    return {
      grade: 'Strong understanding',
      title: 'You explained these ideas with confidence.',
      body: traps
        ? 'One small misconception is worth fixing so your understanding is fully clean.'
        : 'You used the science ideas clearly and in your own words. That is exactly what we want.',
    };
  }
  if (percentage >= 60) {
    return {
      grade: 'Growing well',
      title: 'You have the shape of the chapter.',
      body: 'A few key ideas are still loose. One focused practice round will make them much stronger.',
    };
  }
  if (percentage >= 35) {
    return {
      grade: 'A good start',
      title: 'Some important ideas are already there.',
      body: 'Do not try to memorise everything at once. Fix one idea, say it out loud, then add the next.',
    };
  }
  return {
    grade: 'Let’s build together',
    title: 'This is a starting point, not a verdict on you.',
    body: 'Read Tara’s notes once, then try just one question again. Every retry is real learning.',
  };
}

function buildShareText(attempt: Attempt, material: Material, studentName: string): string {
  const pct = percent(attempt.score, attempt.total);
  const lines = [
    `Oral Buddy report — ${studentName}`,
    `${material.title} · ${material.classLevel} ${material.subject}`,
    `Score: ${attempt.score}/${attempt.total} (${pct}%)`,
    '',
  ];
  material.questions.forEach((question, index) => {
    if (!attempt.questionIds.includes(question.id)) return;
    const record = attempt.answers.find((answer) => answer.questionId === question.id);
    lines.push(`${index + 1}. ${question.prompt.en} — ${record ? `${record.score}/10` : 'Not answered'}`);
  });
  return lines.join('\n');
}

export function ReportPage({ attemptId }: { attemptId: string }) {
  const store = useStore();
  const attempt = getAttempt(attemptId);
  const material = attempt ? getMaterial(attempt.materialId) : undefined;
  const student = getCurrentStudent();
  const toast = useToast();
  const [shareBusy, setShareBusy] = useState(false);
  const assignment = attempt?.assignmentId
    ? store.assignments.find((candidate) => candidate.id === attempt.assignmentId)
    : undefined;

  const report = useMemo(() => {
    if (!attempt || !material) return null;
    const questionRecords = attempt.questionIds
      .map((questionId) => material.questions.find((question) => question.id === questionId))
      .filter((question): question is Question => Boolean(question))
      .map((question, index) => ({
        question,
        index,
        record: attempt.answers.find((answer) => answer.questionId === question.id),
      }));
    const missedTopics = Array.from(
      new Set(
        questionRecords.flatMap(({ question, record }) =>
          question.keyPoints
            .filter((point) => !record || !record.landedPointIds.includes(point.id))
            .map((point) => point.label),
        ),
      ),
    );
    const weakQuestions = questionRecords.filter(
      ({ record }) => !record || record.verdict !== 'correct',
    );
    const trapCount = attempt.answers.reduce((sum, answer) => sum + answer.trapIds.length, 0);
    return { questionRecords, missedTopics, weakQuestions, trapCount };
  }, [attempt, material]);

  if (!attempt) {
    return (
      <section className="page narrow-page centered-empty">
        <span className="empty-illustration">🧾</span>
        <h1>That report is not here</h1>
        <p className="muted">It may belong to a demo reset. Start a new oral test to make a fresh one.</p>
        <Link to="/" className="button button-primary">
          Back home
        </Link>
      </section>
    );
  }

  if (!material || !report) {
    return (
      <section className="page narrow-page centered-empty">
        <h1>The chapter behind this report is missing</h1>
        <Link to="/" className="button button-primary">
          Back home
        </Link>
      </section>
    );
  }

  if (attempt.status === 'active') {
    return (
      <section className="page narrow-page centered-empty">
        <span className="empty-illustration">🎙️</span>
        <h1>This test is still open</h1>
        <p className="muted">Your report appears after you finish. Your answers are already saved.</p>
        <Link to={`/exam/${material.id}?attempt=${attempt.id}`} className="button button-primary">
          Continue the test <ArrowRight size={17} />
        </Link>
      </section>
    );
  }

  const pct = percent(attempt.score, attempt.total);
  const overall = overallCopy(pct, report.trapCount);
  const nextFocus = report.missedTopics[0] ?? 'Keep explaining in your own words';
  const reportDate = attempt.completedAt ?? attempt.startedAt;
  const scoreStyle = {
    '--score-angle': `${Math.max(4, pct * 3.6)}deg`,
  } as CSSProperties;

  function startWeakSpots() {
    if (!material) return;
    const ids = report!.weakQuestions.length
      ? report!.weakQuestions.map(({ question }) => question.id)
      : attempt!.questionIds;
    if (ids.length === 0) {
      toast('There is nothing to retake in this report.', 'info');
      return;
    }
    const nextAttempt = createAttempt(
      material!,
      ids,
      attempt!.language,
      attempt!.answerLanguage,
      attempt!.assignmentId ?? null,
    );
    navigate(`/exam/${material!.id}?attempt=${nextAttempt.id}`);
  }

  async function shareReport() {
    if (shareBusy) return;
    setShareBusy(true);
    const text = buildShareText(attempt!, material!, student.name);
    try {
      if (navigator.share) {
        await navigator.share({ title: `Oral Buddy report — ${material!.title}`, text });
        toast('Report shared.', 'success');
        return;
      }
      await copyText(text);
      toast('Report copied. You can paste it to a grown-up.', 'success');
    } catch (error) {
      if (error instanceof DOMException && error.name === 'AbortError') {
        toast('Sharing cancelled. Nothing else happened.', 'info');
      } else {
        try {
          await copyText(text);
          toast('Report copied to the clipboard instead.', 'info');
        } catch {
          toast('Sharing is not available here. Download the report instead.', 'error');
        }
      }
    } finally {
      setShareBusy(false);
    }
  }

  function downloadReport() {
    const text = buildShareText(attempt!, material!, student.name);
    const blob = new Blob([text], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement('a');
    anchor.href = url;
    anchor.download = `oral-buddy-${material!.title.toLowerCase().replace(/[^a-z0-9]+/g, '-')}-report.txt`;
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    toast('Report downloaded as a text file.', 'success');
  }

  return (
    <div className="page report-page">
      <Link to="/" className="back-link">
        <ArrowLeft size={17} /> Back home
      </Link>

      <section className="report-hero">
        <div className="report-hero-copy">
          <p className="eyebrow">
            <Sprout size={15} /> {assignment ? 'Assignment report' : 'Practice report'} ·{' '}
            {new Intl.DateTimeFormat('en-IN', { day: 'numeric', month: 'long', timeZone: 'Asia/Kolkata' }).format(new Date(reportDate))}
          </p>
          <h1>
            {student.name}&apos;s <span className="highlighter">answer story</span>
          </h1>
          <p className="report-lead">
            {overall.title} {overall.body}
          </p>
          <div className="report-tags">
            <span className="report-grade-tag">{overall.grade}</span>
            <span>{material.classLevel} · {material.subject}</span>
            {attempt.assignmentId ? (
              <span className="shared-browser-tag">Visible to Meera in this browser</span>
            ) : (
              <span>Practice</span>
            )}
          </div>
        </div>
        <div className="score-card">
          <div className="score-ring" style={scoreStyle}>
            <span className="score-ring-inner">
              <strong>{pct}%</strong>
              <small>{attempt.score} / {attempt.total}</small>
            </span>
          </div>
          <div className="score-caption">
            <span>
              {pct >= 85 ? <Trophy size={18} /> : pct >= 60 ? <Sparkles size={18} /> : <Flame size={18} />}
              {overall.grade}
            </span>
            <p>{material.title}</p>
          </div>
        </div>
      </section>

      <div className="report-grid">
        <section className="report-main">
          <div className="next-action-card">
            <span className="next-action-icon">
              <Target size={24} />
            </span>
            <div>
              <p className="eyebrow">Your one next step</p>
              <h2>Practise this idea first: {nextFocus}</h2>
              <p>
                Say it out loud in one sentence, then read Tara&apos;s notes and try the weak-spot
                questions. One action is enough for today.
              </p>
            </div>
            {report.weakQuestions.length > 0 ? (
              <button type="button" className="button button-amber" onClick={startWeakSpots}>
                <RotateCcw size={17} /> Practise {report.weakQuestions.length} weak spot
                {report.weakQuestions.length === 1 ? '' : 's'}
              </button>
            ) : (
              <button type="button" className="button button-secondary" onClick={startWeakSpots}>
                <Mic size={17} /> Retake the test
              </button>
            )}
          </div>

          <section className="report-questions" aria-labelledby="question-results-heading">
            <div className="report-section-heading">
              <div>
                <p className="eyebrow">Question by question</p>
                <h2 id="question-results-heading">What landed, and what to add</h2>
              </div>
              <span className="soft-note">
                {attempt.answers.length} of {attempt.questionIds.length} answered
              </span>
            </div>

            {report.questionRecords.map(({ question, index, record }) => (
              <article
                key={question.id}
                className={`report-question-card ${record ? `verdict-${record.verdict}` : 'verdict-skipped'}`}
              >
                <div className="report-question-top">
                  <span className="question-index">{index + 1}</span>
                  <div className="report-question-title">
                    <h3>{question.prompt.en}</h3>
                    <p className="muted">{question.expectedAnswer}</p>
                  </div>
                  <div className="question-result">
                    <span className={`verdict-pill verdict-pill-${record?.verdict ?? 'skipped'}`}>
                      {verdictLabel(record)}
                    </span>
                    <strong>{record ? `${record.score}/10` : '—'}</strong>
                  </div>
                </div>

                {record ? (
                  <>
                    <div className="said-block">
                      <span>You said</span>
                      <p>“{record.transcript}”</p>
                    </div>
                    {record.correction && (
                      <div className="report-correction">
                        <Lightbulb size={18} />
                        <div>
                          <strong>Fix this idea</strong>
                          <p>{record.correction}</p>
                        </div>
                      </div>
                    )}
                    <div className="report-points">
                      <div>
                        <h4>
                          <CheckCircle2 size={15} /> Landed
                        </h4>
                        {question.keyPoints.filter((point) => record.landedPointIds.includes(point.id)).length ? (
                          <ul>
                            {question.keyPoints
                              .filter((point) => record.landedPointIds.includes(point.id))
                              .map((point) => (
                                <li key={point.id}>
                                  <Check size={13} /> {point.label}
                                </li>
                              ))}
                          </ul>
                        ) : (
                          <p className="muted">Nothing landed yet.</p>
                        )}
                      </div>
                      <div>
                        <h4>
                          <CircleHelp size={15} /> To add
                        </h4>
                        {question.keyPoints.filter((point) => !record.landedPointIds.includes(point.id)).length ? (
                          <ul>
                            {question.keyPoints
                              .filter((point) => !record.landedPointIds.includes(point.id))
                              .map((point) => (
                                <li key={point.id}>
                                  <span className="tiny-dot" /> {point.label}
                                </li>
                              ))}
                          </ul>
                        ) : (
                          <p className="muted">You covered every key point.</p>
                        )}
                      </div>
                    </div>
                    {record.followUpAnswer && (
                      <div className="report-followup">
                        <Sparkles size={15} />
                        <span>
                          Bonus follow-up: “{record.followUpAnswer}” — not scored, nice extra thinking.
                        </span>
                      </div>
                    )}
                  </>
                ) : (
                  <div className="unanswered-block">
                    <BookOpen size={18} />
                    <span>Not answered this time. It stays open for your next try — no red cross.</span>
                  </div>
                )}
              </article>
            ))}
          </section>

          <div className="report-actions">
            <div>
              <p className="eyebrow">For a grown-up</p>
              <h2>Share this report</h2>
              <p className="muted">
                Copied reports contain marks and question notes, not a child account. Nothing is sent
                to a server.
              </p>
            </div>
            <div className="report-action-buttons">
              <button type="button" className="button button-secondary" onClick={shareReport} disabled={shareBusy}>
                <Share2 size={17} /> {shareBusy ? 'Preparing…' : 'Share report'}
              </button>
              <button type="button" className="button button-primary" onClick={downloadReport}>
                <Download size={17} /> Download
              </button>
            </div>
          </div>
        </section>

        <aside className="report-side">
          <article className="report-side-card">
            <TaraAvatar size="small" />
            <div>
              <p className="eyebrow">Tara&apos;s note</p>
              <p className="tara-note-copy">
                {pct >= 85
                  ? 'You did not just remember words — you explained ideas. Keep that up.'
                  : pct >= 60
                    ? 'You are close. Add one missing key point to each answer and the marks will follow.'
                    : 'Start small: one idea, one answer, one retry. You are not behind; you are beginning.'}
              </p>
            </div>
          </article>

          <article className="report-side-card">
            <div className="report-side-head">
              <h3>
                <Target size={18} /> Revision topics
              </h3>
              <span className="soft-note">{report.missedTopics.length}</span>
            </div>
            {report.missedTopics.length ? (
              <ul className="revision-list">
                {report.missedTopics.slice(0, 8).map((topic) => (
                  <li key={topic}>
                    <span className="revision-dot" /> {topic}
                  </li>
                ))}
              </ul>
            ) : (
              <p className="muted">No key idea was missed. That is a clean sweep.</p>
            )}
          </article>

          <article className="report-side-card">
            <div className="report-side-head">
              <h3>
                <Flame size={18} /> Keep going
              </h3>
            </div>
            <p className="muted">
              A retake only needs to cover your weak spots. You do not have to repeat what you already
              know.
            </p>
            <button type="button" className="button button-secondary button-full button-small" onClick={startWeakSpots}>
              <RotateCcw size={16} /> {report.weakQuestions.length ? 'Start weak-spot round' : 'Retake this test'}
            </button>
            <Link
              to={`/practice?material=${material.id}${attempt.assignmentId ? `&assignment=${attempt.assignmentId}` : ''}`}
              className="text-link"
            >
              Change language or length <ArrowRight size={15} />
            </Link>
          </article>

          <div className="report-browser-note">
            <Link2 size={16} />
            <p>
              This report lives in this browser only. {attempt.assignmentId ? 'Meera can see the submission in the teacher studio on this device.' : 'It was a practice round; no teacher submission was made.'}
            </p>
          </div>
        </aside>
      </div>
    </div>
  );
}

async function copyText(text: string): Promise<void> {
  if (navigator.clipboard?.writeText) {
    await navigator.clipboard.writeText(text);
    return;
  }
  const area = document.createElement('textarea');
  area.value = text;
  area.setAttribute('readonly', '');
  area.style.position = 'fixed';
  area.style.opacity = '0';
  document.body.appendChild(area);
  area.select();
  const copied = document.execCommand('copy');
  area.remove();
  if (!copied) throw new Error('Clipboard copy failed');
}
