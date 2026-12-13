import { messageOf } from '../lib/errors';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { ArrowLeft, Loader2, Pencil } from 'lucide-react';
import {
  deleteTeacherQuestionRequest,
  createAssignmentRequest,
  teacherChapterRequest,
  teacherChaptersRequest,
  teacherOverviewRequest,
  updateTeacherChapterRequest,
  updateTeacherQuestionRequest,
  type ApiComparison,
  type ApiTeacherChapterDetail,
  type ApiTeacherChapterQuestion,
  type TeacherClassCard,
} from '../lib/api';
import { Link } from '../lib/router';
import { LANGUAGE_OPTIONS, adminLanguageLabel } from '../lib/languages';
import { plural } from '../lib/plural';
import { cleanPoints, MAX_KEY_POINTS } from '../lib/keyPoints';
import { QuestionEditPanel } from '../components/QuestionEditPanel';
import { AddQuestionForm, SubmissionsList } from '../components/TeacherChapterSections';
import { StudioError, StudioLoading } from '../components/StudioBits';
import { Modal } from '../components/Modal';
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

function GateStrip({ assignmentCount }: { assignmentCount: number | null }) {
  if (assignmentCount === null) return null;
  const assigned = assignmentCount > 0;
  return (
    <p className={`teacher-gate-strip ${assigned ? 'is-assigned' : 'is-unassigned'}`} role="status">
      {assigned
        ? `Assigned in ${assignmentCount} ${plural(assignmentCount, 'class', 'classes')}. Students can see this chapter.`
        : 'Not assigned. No student can see this yet.'}
    </p>
  );
}

interface AssignSheetProps {
  open: boolean;
  onClose: () => void;
  classes: TeacherClassCard[];
  chapterId: string;
  chapterTitle: string;
  onAssigned: () => void;
}

