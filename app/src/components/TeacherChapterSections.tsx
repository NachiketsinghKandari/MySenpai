import { useEffect, useState } from 'react';
import {
  approveSubmissionRequest,
  chapterSubmissionsRequest,
  createTeacherQuestionRequest,
  rejectSubmissionRequest,
  type ApiChapterSubmission,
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
}: {
  chapterId: string;
  onAdded: () => void;
}) {
  const toast = useToast();
  const [prompt, setPrompt] = useState('');
  const [answer, setAnswer] = useState('');
  const [points, setPoints] = useState('');
  const [kind, setKind] = useState('recall');
  const [accepts, setAccepts] = useState('');
  const [adding, setAdding] = useState(false);

  async function addQuestion() {
    if (!prompt.trim() || !answer.trim() || adding) return;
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
        <select value={kind} onChange={(event) => setKind(event.target.value)}>
          <option value="recall">Question and answer</option>
          <option value="cloze">Fill in the blank</option>
          <option value="transform">Transform</option>
          <option value="recite">Recite</option>
          <option value="speech">Speech</option>
        </select>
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
      <button
        type="button"
        className="button button-primary button-small"
        onClick={() => void addQuestion()}
        disabled={adding || !prompt.trim() || !answer.trim()}
      >
        {adding ? 'Adding…' : 'Add question'}
      </button>
    </section>
  );
}

export function SubmissionsList({
  chapterId,
  onDecided,
}: {
  chapterId: string;
  onDecided: () => void;
}) {
  const toast = useToast();
  const [submissions, setSubmissions] = useState<ApiChapterSubmission[]>([]);
  const [decidingId, setDecidingId] = useState('');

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
      {submissions.map((row) => (
        <div key={row.id} className="review-item-head">
          <span>
            From {row.student_name || 'a student'} — {row.question_count} question
            {row.question_count === 1 ? '' : 's'} — {row.status}
          </span>
          {row.status === 'pending' && (
            <>
              <button
                type="button"
                className="button button-primary button-small"
                onClick={() => void decide(row, true)}
                disabled={decidingId === row.id}
              >
                Approve
              </button>
              <button
                type="button"
                className="button button-ghost button-small"
                onClick={() => void decide(row, false)}
                disabled={decidingId === row.id}
              >
                Reject
              </button>
            </>
          )}
        </div>
      ))}
    </section>
  );
}
