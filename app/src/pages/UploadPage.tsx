import { messageOf } from '../lib/errors';
import { CLASS_LEVELS, DEFAULT_CLASS_LEVEL } from '../lib/classes';
import { useEffect, useRef, useState } from 'react';
import { ArrowLeft, ChevronDown, Loader2 } from 'lucide-react';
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
  CurveballList,
  GlossaryList,
  PagesDiscardList,
  SectionModes,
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
import { UploadQuestionCard } from './UploadQuestionCard';

import { UploadSourceSection, type SourceTab } from './UploadSourceSection';

const DEFAULT_MAX_PAGES = 60;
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
  const [savingSpeech, setSavingSpeech] = useState(false);
  const speechSaveRef = useRef(false);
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
    // Speech saving is not cancellable reading: it never shows the reading
    // screen (whose Cancel only invalidates the read token), and the
    // in-flight ref keeps a second save from starting even if busy clears.
    if (busy || speechSaveRef.current) return;
    speechSaveRef.current = true;
    const token = ++readTokenRef.current;
    setSavingSpeech(true);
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
      if (readTokenRef.current !== token) return;
      navigate(
        user?.role === 'teacher'
          ? `/teacher/chapters/${encodeURIComponent(saved.chapter_id)}`
          : `/learn/${encodeURIComponent(saved.chapter_id)}`,
      );
    } catch (err) {
      if (readTokenRef.current !== token) return;
      setError(messageOf(err, 'That speech could not be saved.'));
    } finally {
      speechSaveRef.current = false;
      setSavingSpeech(false);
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
    // A dictated index would point at the wrong answer after the list
    // shifts; stop dictation before the removal lands.
    dictation.stop();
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

      {busy && !result && !savingSpeech && <ReadingState stage={jobStage} onCancel={cancelRead} />}

      {!result && (!busy || savingSpeech) && (
        <UploadSourceSection
          tab={tab}
          onTabChange={setTab}
          text={text}
          onTextChange={(value) => {
            setText(value);
            setError('');
          }}
          speechFiles={speechFiles}
          onSpeechFiles={(list) => addFiles(list, true)}
          files={files}
          maxPages={maxPages}
          onAddFiles={(list) => addFiles(list)}
          onRemoveFile={(index) =>
            setFiles((current) => current.filter((_, i) => i !== index))
          }
          fileInputRef={fileInputRef}
          classLevel={classLevel}
          onClassLevelChange={(level) => {
            setClassLevel(level);
            setSubjectId(subjects.find((s) => s.class_level === level)?.id ?? subjects[0]?.id ?? '');
          }}
          effectiveSubjectId={effectiveSubjectId}
          subjectOptions={subjectOptions}
          onSubjectChange={setSubjectId}
          existingChapters={existingChapters}
          existingChapterId={existingChapterId}
          onExistingChapterChange={setExistingChapterId}
          isTeacher={user?.role === 'teacher'}
          title={title}
          onTitleChange={setTitle}
          error={error}
          busy={busy}
          jobStage={jobStage}
          sourceReady={sourceReady}
          onPrimary={() => (tab === 'speech' ? saveSpeech() : readQuestions())}
        />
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
              <span className="ink-select-wrap">
                <select className="ink-select" value={classLevel} onChange={(event) => { const level = event.target.value; setClassLevel(level); setSubjectId(subjects.find((s) => s.class_level === level)?.id ?? subjects[0]?.id ?? ''); }}>
                {CLASS_LEVELS.map((level) => (
                  <option key={level} value={level}>
                    {level}
                  </option>
                ))}
              </select>
                <ChevronDown size={16} aria-hidden="true" className="ink-select-chevron" />
              </span>
            </label>
            <label className="field">
              <span>Subject</span>
              <span className="ink-select-wrap">
                <select className="ink-select"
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
                <ChevronDown size={16} aria-hidden="true" className="ink-select-chevron" />
              </span>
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
            {questions.map((item, index) => (
              <UploadQuestionCard
                key={item.reviewKey}
                item={item}
                index={index}
                onUpdate={(patch) => updateQuestion(index, patch)}
                onUpdateComparison={(side, patch) => updateComparison(index, side, patch)}
                onRemove={() => removeQuestion(index)}
                dictating={dictatingIndex === index}
                dictationErrorMessage={
                  dictationError?.index === index ? dictationError.message : null
                }
                dictationSupported={dictation.supported}
                onToggleDictation={() => dictation.toggle(index, item.answer)}
                onAnswerChange={(value) => {
                  // Typing while dictating would be overwritten by the next
                  // speech result (rebuilt from the pre-dictation text).
                  if (dictatingIndex !== null) dictation.stop();
                  dictation.clearError();
                  updateQuestion(index, { answer: value });
                }}
              />
            ))}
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