function AssignSheet({
  open,
  onClose,
  classes,
  chapterId,
  chapterTitle,
  onAssigned,
}: AssignSheetProps) {
  const [selected, setSelected] = useState<string[]>([]);
  const [title, setTitle] = useState('');
  const [due, setDue] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [done, setDone] = useState<{ names: string[]; students: number } | null>(null);

  useEffect(() => {
    if (!open) return;
    setSelected(classes.length === 1 ? [classes[0].id] : []);
    setTitle(chapterTitle);
    setDue('');
    setBusy(false);
    setError('');
    setDone(null);
  }, [open]);

  const chosen = classes.filter((item) => selected.includes(item.id));
  const studentTotal = chosen.reduce((total, item) => total + item.student_count, 0);
  const consequence =
    chosen.length === 0
      ? 'Pick who can see this chapter.'
      : chosen.length === 1
        ? `When you assign, ${studentTotal} ${plural(studentTotal, 'student')} in ${chosen[0].name} can open this chapter tonight. Until then, no one can.`
        : `When you assign, ${studentTotal} students in ${chosen.length} classes can open this chapter tonight. Until then, no one can.`;
  const submitLabel = busy
    ? 'Assigning…'
    : chosen.length === 0
      ? 'Choose a class'
      : chosen.length === 1
        ? `Assign to ${chosen[0].name}`
        : `Assign to ${chosen.length} classes`;

  function toggle(id: string) {
    setSelected((current) =>
      current.includes(id) ? current.filter((item) => item !== id) : [...current, id],
    );
  }

  async function submit() {
    if (busy || chosen.length === 0) return;
    setBusy(true);
    setError('');
    try {
      for (const classroom of chosen) {
        await createAssignmentRequest(classroom.id, {
          chapter_id: chapterId,
          title: title.trim() || null,
          due_at: due ? new Date(`${due}T23:59:59`).toISOString() : null,
        });
      }
      setDone({
        names: chosen.map((item) => item.name),
        students: studentTotal,
      });
      onAssigned();
    } catch (err) {
      setError(messageOf(err, 'The assignment was not made.'));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Assign to a class"
      footer={
        done ? (
          <>
            <button type="button" className="button button-ghost" onClick={onClose}>
              Done
            </button>
            {chosen[0] && (
              <Link to={`/teacher/classes/${chosen[0].id}`} className="studio-text-link">
                Open {chosen[0].name}
              </Link>
            )}
          </>
        ) : (
          <>
            <button type="button" className="button button-ghost" onClick={onClose}>
              Cancel
            </button>
            <button
              type="button"
              className="button button-primary"
              onClick={() => void submit()}
              disabled={busy || chosen.length === 0}
            >
              {submitLabel}
            </button>
          </>
        )
      }
    >
      {done ? (
        <div className="teacher-assign-done">
          <p>Assigned to {done.names.join(', ')}.</p>
          <p className="muted">
            {done.students} {plural(done.students, 'student')} can see it now.
          </p>
        </div>
      ) : classes.length === 0 ? (
        <div className="teacher-assign-done">
          <p>You have no class to assign to yet.</p>
          <Link to="/teacher" className="studio-text-link">
            Create a class
          </Link>
        </div>
      ) : (
        <div className="modal-form">
          <p className="teacher-assign-chapter">
            <strong>{chapterTitle}</strong>
            <span className="muted">
              {' '}
              {classes.length} {plural(classes.length, 'class', 'classes')} can take it
            </span>
          </p>
          <fieldset className="teacher-assign-classes">
            <legend>Class</legend>
            {classes.map((classroom) => (
              <label key={classroom.id} className="teacher-assign-row">
                <input
                  type="checkbox"
                  checked={selected.includes(classroom.id)}
                  onChange={() => toggle(classroom.id)}
                  disabled={busy}
                />
                <span className="teacher-assign-row-name">{classroom.name}</span>
                <span className="muted">
                  {classroom.student_count} {plural(classroom.student_count, 'student')}
                </span>
              </label>
            ))}
          </fieldset>
          <label className="field">
            <span>Assignment title</span>
            <input
              type="text"
              value={title}
              onChange={(event) => setTitle(event.target.value)}
              maxLength={160}
              disabled={busy}
            />
          </label>
          <label className="field">
            <span>Due</span>
            <input
              type="date"
              value={due}
              onChange={(event) => setDue(event.target.value)}
              disabled={busy}
            />
          </label>
          <p className="teacher-assign-consequence">{consequence}</p>
          {error && (
            <p className="inline-error" role="alert">
              The assignment was not made. {error}
            </p>
          )}
        </div>
      )}
    </Modal>
  );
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

function QuestionFields({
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

function QuestionRead({ question }: { question: ApiTeacherChapterQuestion }) {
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

export function TeacherChapterPage({ chapterId }: { chapterId: string }) {
  const toast = useToast();
  const [detail, setDetail] = useState<ApiTeacherChapterDetail | null>(null);
  const [assignmentCount, setAssignmentCount] = useState<number | null>(null);
  const [classes, setClasses] = useState<TeacherClassCard[]>([]);
  const [loadFailed, setLoadFailed] = useState(false);
  const [editing, setEditing] = useState(false);
  const [assignOpen, setAssignOpen] = useState(false);
  const [titleDraft, setTitleDraft] = useState('');
  const [languageDraft, setLanguageDraft] = useState('en');
  const [drafts, setDrafts] = useState<Record<string, QuestionDraft>>({});
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState('');
  const [textbookDraft, setTextbookDraft] = useState('');
  const [contentKindDraft, setContentKindDraft] = useState('');
  const [glossaryDraft, setGlossaryDraft] = useState('');
  const [removingId, setRemovingId] = useState('');

  function resetDrafts(result: ApiTeacherChapterDetail) {
    setTitleDraft(result.title);
    setLanguageDraft(result.language || 'en');
    setDrafts(makeDrafts(result));
    setTextbookDraft(result.textbook_text ?? '');
    setContentKindDraft(result.content_kind ?? '');
    setGlossaryDraft(glossaryDraftFrom(result.glossary));
  }

  const refreshGate = useCallback(async () => {
    try {
      const list = await teacherChaptersRequest();
      const found = list.find((item) => item.id === chapterId);
      setAssignmentCount(found ? found.assignment_count : null);
    } catch {
      setAssignmentCount(null);
    }
  }, [chapterId]);

  const load = useCallback(async () => {
    setLoadFailed(false);
    try {
      const result = await teacherChapterRequest(chapterId);
      setDetail(result);
      resetDrafts(result);
    } catch {
      setLoadFailed(true);
      return;
    }
    void refreshGate();
    try {
      const overview = await teacherOverviewRequest();
      setClasses(overview.classes);
    } catch {
      setClasses([]);
    }
  }, [chapterId, refreshGate]);

  useEffect(() => {
    void load();
  }, [load]);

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
    resetDrafts(detail);
    setSaveError('');
    setEditing(true);
  }

  function stopEditing() {
    if (!detail) return;
    resetDrafts(detail);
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
    resetDrafts(result);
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
  function applyInstructionEdit(updated: ApiTeacherChapterQuestion) {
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
      setSaveError(messageOf(err, 'The chapter did not save. Try again.'));
    } finally {
      setSaving(false);
    }
  }

  if (loadFailed) {
    return (
      <StudioError
        title="The chapter did not open"
        message="The chapter did not load. Try again."
        backTo="/teacher"
        backLabel="Back to the studio"
        onRetry={() => void load()}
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
            <span>{detail.subject_name}</span>
            <span>{detail.class_level}</span>
            <span>{adminLanguageLabel(detail.language)}</span>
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
      </header>

      <GateStrip assignmentCount={assignmentCount} />

      {!detail.can_edit && (
        <p className="soft-note teacher-chapter-note">
          This chapter is in the shared library. You can read it here; only its author can
          edit it.
        </p>
      )}

      {detail.summary.trim() && (
        <section className="teacher-chapter-summary" aria-labelledby="chapter-summary-heading">
          <h2 id="chapter-summary-heading">Summary</h2>
          <p>{detail.summary}</p>
        </section>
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
            Add questions
          </Link>
        </section>
      ) : (
        <>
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
                    <QuestionFields
                      chapterId={chapterId}
                      question={question}
                      draft={draft}
                      chapterLanguage={detail.language || 'en'}
                      saving={saving}
                      onDraft={(patch) => updateDraft(question.id, patch)}
                      onSide={(side, patch) => updateSide(question.id, side, patch)}
                      onApplied={applyInstructionEdit}
                    />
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
                    <QuestionRead question={question} />
                  </>
                )}
              </li>
            );
          })}
        </ol>
        {detail.can_edit && (
          <button
            type="button"
            className="button button-ghost button-small teacher-edit-questions"
            onClick={startEditing}
          >
            <Pencil size={16} aria-hidden="true" />
            Edit questions
          </button>
        )}
      </>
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

    <div className="teacher-action-bar">
      {editing && (
        <button
          type="button"
          className="button button-ghost"
          onClick={stopEditing}
          disabled={saving}
        >
          Cancel
        </button>
      )}
      <button
        type="button"
        className="button button-primary teacher-action-primary"
        onClick={editing ? () => void save() : () => setAssignOpen(true)}
        disabled={editing ? saving || !dirty || !complete : false}
      >
        {editing ? (
          saving ? (
            <>
              <Loader2 size={18} className="spin" aria-hidden="true" />
              Saving…
            </>
          ) : (
            'Save changes'
          )
        ) : (
          'Assign to class'
        )}
      </button>
      {!editing && (
        <p className="teacher-action-fine-print">
          Assignment is the only publish. There is no draft.
        </p>
      )}
    </div>

    <AssignSheet
      open={assignOpen}
      onClose={() => setAssignOpen(false)}
      classes={classes}
      chapterId={chapterId}
      chapterTitle={detail.title}
      onAssigned={() => void refreshGate()}
    />
    </div>
  );
}
