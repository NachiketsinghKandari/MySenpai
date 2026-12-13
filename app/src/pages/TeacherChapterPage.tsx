import { messageOf } from '../lib/errors';
import { useEffect, useMemo, useState } from 'react';
import { ArrowLeft, Loader2, Pencil } from 'lucide-react';
import {
  deleteTeacherQuestionRequest,
  teacherChapterRequest,
  updateTeacherChapterRequest,
  updateTeacherQuestionRequest,
  type ApiComparison,
  type ApiTeacherChapterDetail,
  type ApiTeacherChapterQuestion,
} from '../lib/api';
import { Link } from '../lib/router';
import { LANGUAGE_OPTIONS, adminLanguageLabel } from '../lib/languages';
import { plural } from '../lib/plural';
import { cleanPoints, MAX_KEY_POINTS } from '../lib/keyPoints';
import { QuestionEditPanel } from '../components/QuestionEditPanel';
import { AddQuestionForm, SubmissionsList } from '../components/TeacherChapterSections';
import { StudioError, StudioLoading } from '../components/StudioBits';
import { useToast } from '../components/Toast';

interface SideDraft {
  label: string;
  points: string;
}

interface QuestionDraft {
  prompt: string;
  answer: string;
  keyPoints: string;
  comparison: { left: SideDraft; right: SideDraft } | null;
}

