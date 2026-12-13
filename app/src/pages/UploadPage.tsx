import { messageOf } from '../lib/errors';
import { CLASS_LEVELS, DEFAULT_CLASS_LEVEL } from '../lib/classes';
import { useEffect, useRef, useState } from 'react';
import {
  ArrowLeft,
  Camera,
  FileText,
  Loader2,
  Mic,
  Trash2,
  UploadCloud,
} from 'lucide-react';
import { useAnswerDictation } from './useAnswerDictation';
import { Link, navigate } from '../lib/router';
import { useAuth } from '../lib/auth';
import { plural } from '../lib/plural';
import {
  createSubmissionRequest,
  extractJobRequest,
  extractJobStatusRequest,
  homeRequest,
  importMaterialRequest,
  importSpeechPagesRequest,
  importSpeechRequest,
  materialLimitsRequest,
  teacherChaptersRequest,
  type ApiComparisonSide,
  type ApiExtractedQuestion,
  type ApiMaterialExtraction,
  type ApiSubject,
} from '../lib/api';
import {
  ChaptersNote,
  ComparisonOrKeyPoints,
  CorrectionBlock,
  CurveballList,
  GlossaryList,
  PagesDiscardList,
  SectionModes,
  SpeechPagesPicker,
  TextbookBlock,
  UnitsList,
  createReviewQuestion,
  cleanExtractedQuestion,
  hasIncompleteComparison,
  normalizeExtractedQuestion,
  waitForJobResult,
  READ_CANCELLED,
  ReadingState,
  type ReviewQuestion,
} from './UploadReview';
import {
  cleanExtractedQuestion,
  createReviewQuestion,
  hasIncompleteComparison,
  normalizeExtractedQuestion,
  type ReviewQuestion,
} from './uploadQuestions';
import { UploadQuestionCard } from './UploadQuestionCard';

type SourceTab = 'text' | 'photos' | 'speech';

const DEFAULT_MAX_PAGES = 60;
let reviewKeySeed = 0;

