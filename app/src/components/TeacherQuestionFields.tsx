import type { ApiComparison, ApiTeacherChapterQuestion } from '../lib/api';
import { cleanPoints, MAX_KEY_POINTS } from '../lib/keyPoints';
import { plural } from '../lib/plural';
import { QuestionEditPanel } from './QuestionEditPanel';

export interface SideDraft {
  label: string;
  points: string;
}

export interface QuestionDraft {
  prompt: string;
  answer: string;
  keyPoints: string;
  comparison: { left: SideDraft; right: SideDraft } | null;
}

export function draftFromQuestion(question: ApiTeacherChapterQuestion): QuestionDraft {
  return {
    prompt: question.prompt,
    answer: question.answer,
    keyPoints: question.key_points.join('\n'),
    comparison: question.comparison
      ? {
          left: {
            label: question.comparison.left.label,
            points: question.comparison.left.points.join('\n'),
          },
          right: {
            label: question.comparison.right.label,
            points: question.comparison.right.points.join('\n'),
          },
        }
      : null,
  };
}

export function splitPoints(value: string): string[] {
  return cleanPoints(value.split('\n'), MAX_KEY_POINTS);
}

export function comparisonPayload(
  comparison: QuestionDraft['comparison'],
): ApiComparison | null {
  if (!comparison) return null;
  return {
    left: {
      label: comparison.left.label.trim(),
      points: splitPoints(comparison.left.points),
    },
    right: {
      label: comparison.right.label.trim(),
      points: splitPoints(comparison.right.points),
    },
  };
}

export function sameDraft(draft: QuestionDraft, question: ApiTeacherChapterQuestion): boolean {
  return JSON.stringify(draft) === JSON.stringify(draftFromQuestion(question));
}

interface QuestionFieldsProps {
  chapterId: string;
  question: ApiTeacherChapterQuestion;
  draft: QuestionDraft;
  chapterLanguage: string;
  saving: boolean;
  onDraft: (patch: Partial<QuestionDraft>) => void;
  onSide: (side: 'left' | 'right', patch: Partial<SideDraft>) => void;
  onApplied: (updated: ApiTeacherChapterQuestion) => void;
}

export function QuestionFields({
  chapterId,
  question,
  draft,
  chapterLanguage,
  saving,
  onDraft,
  onSide,
  onApplied,
}: QuestionFieldsProps) {
  return (
    <>
      <label className="field review-field">
        <span>Question</span>
        <textarea
          value={draft.prompt}
          onChange={(event) => onDraft({ prompt: event.target.value })}
          rows={2}
          aria-label={`Question ${question.number}`}
        />
      </label>
      <label className="field review-field">
        <span>Answer</span>
        <textarea
          value={draft.answer}
          onChange={(event) => onDraft({ answer: event.target.value })}
          rows={3}
          aria-label={`Answer ${question.number}`}
        />
      </label>
      {draft.comparison ? (
        <div className="review-compare">
          {(['left', 'right'] as const).map((side) => {
            const data = draft.comparison![side];
            const sideName = side === 'left' ? 'Left' : 'Right';
            return (
              <div className="review-compare-side" key={side}>
                <p className="review-side-tag">{sideName}</p>
                <label className="field review-field">
                  <span>Label</span>
                  <input
                    value={data.label}
                    onChange={(event) => onSide(side, { label: event.target.value })}
                    placeholder={`${sideName} side`}
                    aria-label={`${sideName} side label for question ${question.number}`}
                  />
                </label>
                <label className="field review-field">
                  <span>Points</span>
                  <textarea
                    value={data.points}
                    onChange={(event) => onSide(side, { points: event.target.value })}
                    rows={3}
                    placeholder="One point per line"
                    aria-label={`${sideName} side points for question ${question.number}`}
                  />
                </label>
              </div>
            );
          })}
        </div>
      ) : (
        <label className="field review-field">
          <span>Key points</span>
          <textarea
            value={draft.keyPoints}
            onChange={(event) => onDraft({ keyPoints: event.target.value })}
            rows={3}
            placeholder="One point per line"
            aria-label={`Key points for question ${question.number}`}
          />
        </label>
      )}
      <QuestionEditPanel
        chapterId={chapterId}
        question={question}
        chapterLanguage={chapterLanguage}
        draftDirty={!sameDraft(draft, question)}
        disabled={saving}
        onApplied={onApplied}
      />
    </>
  );
}

export function QuestionRead({ question }: { question: ApiTeacherChapterQuestion }) {
  return (
    <>
      <h2>{question.prompt}</h2>
      <p className="teacher-question-meta">
        {question.comparison
          ? 'Comparison'
          : `${question.key_points.length} ${plural(question.key_points.length, 'key point')}`}
      </p>
      <p className="learn-answer">{question.answer}</p>
      {question.comparison ? (
        <div className="review-compare teacher-compare-read">
          {(['left', 'right'] as const).map((side) => {
            const data = question.comparison![side];
            return (
              <div className="review-compare-side" key={side}>
                <p className="review-side-tag">
                  {data.label || (side === 'left' ? 'Left' : 'Right')}
                </p>
                <ul className="learn-points">
                  {data.points.map((point) => (
                    <li key={point}>{point}</li>
                  ))}
                </ul>
              </div>
            );
          })}
        </div>
      ) : question.key_points.length > 0 ? (
        <ul className="learn-points" aria-label="Key points">
          {question.key_points.map((point) => (
            <li key={point}>{point}</li>
          ))}
        </ul>
      ) : null}
    </>
  );
}