function draftFromQuestion(question: ApiTeacherChapterQuestion): QuestionDraft {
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

function splitPoints(value: string): string[] {
  return cleanPoints(value.split('\n'), MAX_KEY_POINTS);
}

function glossaryFromDraft(value: string): { word: string; meaning: string }[] {
  return value
    .split('\n')
    .map((line) => {
      const index = line.indexOf('=');
      if (index < 0) return null;
      const word = line.slice(0, index).trim();
      const meaning = line.slice(index + 1).trim();
      return word && meaning ? { word, meaning } : null;
    })
    .filter((pair): pair is { word: string; meaning: string } => Boolean(pair))
    .slice(0, 600);
}

function glossaryDraftFrom(pairs?: { word: string; meaning: string }[]): string {
  return (pairs ?? []).map((pair) => `${pair.word} = ${pair.meaning}`).join('\n');
}

function comparisonPayload(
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

function sameDraft(draft: QuestionDraft, question: ApiTeacherChapterQuestion): boolean {
  return JSON.stringify(draft) === JSON.stringify(draftFromQuestion(question));
}

function draftIsComplete(draft: QuestionDraft): boolean {
  if (draft.prompt.trim().length < 3 || draft.answer.trim().length < 3) return false;
  if (!draft.comparison) return true;
  return Boolean(
    draft.comparison.left.label.trim() &&
      draft.comparison.right.label.trim() &&
      splitPoints(draft.comparison.left.points).length &&
      splitPoints(draft.comparison.right.points).length,
  );
}

function makeDrafts(
  detail: ApiTeacherChapterDetail,
): Record<string, QuestionDraft> {
  return Object.fromEntries(
    detail.questions.map((question) => [question.id, draftFromQuestion(question)]),
  );
}

export function TeacherChapterPage({ chapterId }: { chapterId: string }) {
  const toast = useToast();
  const [detail, setDetail] = useState<ApiTeacherChapterDetail | null>(null);
  const [loadError, setLoadError] = useState('');
  const [editing, setEditing] = useState(false);
  const [titleDraft, setTitleDraft] = useState('');
  const [languageDraft, setLanguageDraft] = useState('en');
  const [drafts, setDrafts] = useState<Record<string, QuestionDraft>>({});
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState('');
  const [textbookDraft, setTextbookDraft] = useState('');
  const [contentKindDraft, setContentKindDraft] = useState('');
  const [glossaryDraft, setGlossaryDraft] = useState('');
  const [removingId, setRemovingId] = useState('');

  useEffect(() => {
    let cancelled = false;
    teacherChapterRequest(chapterId)
      .then((result) => {
        if (cancelled) return;
        setDetail(result);
        setTitleDraft(result.title);
        setLanguageDraft(result.language || 'en');
        setDrafts(makeDrafts(result));
        setTextbookDraft(result.textbook_text ?? '');
        setContentKindDraft(result.content_kind ?? '');
        setGlossaryDraft(glossaryDraftFrom(result.glossary));
      })
      .catch((err) => {
        if (!cancelled) {
          setLoadError(
            messageOf(err, 'Could not open this chapter.'),
          );
        }
      });
    return () => {
      cancelled = true;
    };
  }, [chapterId]);


  const dirty = useMemo(() => {
    if (!detail) return false;
    if (titleDraft.trim() !== detail.title) return true;
    if (languageDraft !== (detail.language || 'en')) return true;
    if (textbookDraft !== (detail.textbook_text ?? '')) return true;
    if (contentKindDraft !== (detail.content_kind ?? '')) return true;
    if (glossaryDraft !== glossaryDraftFrom(detail.glossary)) return true;
    return detail.questions.some(
      (question) =>
        drafts[question.id] && !sameDraft(drafts[question.id], question),
    );
  }, [detail, drafts, titleDraft, languageDraft, textbookDraft, contentKindDraft, glossaryDraft]);

  const complete = useMemo(() => {
    if (!detail) return false;
    if (titleDraft.trim().length < 2) return false;
    if (!LANGUAGE_OPTIONS.some((item) => item.value === languageDraft)) {
      return false;
    }
    return detail.questions.every(
      (question) => drafts[question.id] && draftIsComplete(drafts[question.id]),
    );
  }, [detail, drafts, titleDraft, languageDraft]);

  function startEditing() {
    if (!detail) return;
    setTitleDraft(detail.title);
    setLanguageDraft(detail.language || 'en');
    setDrafts(makeDrafts(detail));
    setTextbookDraft(detail.textbook_text ?? '');
    setContentKindDraft(detail.content_kind ?? '');
    setGlossaryDraft(glossaryDraftFrom(detail.glossary));
    setSaveError('');
    setEditing(true);
  }

  function stopEditing() {
    if (!detail) return;
    setTitleDraft(detail.title);
    setLanguageDraft(detail.language || 'en');
    setDrafts(makeDrafts(detail));
    setSaveError('');
    setEditing(false);
  }

  function updateDraft(questionId: string, patch: Partial<QuestionDraft>) {
    setDrafts((current) => ({
      ...current,
      [questionId]: { ...current[questionId], ...patch },
    }));
  }

  function updateSide(
    questionId: string,
    side: 'left' | 'right',
    patch: Partial<SideDraft>,
  ) {
    setDrafts((current) => {
      const draft = current[questionId];
      if (!draft?.comparison) return current;
      return {
        ...current,
        [questionId]: {
          ...draft,
          comparison: {
            ...draft.comparison,
            [side]: { ...draft.comparison[side], ...patch },
          },
        },
      };
    });
  }

  async function reloadChapter() {
    const result = await teacherChapterRequest(chapterId);
    setDetail(result);
    setTitleDraft(result.title);
    setLanguageDraft(result.language || 'en');
    setDrafts(makeDrafts(result));
    setTextbookDraft(result.textbook_text ?? '');
    setContentKindDraft(result.content_kind ?? '');
    setGlossaryDraft(glossaryDraftFrom(result.glossary));
  }

  async function removeQuestion(questionId: string) {
    setRemovingId(questionId);
    try {
      await deleteTeacherQuestionRequest(chapterId, questionId);
      await reloadChapter();
      toast('Question removed.', 'success');
    } catch (err) {
      toast(messageOf(err, 'That question could not be removed.'), 'error');
    } finally {
      setRemovingId('');
    }
  }

  async function save() {
    if (!detail || !complete || saving) return;
    setSaving(true);
    setSaveError('');
    try {
      const chapterPatch: {
        title?: string;
        language?: string;
        textbook_text?: string;
        content_kind?: string;
        glossary?: { word: string; meaning: string }[];
      } = {};
      if (titleDraft.trim() !== detail.title) {
        chapterPatch.title = titleDraft.trim();
      }
      if (languageDraft !== (detail.language || 'en')) {
        chapterPatch.language = languageDraft;
      }
      if (textbookDraft !== (detail.textbook_text ?? '')) {
        chapterPatch.textbook_text = textbookDraft.trim();
      }
      if (contentKindDraft !== (detail.content_kind ?? '')) {
        chapterPatch.content_kind = contentKindDraft;
      }
      const glossaryPairs = glossaryFromDraft(glossaryDraft);
      if (JSON.stringify(glossaryPairs) !== JSON.stringify(detail.glossary ?? [])) {
        chapterPatch.glossary = glossaryPairs;
      }
      if (Object.keys(chapterPatch).length > 0) {
        await updateTeacherChapterRequest(chapterId, chapterPatch);
      }
      for (const question of detail.questions) {
        const draft = drafts[question.id];
        if (!draft || sameDraft(draft, question)) continue;
        await updateTeacherQuestionRequest(chapterId, question.id, {
          prompt: draft.prompt.trim(),
          answer: draft.answer.trim(),
          key_points: splitPoints(draft.keyPoints),
          comparison: comparisonPayload(draft.comparison),
        });
      }
      const next = await teacherChapterRequest(chapterId);
      setDetail(next);
      setTitleDraft(next.title);
      setLanguageDraft(next.language || 'en');
      setDrafts(makeDrafts(next));
      setTextbookDraft(next.textbook_text ?? '');
      setContentKindDraft(next.content_kind ?? '');
      setGlossaryDraft(glossaryDraftFrom(next.glossary));
      setEditing(false);
      toast('Chapter saved.', 'success');
    } catch (err) {
      setSaveError(
        messageOf(err, 'Could not save this chapter.'),
      );
    } finally {
      setSaving(false);
    }
  }

  if (loadError) {
    return (
      <StudioError
        title="The chapter did not open"
        message={loadError}
        backTo="/teacher"
        backLabel="Back to the studio"
      />
    );
  }

  if (!detail) return <StudioLoading label="Opening the chapter" />;

  return (
    <div className="page studio-page studio-review-page teacher-chapter-page">
      <Link to="/teacher" className="back-link">
        <ArrowLeft size={17} aria-hidden="true" /> Studio
      </Link>

      <header className="studio-review-head teacher-chapter-head">
        <div>
          <p className="learn-kicker">
            {detail.class_level} {detail.subject_name}
          </p>
          {editing ? (
            <>
              <label className="field teacher-chapter-title-field">
                <span>Chapter name</span>
                <input
                  value={titleDraft}
                  onChange={(event) => setTitleDraft(event.target.value)}
                  maxLength={160}
                  placeholder="Chapter name"
                />
              </label>
              <label className="field teacher-chapter-language-field">
                <span>Language</span>
                <select
                  value={languageDraft}
                  onChange={(event) => setLanguageDraft(event.target.value)}
                >
                  {LANGUAGE_OPTIONS.map((item) => (
                    <option key={item.value} value={item.value}>
                      {item.label}
                    </option>
                  ))}
                </select>
              </label>
              <label className="field teacher-chapter-textbook-field">
                <span>Textbook text</span>
                <textarea
                  value={textbookDraft}
                  onChange={(event) => setTextbookDraft(event.target.value)}
                  rows={6}
                  placeholder="The chapter's textbook pages, in order"
                />
              </label>
              <label className="field teacher-chapter-kind-field">
                <span>Text kind</span>
                <select
                  value={contentKindDraft}
                  onChange={(event) => setContentKindDraft(event.target.value)}
                >
                  <option value="">Auto</option>
                  <option value="prose">Prose</option>
                  <option value="poem">Poem</option>
                </select>
              </label>
              <label className="field teacher-chapter-glossary-field">
                <span>Word meanings (one per line: word = meaning)</span>
                <textarea
                  value={glossaryDraft}
                  onChange={(event) => setGlossaryDraft(event.target.value)}
                  rows={4}
                  placeholder="chlorophyll = green pigment"
                />
              </label>
            </>
          ) : (
            <h1>{detail.title}</h1>
          )}
          <p className="studio-facts">
            <span>
              {detail.question_count} {plural(detail.question_count, 'question')}
            </span>
            <span>{adminLanguageLabel(detail.language)}</span>
          </p>
        </div>
        {detail.can_edit && (
          <div className="teacher-chapter-actions">
            {editing ? (
              <>
                <button
                  type="button"
                  className="button button-ghost button-small"
                  onClick={stopEditing}
                  disabled={saving}
                >
                  Cancel
                </button>
                <button
                  type="button"
                  className="button button-primary button-small"
                  onClick={() => void save()}
                  disabled={saving || !dirty || !complete}
                >
                  {saving ? (
                    <>
                      <Loader2 size={16} className="spin" aria-hidden="true" />
                      Saving…
                    </>
                  ) : (
                    'Save changes'
                  )}
                </button>
              </>
            ) : (
              <button
                type="button"
                className="button button-primary button-small"
                onClick={startEditing}
              >
                <Pencil size={16} aria-hidden="true" />
                Edit chapter
              </button>
            )}
          </div>
        )}
      </header>

      {!detail.can_edit && (
        <p className="soft-note teacher-chapter-note">
          This chapter is in the shared library. You can read it here; only its
          author can edit it.
        </p>
      )}

      {editing && !complete && (
        <p className="review-blocker" role="status">
          Write the question and answer for every item before saving.
        </p>
      )}

      {saveError && (
        <p className="inline-error" role="alert">
          {saveError}
        </p>
      )}

      {detail.questions.length === 0 ? (
        <section className="studio-empty">
          <p>This chapter has no questions yet.</p>
          <Link to="/teacher/upload" className="button button-secondary button-small">
            Add a chapter
          </Link>
        </section>
      ) : (
        <ol className="learn-list teacher-question-list">
          {detail.questions.map((question) => {
            const draft = drafts[question.id] ?? draftFromQuestion(question);
            return (
              <li className="learn-sheet teacher-question-sheet" key={question.id}>
                <div className="teacher-question-head">
                  <span className="learn-number">Question {question.number}</span>
                  {question.kind === 'compare' && (
                    <span className="studio-tag">Comparison</span>
                  )}
                </div>

                {editing ? (
                  <>
                    <label className="field review-field">
                      <span>Question</span>
                      <textarea
                        value={draft.prompt}
                        onChange={(event) =>
                          updateDraft(question.id, { prompt: event.target.value })
                        }
                        rows={2}
                        aria-label={`Question ${question.number}`}
                      />
                    </label>
                    <label className="field review-field">
                      <span>Answer</span>
                      <textarea
                        value={draft.answer}
                        onChange={(event) =>
                          updateDraft(question.id, { answer: event.target.value })
                        }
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
                                  onChange={(event) =>
                                    updateSide(question.id, side, {
                                      label: event.target.value,
                                    })
                                  }
                                  placeholder={`${sideName} side`}
                                  aria-label={`${sideName} side label for question ${question.number}`}
                                />
                              </label>
                              <label className="field review-field">
                                <span>Points</span>
                                <textarea
                                  value={data.points}
                                  onChange={(event) =>
                                    updateSide(question.id, side, {
                                      points: event.target.value,
                                    })
                                  }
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
                          onChange={(event) =>
                            updateDraft(question.id, {
                              keyPoints: event.target.value,
                            })
                          }
                          rows={3}
                          placeholder="One point per line"
                          aria-label={`Key points for question ${question.number}`}
                        />
                      </label>
                    )}
                    <QuestionEditPanel
                      chapterId={chapterId}
                      question={question}
                      chapterLanguage={detail.language || 'en'}
                      draftDirty={!sameDraft(draft, question)}
                      disabled={saving}
                      onApplied={(updated) => {
                        setDetail((current) =>
                          current
                            ? {
                                ...current,
                                questions: current.questions.map((item) =>
                                  item.id === updated.id ? updated : item,
                                ),
                              }
                            : current,
                        );
                        setDrafts((current) => ({
                          ...current,
                          [updated.id]: draftFromQuestion(updated),
                        }));
                      }}
                    />
                  </>
                ) : (
                  <>
                    {detail.can_edit && (
                      <button
                        type="button"
                        className="button button-ghost button-small"
                        onClick={() => void removeQuestion(question.id)}
                        disabled={removingId === question.id}
                      >
                        {removingId === question.id ? 'Removing…' : 'Remove question'}
                      </button>
                    )}
                    <h2>{question.prompt}</h2>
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
                )}
              </li>
            );
          })}
        </ol>
      )}

      {detail.textbook_text && (
        <details className="upload-review-pasted">
          <summary>Textbook text</summary>
          <pre>{detail.textbook_text}</pre>
        </details>
      )}
      {detail.glossary && detail.glossary.length > 0 && (
        <section aria-label="Word meanings">
          <h2>Word meanings</h2>
          <ul className="learn-points">
            {detail.glossary.map((pair) => (
              <li key={pair.word}>
                <strong>{pair.word}</strong> — {pair.meaning}
              </li>
            ))}
          </ul>
        </section>
      )}

      {detail.can_edit && (
        <AddQuestionForm
          chapterId={chapterId}
          onAdded={() => void reloadChapter()}
          disabled={dirty}
        />
      )}

      {detail.can_edit && (
        <SubmissionsList
          chapterId={chapterId}
          onDecided={() => void reloadChapter()}
          disabled={dirty}
        />
      )}
    </div>
  );
}
