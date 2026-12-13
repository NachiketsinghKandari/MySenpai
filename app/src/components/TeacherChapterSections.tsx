import { useEffect, useState } from 'react';
import { ChevronDown } from 'lucide-react';
import {
  approveSubmissionRequest,
  chapterSubmissionRequest,
  chapterSubmissionsRequest,
  createTeacherQuestionRequest,
  rejectSubmissionRequest,
  type ApiChapterSubmission,
  type ApiChapterSubmissionDetail,
} from '../lib/api';
import { messageOf } from '../lib/errors';
import { useToast } from './Toast';

function splitPoints(value: string): string[] {
  return value
    .split('\n')
    .map((point) => point.trim())
    .filter(Boolean)
    .slice(0, 8);
}

export function AddQuestionForm({
  chapterId,
  onAdded,
  disabled = false,
}: {
  chapterId: string;
  onAdded: () => void;
  disabled?: boolean;
}) {
  const toast = useToast();
  const [prompt, setPrompt] = useState('');
  const [answer, setAnswer] = useState('');
  const [points, setPoints] = useState('');
  const [kind, setKind] = useState('recall');
  const [accepts, setAccepts] = useState('');
  const [adding, setAdding] = useState(false);

  async function addQuestion() {
    if (!prompt.trim() || !answer.trim() || adding || disabled) return;
    setAdding(true);
    try {
      await createTeacherQuestionRequest(chapterId, {
        prompt: prompt.trim(),
        answer: answer.trim(),
        key_points: splitPoints(points),
        kind,
        accepts: kind === 'cloze' ? splitPoints(accepts) : undefined,
      });
      setPrompt('');
      setAnswer('');
      setPoints('');
      setAccepts('');
      onAdded();
      toast('Question added.', 'success');
    } catch (err) {
      toast(messageOf(err, 'That question could not be added.'), 'error');
    } finally {
      setAdding(false);
    }
  }

  return (
    <section aria-label="Add a question">
      <h2>Add a question</h2>
      <label className="field review-field">
        <span>Question</span>
        <textarea
          value={prompt}
          onChange={(event) => setPrompt(event.target.value)}
          rows={2}
          aria-label="New question"
        />
      </label>
      <label className="field review-field">
        <span>Answer</span>
        <textarea
          value={answer}
          onChange={(event) => setAnswer(event.target.value)}
          rows={3}
          aria-label="New answer"
        />
      </label>
      <label className="field review-field">
        <span>Key points (one per line)</span>
        <textarea
          value={points}
          onChange={(event) => setPoints(event.target.value)}
          rows={3}
          aria-label="New key points"
        />
      </label>
      <label className="field review-field">
        <span>Type</span>
        <span className="ink-select-wrap">
          <select className="ink-select" value={kind} onChange={(event) => setKind(event.target.value)}>
          <option value="recall">Question and answer</option>
          <option value="cloze">Fill in the blank</option>
          <option value="transform">Transform</option>
          <option value="recite">Recite</option>
          <option value="speech">Speech</option>
        </select>
          <ChevronDown size={16} aria-hidden="true" className="ink-select-chevron" />
        </span>
      </label>
      {kind === 'cloze' && (
        <label className="field review-field">
          <span>Also accept (one per line)</span>
          <textarea
            value={accepts}
            onChange={(event) => setAccepts(event.target.value)}
            rows={2}
            aria-label="Accepted alternatives"
          />
        </label>
      )}
      {disabled && (
        <p className="tiny-print">Save or cancel your chapter edits before adding a question.</p>
      )}
      <button
        type="button"
        className="button button-primary button-small"
        onClick={() => void addQuestion()}
        disabled={disabled || adding || !prompt.trim() || !answer.trim()}
      >
        {adding ? 'Adding…' : 'Add question'}
      </button>
    </section>
  );
}

