import { Trash2 } from 'lucide-react';
import type { ApiComparisonSide, ApiExtractedQuestion } from '../lib/api';
import { CorrectionBlock } from './UploadReview';
import { MAX_KEY_POINTS, type ReviewQuestion } from './uploadQuestions';

export function UploadQuestionCard({
  item,
  index,
  onUpdate,
  onUpdateComparison,
  onRemove,
}: {
  item: ReviewQuestion;
  index: number;
  onUpdate: (patch: Partial<ApiExtractedQuestion>) => void;
  onUpdateComparison: (side: 'left' | 'right', patch: Partial<ApiComparisonSide>) => void;
  onRemove: () => void;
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
                    <p
                      className="review-note review-note-prompt"
                      id={`question-${index}-prompt`}
                    >
                      This answer has no printed question. Write the question from your page.
                    </p>
                  )}

                  <label className="field review-field">
                    <span>Question</span>
                    <textarea
                      value={item.question}
                      onChange={(event) =>
                        onUpdate({ question: event.target.value })
                      }
                      rows={2}
                      placeholder={missingQuestion ? 'Write the question' : 'Question'}
                      aria-describedby={describedBy}
                    />
                  </label>

                  <label className="field review-field">
                    <span>Answer</span>
                    <textarea
                      value={item.answer}
                      onChange={(event) =>
                        onUpdate({ answer: event.target.value })
                      }
                      rows={3}
                      placeholder="Answer"
                    />
                  </label>

                  {comparison ? (
                    <div className="review-compare">
                      {(['left', 'right'] as const).map((side) => {
                        const data = comparison[side];
                        const sideName = side === 'left' ? 'Left' : 'Right';
                        return (
                          <div className="review-compare-side" key={side}>
                            <p className="review-side-tag">{sideName}</p>
                            <label className="field review-field">
                              <span>Label</span>
                              <input
                                value={data.label}
                                onChange={(event) =>
                                  onUpdateComparison(side, {
                                    label: event.target.value,
                                  })
                                }
                                placeholder={`${sideName} side`}
                                aria-label={`${sideName} side label for question ${index + 1}`}
                              />
                            </label>
                            <label className="field review-field">
                              <span>Points</span>
                              <textarea
                                defaultValue={data.points.join('\n')}
                                onChange={(event) =>
                                  onUpdateComparison(side, {
                                    points: event.target.value.split('\n'),
                                  })
                                }
                                rows={3}
                                placeholder="One point per line"
                                aria-label={`${sideName} side points for question ${index + 1}`}
                              />
                            </label>
                          </div>
                        );
                      })}
                    </div>
                  ) : item.key_points.length > 0 ? (
                    <label className="field review-field">
                      <span>Key points</span>
                      <textarea
                        defaultValue={item.key_points.slice(0, MAX_KEY_POINTS).join('\n')}
                        onChange={(event) =>
                          onUpdate({
                            key_points: event.target.value.split('\n'),
                          })
                        }
                        rows={3}
                        placeholder="One point per line"
                        aria-label={`Key points for question ${index + 1}`}
                      />
                    </label>
                  ) : null}
                </li>
  );
}
