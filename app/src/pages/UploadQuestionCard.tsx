import { Mic, Trash2 } from 'lucide-react';
import type { ApiComparisonSide, ApiExtractedQuestion } from '../lib/api';
import { ComparisonOrKeyPoints, CorrectionBlock, type ReviewQuestion } from './UploadReview';

export function UploadQuestionCard({
  item,
  index,
  onUpdate,
  onUpdateComparison,
  onRemove,
  dictating,
  dictationErrorMessage,
  dictationSupported,
  onToggleDictation,
  onAnswerChange,
}: {
  item: ReviewQuestion;
  index: number;
  onUpdate: (patch: Partial<ApiExtractedQuestion>) => void;
  onUpdateComparison: (side: 'left' | 'right', patch: Partial<ApiComparisonSide>) => void;
  onRemove: () => void;
  dictating: boolean;
  dictationErrorMessage: string | null;
  dictationSupported: boolean;
  onToggleDictation: () => void;
  onAnswerChange: (value: string) => void;
}) {
  const comparison = item.comparison;
  const sourceQuestion = item.source_question ?? '';
  const sourceAnswer = item.source_answer ?? '';
  const missingQuestion = !item.question.trim();
  const describedBy =
    [
      item.needs_review ? `question-${index}-review` : '',
      missingQuestion ? `question-${index}-prompt` : '',
    ]
      .filter(Boolean)
      .join(' ') || undefined;
  return (
    <li className="extracted-item">
      <div className="review-item-head">
        <span className="review-item-number">{index + 1}.</span>
        {item.needs_review && (
          <p className="review-note" id={`question-${index}-review`}>
            Check this against your page. The wording may differ.
          </p>
        )}
        <CorrectionBlock
          question={item.question}
          answer={item.answer}
          sourceQuestion={sourceQuestion}
          sourceAnswer={sourceAnswer}
          onUseNotes={() =>
            onUpdate({
              question: sourceQuestion || item.question,
              answer: sourceAnswer || item.answer,
              key_points: item.source_key_points?.length
                ? [...item.source_key_points]
                : item.key_points,
              required_words: item.source_required_words?.length
                ? [...item.source_required_words]
                : item.required_words,
            })
          }
        />
        <button
          type="button"
          className="icon-button review-remove"
          aria-label={`Remove question ${index + 1}`}
          onClick={onRemove}
        >
          <Trash2 size={16} aria-hidden="true" />
        </button>
      </div>

      {missingQuestion && (
        <p className="review-note review-note-prompt" id={`question-${index}-prompt`}>
          This answer has no printed question. Write the question from your page.
        </p>
      )}

      <label className="field review-field">
        <span>Question</span>
        <textarea
          value={item.question}
          onChange={(event) => onUpdate({ question: event.target.value })}
          rows={2}
          placeholder={missingQuestion ? 'Write the question' : 'Question'}
          aria-describedby={describedBy}
        />
      </label>

      <div className="field review-field">
        <span id={`question-${index}-answer-label`}>Answer</span>
        <div className="review-answer-row">
          <textarea
            value={item.answer}
            onChange={(event) => onAnswerChange(event.target.value)}
            rows={3}
            placeholder="Answer"
            aria-labelledby={`question-${index}-answer-label`}
            aria-describedby={
              dictating || dictationErrorMessage !== null
                ? `question-${index}-mic-note`
                : undefined
            }
          />
          {dictationSupported && (
            <button
              type="button"
              className={`review-mic ${dictating ? 'is-listening' : ''}`}
              onClick={onToggleDictation}
              aria-label={
                dictating
                  ? `Stop dictation for question ${index + 1}`
                  : `Say the answer to question ${index + 1}`
              }
              aria-pressed={dictating}
            >
              <Mic size={20} aria-hidden="true" />
            </button>
          )}
        </div>
        {dictating && (
          <span className="review-note" id={`question-${index}-mic-note`}>
            Listening — say the answer.
          </span>
        )}
        {!dictating && dictationErrorMessage !== null && (
          <span className="review-note" id={`question-${index}-mic-note`} role="alert">
            {dictationErrorMessage}
          </span>
        )}
      </div>

      <ComparisonOrKeyPoints
        comparison={comparison ?? null}
        keyPoints={item.key_points}
        index={index}
        onComparison={onUpdateComparison}
        onKeyPoints={(value) => onUpdate({ key_points: value.split('\n') })}
      />
    </li>
  );
}