function SubmissionDetailPanel({
  detail,
  loading,
}: {
  detail?: ApiChapterSubmissionDetail;
  loading: boolean;
}) {
  if (loading) return <p className="muted">Loading the addition…</p>;
  if (!detail) return null;
  const textbook = detail.textbook_text.trim();
  return (
    <div>
      {detail.questions.map((item, index) => (
        <p key={`question-${index}`}>
          <strong>{item.question}</strong>
          <br />
          {item.answer}
          {item.key_points.length > 0 && (
            <span className="tiny-print"> Points: {item.key_points.join(' · ')}</span>
          )}
        </p>
      ))}
      {detail.curveball.map((item, index) => (
        <p key={`curveball-${index}`}>
          <strong>Curveball: {item.question}</strong>
          <br />
          {item.answer}
          {item.key_points.length > 0 && (
            <span className="tiny-print"> Points: {item.key_points.join(' · ')}</span>
          )}
        </p>
      ))}
      {detail.glossary.length > 0 && (
        <p className="tiny-print">
          Word meanings:{' '}
          {detail.glossary.map((pair) => `${pair.word} — ${pair.meaning}`).join('; ')}
        </p>
      )}
      {detail.units.map((unit, index) => (
        <p key={`unit-${index}`} className="tiny-print">
          Recitation: {unit.label} ({unit.lines.length} lines)
        </p>
      ))}
      {textbook && (
        <p className="muted">{textbook.length > 600 ? `${textbook.slice(0, 600)}…` : textbook}</p>
      )}
    </div>
  );
}

export function SubmissionsList({
  chapterId,
  onDecided,
  disabled = false,
}: {
  chapterId: string;
  onDecided: () => void;
  disabled?: boolean;
}) {
  const toast = useToast();
  const [submissions, setSubmissions] = useState<ApiChapterSubmission[]>([]);
  const [decidingId, setDecidingId] = useState('');
  const [expandedId, setExpandedId] = useState('');
  const [detailsById, setDetailsById] = useState<Record<string, ApiChapterSubmissionDetail>>({});
  const [loadingId, setLoadingId] = useState('');

  async function toggleReview(row: ApiChapterSubmission) {
    if (expandedId === row.id) {
      setExpandedId('');
      return;
    }
    setExpandedId(row.id);
    if (detailsById[row.id]) return;
    setLoadingId(row.id);
    try {
      const detail = await chapterSubmissionRequest(chapterId, row.id);
      setDetailsById((current) => ({ ...current, [row.id]: detail }));
    } catch (err) {
      toast(messageOf(err, 'That addition could not be loaded.'), 'error');
      setExpandedId('');
    } finally {
      setLoadingId('');
    }
  }

  useEffect(() => {
    let cancelled = false;
    chapterSubmissionsRequest(chapterId)
      .then((rows) => {
        if (!cancelled) setSubmissions(rows);
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, [chapterId]);

  async function decide(row: ApiChapterSubmission, approve: boolean) {
    if (disabled) return;
    setDecidingId(row.id);
    try {
      if (approve) {
        await approveSubmissionRequest(chapterId, row.id, {
          questions: 'append',
          glossary: 'append',
          units: 'append',
          curveball: 'append',
        });
        onDecided();
      } else {
        await rejectSubmissionRequest(chapterId, row.id);
      }
      setSubmissions(await chapterSubmissionsRequest(chapterId));
      toast(
        approve ? 'Student addition approved.' : 'Student addition rejected.',
        'success',
      );
    } catch (err) {
      toast(messageOf(err, 'Could not update that submission.'), 'error');
    } finally {
      setDecidingId('');
    }
  }

  if (!submissions.length) return null;
  return (
    <section aria-label="Student additions">
      <h2>Student additions</h2>
      {disabled && (
        <p className="tiny-print">
          Save or cancel your chapter edits before deciding an addition.
        </p>
      )}
      {submissions.map((row) => (
        <div key={row.id}>
          <div className="review-item-head">
            <span>
              From {row.student_name || 'a student'} — {row.question_count} question
              {row.question_count === 1 ? '' : 's'} — {row.status}
            </span>
            <button
              type="button"
              className="button button-ghost button-small"
              onClick={() => void toggleReview(row)}
              disabled={loadingId === row.id}
            >
              {expandedId === row.id ? 'Hide review' : 'Review'}
            </button>
            {row.status === 'pending' && (
              <>
                <button
                  type="button"
                  className="button button-secondary button-small"
                  onClick={() => void decide(row, true)}
                  disabled={disabled || decidingId === row.id}
                >
                  Approve
                </button>
                <button
                  type="button"
                  className="button button-ghost button-small"
                  onClick={() => void decide(row, false)}
                  disabled={disabled || decidingId === row.id}
                >
                  Reject
                </button>
              </>
            )}
          </div>
          {expandedId === row.id && (
            <SubmissionDetailPanel detail={detailsById[row.id]} loading={loadingId === row.id} />
          )}
        </div>
      ))}
    </section>
  );
}