export function UploadPage() {
  const { user } = useAuth();
  const [tab, setTab] = useState<SourceTab>('photos');
  const [text, setText] = useState('');
  const [title, setTitle] = useState('');
  const [files, setFiles] = useState<File[]>([]);
  const [speechFiles, setSpeechFiles] = useState<File[]>([]);
  const [maxPages, setMaxPages] = useState(DEFAULT_MAX_PAGES);
  const [subjects, setSubjects] = useState<ApiSubject[]>([]);
  const [subjectId, setSubjectId] = useState('');
  const [classLevel, setClassLevel] = useState(user?.class_level ?? DEFAULT_CLASS_LEVEL);
  const [busy, setBusy] = useState(false);
  const [importing, setImporting] = useState(false);
  const [error, setError] = useState('');
  const [result, setResult] = useState<ApiMaterialExtraction | null>(null);
  const [questions, setQuestions] = useState<ReviewQuestion[]>([]);
  const [reviewPageUrls, setReviewPageUrls] = useState<string[]>([]);
  const [discardedPages, setDiscardedPages] = useState<number[]>([]);
  const [excludedUnits, setExcludedUnits] = useState<number[]>([]);
  const [jobStage, setJobStage] = useState('');
  const [existingChapters, setExistingChapters] = useState<{ id: string; title: string }[]>([]);
  const [existingChapterId, setExistingChapterId] = useState('');
  const [sectionModes, setSectionModes] = useState<Record<string, string>>({
    textbook: 'keep',
    questions: 'append',
    glossary: 'append',
    units: 'append',
    curveball: 'append',
  });
  const [keptCurveball, setKeptCurveball] = useState<number[]>([]);
  const [sentNote, setSentNote] = useState('');
  const fileInputRef = useRef<HTMLInputElement>(null);
  // Per-question dictation (U3/S6): say the corrected answer into the same
  // field typing edits; the import payload is unchanged.
  const dictation = useAnswerDictation({
    language: user?.primary_language ?? undefined,
    onText: (index, value) => updateQuestion(index, { answer: value }),
  });
  const { dictatingIndex, error: dictationError } = dictation;

  useEffect(() => {
    if (tab !== 'photos' || files.length === 0) {
      setReviewPageUrls((current) => (current.length ? [] : current));
      return;
    }
    const urls = files.map((file) =>
      file.type.startsWith('image/') ? URL.createObjectURL(file) : '',
    );
    setReviewPageUrls(urls);
    return () => {
      for (const url of urls) if (url) URL.revokeObjectURL(url);
    };
  }, [files, tab]);

  useEffect(() => {
    let cancelled = false;
    materialLimitsRequest()
      .then((limits) => {
        if (!cancelled && Number.isFinite(limits.max_pages) && limits.max_pages > 0) {
          setMaxPages(limits.max_pages);
        }
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    let cancelled = false;
    homeRequest()
      .then((home) => {
        if (cancelled) return;
        setSubjects(home.subjects);
        if (user?.role !== 'teacher') {
          setExistingChapters(
            (home.chapters ?? [])
              .filter((item) => item.chapter.teacher_id)
              .map((item) => ({
                id: item.chapter.id,
                title: item.chapter.title,
              })),
          );
        }
        setSubjectId(
          (current) => current || home.subjects.find((s) => s.class_level === (user?.class_level ?? DEFAULT_CLASS_LEVEL))?.id || home.focus?.subject.id || home.subjects[0]?.id || '',
        );
      })
      .catch(() => {
        if (!cancelled) setError('Could not load your subjects. Check your connection and try again.');
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (user?.role !== 'teacher') return;
    let cancelled = false;
    teacherChaptersRequest()
      .then((chapters) => {
        if (!cancelled) {
          setExistingChapters(
            chapters.filter((chapter) => chapter.owned).map((chapter) => ({
              id: chapter.id,
              title: chapter.title,
            })),
          );
        }
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, [user?.role]);

  const sourceReady = tab === 'photos' ? files.length > 0 : text.trim().length >= 20;
  const visibleSubjects = subjects.filter((s) => !s.class_level || s.class_level === classLevel);
  const subjectOptions = visibleSubjects.length ? visibleSubjects : subjects;
  const effectiveSubjectId = subjectOptions.some((s) => s.id === subjectId) ? subjectId : subjectOptions[0]?.id ?? '';
  const includedQuestions = questions.filter(
    (item) => !(item.page_index && discardedPages.includes(item.page_index)),
  );
  const hasSectionContent = !!result && ((result.units ?? []).some((_, i) => !excludedUnits.includes(i)) || keptCurveball.length > 0 || (result.glossary?.length ?? 0) > 0 || !!result.textbook_text?.trim());
  const missingFields = includedQuestions.some(
    (item) =>
      !item.question.trim() ||
      !item.answer.trim() ||
      hasIncompleteComparison(item),
  );

  function addFiles(incoming: FileList | null, forSpeech = false) {
    if (!incoming) return;
    const next = Array.from(incoming).filter(
      (file) =>
        file.type.startsWith('image/') ||
        file.type === 'application/pdf' ||
        file.name.toLowerCase().endsWith('.pdf'),
    );
    const merged = [...(forSpeech ? speechFiles : files), ...next];
    if (merged.length > maxPages) {
      setError(`You can add up to ${maxPages} pages at a time.`);
    }
    if (forSpeech) setSpeechFiles(merged.slice(0, maxPages));
    else setFiles(merged.slice(0, maxPages));
  }

  const readTokenRef = useRef(0);

  function cancelRead() {
    readTokenRef.current += 1;
    setBusy(false);
    setJobStage('');
  }

  async function readQuestions() {
    if (!sourceReady || busy) return;
    const token = ++readTokenRef.current;
    setBusy(true);
    setError('');
    setJobStage('queued');
    try {
      const job = await extractJobRequest({
        text: tab === 'text' ? text : undefined,
        files: tab === 'photos' ? files : undefined,
        title: title.trim() || undefined,
        subject_id: effectiveSubjectId || undefined,
      });
      const extraction = await waitForJobResult(job.job_id, setJobStage, () =>
        readTokenRef.current === token,
      );
      if (readTokenRef.current !== token) return;
      const normalized = (extraction.questions ?? []).map(normalizeExtractedQuestion);
      setResult({ ...extraction, questions: normalized });
      setQuestions(normalized.map(createReviewQuestion));
      setDiscardedPages(
        (extraction.pages ?? []).filter((page) => page.suggested_discard).map((page) => page.page_index),
      );
      setExcludedUnits([]);
      setKeptCurveball([]);
      setSentNote('');
      setTitle(extraction.title);
      if (!subjectId && subjects[0]) setSubjectId(subjects[0].id);
    } catch (err) {
      if (readTokenRef.current !== token) return;
      if (err instanceof Error && err.message === READ_CANCELLED) return;
      setError(messageOf(err, 'That material could not be read.'));
    } finally {
      if (readTokenRef.current === token) {
        setBusy(false);
        setJobStage('');
      }
    }
  }

  async function saveSpeech() {
    if (busy) return;
    setBusy(true);
    setError('');
    const speechTitle = title.trim() || 'My speech';
    const attachChapter =
      existingChapterId && user?.role === 'teacher' ? existingChapterId : undefined;
    try {
      const saved =
        speechFiles.length > 0
          ? await importSpeechPagesRequest({
              title: speechTitle,
              subject_id: attachChapter ? undefined : effectiveSubjectId,
              chapter_id: attachChapter,
              files: speechFiles,
            })
          : await importSpeechRequest({
              title: speechTitle,
              text,
              subject_id: attachChapter ? undefined : effectiveSubjectId,
              chapter_id: attachChapter,
            });
      navigate(
        user?.role === 'teacher'
          ? `/teacher/chapters/${encodeURIComponent(saved.chapter_id)}`
          : `/learn/${encodeURIComponent(saved.chapter_id)}`,
      );
    } catch (err) {
      setError(messageOf(err, 'That speech could not be saved.'));
      setBusy(false);
    }
  }

  async function saveChapter() {
    if (!result || !effectiveSubjectId || importing || missingFields || (includedQuestions.length === 0 && !hasSectionContent)) return;
    const cleaned = includedQuestions.map(cleanExtractedQuestion);
    setImporting(true);
    setError('');
    try {
      const payload = {
        title: result.title.trim(),
        class_level: classLevel,
        subject_id: effectiveSubjectId,
        upload_id: result.upload_id || undefined,
        questions: cleaned,
        textbook_text: result.textbook_text || undefined,
        content_kind: result.content_kind || undefined,
        glossary: result.glossary?.length ? result.glossary : undefined,
        units: (result.units ?? []).filter((_, unitIndex) => !excludedUnits.includes(unitIndex)),
        discarded_page_indexes: discardedPages,
        curveball: (result.curveball ?? [])
          .filter(
            (item, itemIndex) =>
              keptCurveball.includes(itemIndex) &&
              !(item.page_index && discardedPages.includes(item.page_index)),
          )
          .map((item) => cleanExtractedQuestion(createReviewQuestion(item))),
      };
      if (existingChapterId && user?.role !== 'teacher') {
        await createSubmissionRequest(existingChapterId, payload);
        setSentNote('Sent to your teacher. It goes live after they approve it.');
        setImporting(false);
        return;
      }
      const imported = await importMaterialRequest({
        ...payload,
        chapter_id: existingChapterId || undefined,
        section_modes: existingChapterId ? sectionModes : undefined,
      });
      navigate(
        user?.role === 'teacher'
          ? `/teacher/chapters/${encodeURIComponent(imported.chapter_id)}`
          : `/learn/${encodeURIComponent(imported.chapter_id)}`,
      );
    } catch (err) {
      setError(messageOf(err, 'That chapter could not be saved.'));
      setImporting(false);
    }
  }

  function updateQuestion(index: number, patch: Partial<ApiExtractedQuestion>) {
    setQuestions((current) =>
      current.map((item, itemIndex) =>
        itemIndex === index ? { ...item, ...patch } : item,
      ),
    );
  }

  function updateComparison(
    index: number,
    side: 'left' | 'right',
    patch: Partial<ApiComparisonSide>,
  ) {
    setQuestions((current) =>
      current.map((item, itemIndex) => {
        if (itemIndex !== index || !item.comparison) return item;
        return {
          ...item,
          comparison: {
            ...item.comparison,
            [side]: { ...item.comparison[side], ...patch },
          },
        };
      }),
    );
  }

  function removeQuestion(index: number) {
    setQuestions((current) => current.filter((_, itemIndex) => itemIndex !== index));
  }

  return (
    <div className="page upload-page">
      <Link to={user?.role === 'teacher' ? '/teacher' : '/'} className="back-link">
        <ArrowLeft size={17} /> {user?.role === 'teacher' ? 'Studio' : 'Home'}
      </Link>

      <header className="upload-hero">
        <div>
          <h1>
            {user?.role === 'teacher' ? (
              <>
                Add a <span className="highlighter">chapter.</span>
              </>
            ) : (
              <>
                Add your own <span className="highlighter">questions.</span>
              </>
            )}
          </h1>
          <p className="page-lead">
            {user?.role === 'teacher'
              ? 'Paste the questions or photograph the page. Students recite them one at a time.'
              : 'Paste the questions or photograph the page. You recite them one at a time.'}
          </p>
        </div>
      </header>

      {busy && !result && <ReadingState stage={jobStage} onCancel={cancelRead} />}

      {!result && !busy && (
        <section className="notes-editor-card" aria-busy={busy}>
          <div className="source-switch" role="tablist" aria-label="Where are your questions?">
            <button
              type="button"
              role="tab"
              aria-selected={tab === 'photos'}
              className={tab === 'photos' ? 'is-selected' : ''}
              onClick={() => setTab('photos')}
            >
              <Camera size={16} aria-hidden="true" /> Photos
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={tab === 'text'}
              className={tab === 'text' ? 'is-selected' : ''}
              onClick={() => setTab('text')}
            >
              <FileText size={16} aria-hidden="true" /> Paste text
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={tab === 'speech'}
              className={tab === 'speech' ? 'is-selected' : ''}
              onClick={() => setTab('speech')}
            >
              <Mic size={16} aria-hidden="true" /> Speech / debate
            </button>
          </div>

          {tab !== 'photos' ? (
            <>
              <label className="field upload-text-field">
                <span>
                  {tab === 'speech'
                    ? 'Your speech or debate points'
                    : 'Questions and answers'}
                </span>
                <textarea
                  value={text}
                  onChange={(event) => {
                    setText(event.target.value);
                    setError('');
                  }}
                  rows={7}
                  placeholder={
                    tab === 'speech'
                      ? '- First point of the speech\n- Second point\n- Closing line'
                      : 'Q1. What is photosynthesis?\nAns. Photosynthesis is the process in which green plants make food using sunlight.'
                  }
                />
              </label>
              {tab === 'speech' && (
                <SpeechPagesPicker
                  files={speechFiles}
                  onFiles={(list) => addFiles(list, true)}
                />
              )}
            </>
          ) : (
            <div className="upload-photo-body">
              <input
                ref={fileInputRef}
                type="file"
                accept="image/*,application/pdf,.pdf"
                multiple
                hidden
                onChange={(event) => addFiles(event.target.files)}
              />
              <button
                type="button"
                className="drop-zone photo-zone"
                onClick={() => fileInputRef.current?.click()}
              >
                <span className="drop-icon">
                  <UploadCloud size={22} aria-hidden="true" />
                </span>
                <div>
                  <strong>{files.length ? `${files.length} ${plural(files.length, 'file')} ready` : `Add up to ${maxPages} pages`}</strong>
                  <p className="muted">
                    Photos or a PDF. Straight, bright pages read best.
                  </p>
                </div>
              </button>
              {files.length > 0 && (
                <ul className="photo-list">
                  {files.map((file, index) => (
                    <li key={`${file.name}-${index}`} className="photo-chip">
                      <span>{file.name}</span>
                      <button
                        type="button"
                        className="icon-button"
                        aria-label={`Remove ${file.name}`}
                        onClick={() => setFiles((current) => current.filter((_, i) => i !== index))}
                      >
                        <Trash2 size={14} aria-hidden="true" />
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}

          <div className="field-row">
            <label className="field">
              <span>Class</span>
              <select value={classLevel} onChange={(event) => { const level = event.target.value; setClassLevel(level); setSubjectId(subjects.find((s) => s.class_level === level)?.id ?? subjects[0]?.id ?? ''); }}>
                {CLASS_LEVELS.map((level) => (
                  <option key={level} value={level}>
                    {level}
                  </option>
                ))}
              </select>
            </label>
            <label className="field">
              <span>Subject</span>
              <select
                value={effectiveSubjectId}
                onChange={(event) => setSubjectId(event.target.value)}
                disabled={!subjectOptions.length}
              >
                {!subjectOptions.length && <option value="">Loading subjects…</option>}
                {subjectOptions.map((subject) => (
                  <option key={subject.id} value={subject.id}>
                    {subject.name}
                  </option>
                ))}
              </select>
            </label>
          </div>

          {existingChapters.length > 0 && (
            <label className="field">
              <span>Add to an existing chapter (optional)</span>
              <select
                value={existingChapterId}
                onChange={(event) => setExistingChapterId(event.target.value)}
              >
                <option value="">New chapter</option>
                {existingChapters.map((chapter) => (
                  <option key={chapter.id} value={chapter.id}>
                    {chapter.title}
                  </option>
                ))}
              </select>
            </label>
          )}
          {existingChapterId && user?.role !== 'teacher' && (
            <p className="tiny-print">
              Your additions go to the teacher for review before they go live.
            </p>
          )}

          <label className="field">
            <span>Chapter name (optional)</span>
            <input
              value={title}
              onChange={(event) => setTitle(event.target.value)}
              placeholder="We will name it from the page"
              maxLength={160}
            />
          </label>

          {error && (
            <p className="inline-error" role="alert">
              {error}
            </p>
          )}

          <div className="upload-primary-bar">
            <button
              type="button"
              className="button button-primary button-large button-full"
              onClick={() => void (tab === 'speech' ? saveSpeech() : readQuestions())}
              disabled={
                busy ||
                (tab === 'speech'
                  ? !(text.trim().length >= 20 || speechFiles.length > 0) ||
                    (!existingChapterId && !effectiveSubjectId)
                  : !sourceReady)
              }
              aria-describedby={!sourceReady ? 'upload-read-reason' : undefined}
            >
              {busy ? (
                <>
                  <Loader2 size={18} className="spin" aria-hidden="true" />{' '}
                  {tab === 'speech'
                    ? 'Saving your speech…'
                    : jobStage === 'reading'
                      ? 'Reading your pages…'
                      : 'Reading your questions…'}
                </>
              ) : tab === 'speech' ? (
                'Save speech practice'
              ) : (
                'Read questions'
              )}
            </button>
            {!sourceReady && (
              <p className="upload-disabled-reason" id="upload-read-reason">
                Add a photo or paste your questions to continue.
              </p>
            )}
            <p className="tiny-print">
              The page is read by a model. Check the questions before you start; nothing is saved
              until you do.
            </p>
          </div>
        </section>
      )}

      {result && (
        <section className="notes-editor-card" aria-busy={importing}>
          <div className="upload-review-head">
            <div className="upload-review-title">
              <p className="card-kicker">{questions.length} questions found</p>
              <label className="field">
                <span>Chapter name</span>
                <input
                  value={result.title}
                  onChange={(event) => {
                    const value = event.target.value;
                    setResult((current) => (current ? { ...current, title: value } : current));
                    setTitle(value);
                  }}
                  placeholder="Chapter name"
                  maxLength={160}
                />
              </label>
            </div>
            <button
              type="button"
              className="button button-ghost button-small"
              onClick={() => {
                setResult(null);
                setQuestions([]);
                setDiscardedPages([]);
                setExcludedUnits([]);
                setError('');
              }}
            >
              Change material
            </button>
          </div>

          <div className="field-row">
            <label className="field">
              <span>Class</span>
              <select value={classLevel} onChange={(event) => { const level = event.target.value; setClassLevel(level); setSubjectId(subjects.find((s) => s.class_level === level)?.id ?? subjects[0]?.id ?? ''); }}>
                {CLASS_LEVELS.map((level) => (
                  <option key={level} value={level}>
                    {level}
                  </option>
                ))}
              </select>
            </label>
            <label className="field">
              <span>Subject</span>
              <select
                value={effectiveSubjectId}
                onChange={(event) => setSubjectId(event.target.value)}
                disabled={!subjectOptions.length}
              >
                {!subjectOptions.length && <option value="">Loading subjects…</option>}
                {subjectOptions.map((subject) => (
                  <option key={subject.id} value={subject.id}>
                    {subject.name}
                  </option>
                ))}
              </select>
            </label>
          </div>

          {((tab === 'photos' && reviewPageUrls.length > 0) ||
            (tab === 'text' && text.trim().length > 0)) && (
            <section className="upload-review-oracle" aria-label="Check against the page">
              <h3 className="review-kicker">Check against the page</h3>
              {tab === 'photos' && reviewPageUrls.length > 0 && (
                <div className="upload-review-pages">
                  {reviewPageUrls.map((url, pageIndex) =>
                    url ? (
                      <a
                        key={url}
                        className="upload-review-page"
                        href={url}
                        target="_blank"
                        rel="noreferrer"
                        aria-label={`Open page ${pageIndex + 1}`}
                      >
                        <img
                          src={url}
                          alt={`Page ${pageIndex + 1} of the uploaded material`}
                        />
                      </a>
                    ) : (
                      <span
                        key={`pdf-${pageIndex}`}
                        className="upload-review-page"
                        aria-label={`PDF file ${pageIndex + 1}`}
                      >
                        <span className="muted">PDF</span>
                      </span>
                    ),
                  )}
                </div>
              )}
              {tab === 'text' && text.trim().length > 0 && (
                <details className="upload-review-pasted">
                  <summary>Show the pasted text</summary>
                  <pre>{text}</pre>
                </details>
              )}
            </section>
          )}

          <ChaptersNote chapters={result.chapters} />
          {result.pages && result.pages.length > 0 && (
            <PagesDiscardList
              pages={result.pages}
              discarded={discardedPages}
              onToggle={(pageIndex, leaveOut) =>
                setDiscardedPages((current) =>
                  leaveOut
                    ? [...current, pageIndex]
                    : current.filter((number) => number !== pageIndex),
                )
              }
            />
          )}
          <TextbookBlock text={result.textbook_text} />
          <GlossaryList glossary={result.glossary} />
          {result.units && result.units.length > 0 && (
            <UnitsList
              units={result.units}
              excluded={excludedUnits}
              onToggle={(unitIndex, include) =>
                setExcludedUnits((current) =>
                  include
                    ? current.filter((number) => number !== unitIndex)
                    : [...current, unitIndex],
                )
              }
            />
          )}

          {result.images?.length > 0 && (
            <p className="tiny-print">
              {result.images.length} page {plural(result.images.length, 'photo')} saved with
              this chapter. You can retry the questions without uploading again.
            </p>
          )}

          {(result.curveball?.length ?? 0) > 0 && (
            <CurveballList
              items={result.curveball ?? []}
              kept={keptCurveball}
              onToggle={(itemIndex, keep) =>
                setKeptCurveball((current) =>
                  keep
                    ? [...current, itemIndex]
                    : current.filter((number) => number !== itemIndex),
                )
              }
            />
          )}
          {existingChapterId && user?.role === 'teacher' && (
            <SectionModes
              modes={sectionModes}
              onChange={(name, mode) =>
                setSectionModes((current) => ({ ...current, [name]: mode }))
              }
            />
          )}

          <ol className="extracted-list">
            {questions.map((item, index) => {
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
                <li key={item.reviewKey} className="extracted-item">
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
                        updateQuestion(index, {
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
                      onClick={() => removeQuestion(index)}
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
                        updateQuestion(index, { question: event.target.value })
                      }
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
                        onChange={(event) => {
                          dictation.clearError();
                          updateQuestion(index, { answer: event.target.value });
                        }}
                        rows={3}
                        placeholder="Answer"
                        aria-labelledby={`question-${index}-answer-label`}
                        aria-describedby={
                          dictatingIndex === index || dictationError?.index === index
                            ? `question-${index}-mic-note`
                            : undefined
                        }
                      />
                      {dictation.supported && (
                        <button
                          type="button"
                          className={`review-mic ${dictatingIndex === index ? 'is-listening' : ''}`}
                          onClick={() => dictation.toggle(index, item.answer)}
                          aria-label={
                            dictatingIndex === index
                              ? `Stop dictation for question ${index + 1}`
                              : `Say the answer to question ${index + 1}`
                          }
                          aria-pressed={dictatingIndex === index}
                        >
                          <Mic size={20} aria-hidden="true" />
                        </button>
                      )}
                    </div>
                    {dictatingIndex === index && (
                      <span className="review-note" id={`question-${index}-mic-note`}>
                        Listening — say the answer.
                      </span>
                    )}
                    {dictatingIndex !== index && dictationError?.index === index && (
                      <span
                        className="review-note"
                        id={`question-${index}-mic-note`}
                        role="alert"
                      >
                        {dictationError.message}
                      </span>
                    )}
                  </div>

                  <ComparisonOrKeyPoints
                    comparison={comparison ?? null}
                    keyPoints={item.key_points}
                    index={index}
                    onComparison={(side, patch) => updateComparison(index, side, patch)}
                    onKeyPoints={(value) =>
                      updateQuestion(index, { key_points: value.split('\n') })
                    }
                  />
                </li>
              );
            })}
          </ol>

          {error && (
            <p className="inline-error" role="alert">
              {error}
            </p>
          )}

          {questions.length === 0 && (
            <p className="inline-error" role="alert">
              No questions found. Check the material and try again.
            </p>
          )}

          {sentNote && (
            <p className="review-note" role="status">
              {sentNote}
            </p>
          )}

          <div className="upload-primary-bar">
            {missingFields && (
              <p className="review-blocker" id="review-blank-note" role="status">
                Write the missing questions and answers before saving.
              </p>
            )}
            <button
              type="button"
              className="button button-primary button-large button-full"
              onClick={() => void saveChapter()}
              disabled={
                !effectiveSubjectId || importing || (includedQuestions.length === 0 && !hasSectionContent) || missingFields
              }
              aria-describedby={missingFields ? 'review-blank-note' : undefined}
            >
              {importing ? (
                <>
                  <Loader2 size={18} className="spin" aria-hidden="true" /> Saving your chapter…
                </>
              ) : (
                existingChapterId && user?.role !== 'teacher'
                  ? 'Send to teacher'
                  : 'Save chapter'
              )}
            </button>
          </div>
        </section>
      )}

    </div>
  );
}
