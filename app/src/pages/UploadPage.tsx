import { messageOf } from '../lib/errors';
import { CLASS_LEVELS, DEFAULT_CLASS_LEVEL } from '../lib/classes';
import { useEffect, useRef, useState } from 'react';
import {
  ArrowLeft,
  Camera,
  FileText,
  Loader2,
  Trash2,
  UploadCloud,
} from 'lucide-react';
import { Link, navigate } from '../lib/router';
import { useAuth } from '../lib/auth';
import {
  extractJobRequest,
  extractJobStatusRequest,
  homeRequest,
  importMaterialRequest,
  materialLimitsRequest,
  type ApiComparisonSide,
  type ApiExtractedQuestion,
  type ApiMaterialExtraction,
  type ApiSubject,
} from '../lib/api';
import {
  ChaptersNote,
  CorrectionBlock,
  GlossaryList,
  PagesDiscardList,
  TextbookBlock,
  UnitsList,
  waitForJobResult,
} from './UploadReview';

type SourceTab = 'text' | 'photos';

const DEFAULT_MAX_PAGES = 60;
const MAX_KEY_POINTS = 8;

type ReviewQuestion = ApiExtractedQuestion & { reviewKey: string };

let reviewKeySeed = 0;

function createReviewQuestion(item: ApiExtractedQuestion): ReviewQuestion {
  reviewKeySeed += 1;
  return { ...item, reviewKey: `review-${reviewKeySeed}` };
}

function normalizeExtractedQuestion(item: ApiExtractedQuestion): ApiExtractedQuestion {
  return {
    ...item,
    question: item.question ?? '',
    answer: item.answer ?? '',
    key_points: Array.isArray(item.key_points) ? item.key_points : [],
    required_words: Array.isArray(item.required_words) ? item.required_words : [],
    comparison: item.comparison
      ? {
          left: {
            label: item.comparison.left?.label ?? '',
            points: item.comparison.left?.points ?? [],
          },
          right: {
            label: item.comparison.right?.label ?? '',
            points: item.comparison.right?.points ?? [],
          },
        }
      : null,
  };
}

function cleanPoints(points: string[]): string[] {
  return points.map((point) => point.trim()).filter(Boolean).slice(0, MAX_KEY_POINTS);
}

function cleanExtractedQuestion(item: ReviewQuestion): ApiExtractedQuestion {
  const { reviewKey: _reviewKey, ...base } = item;
  return {
    ...base,
    question: base.question.trim(),
    answer: base.answer.trim(),
    key_points: cleanPoints(base.key_points),
    required_words: Array.isArray(base.required_words) ? base.required_words : [],
    comparison: base.comparison
      ? {
          left: {
            label: base.comparison.left.label.trim(),
            points: cleanPoints(base.comparison.left.points),
          },
          right: {
            label: base.comparison.right.label.trim(),
            points: cleanPoints(base.comparison.right.points),
          },
        }
      : base.comparison ?? null,
  };
}

function hasIncompleteComparison(item: ApiExtractedQuestion): boolean {
  const comparison = item.comparison;
  if (!comparison) return false;
  return (
    !comparison.left.label.trim() ||
    !comparison.right.label.trim() ||
    !comparison.left.points.some((point) => point.trim()) ||
    !comparison.right.points.some((point) => point.trim())
  );
}

export function UploadPage() {
  const { user } = useAuth();
  const [tab, setTab] = useState<SourceTab>('photos');
  const [text, setText] = useState('');
  const [title, setTitle] = useState('');
  const [files, setFiles] = useState<File[]>([]);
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
  const fileInputRef = useRef<HTMLInputElement>(null);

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
        setSubjectId(
          (current) => current || home.focus?.subject.id || home.subjects[0]?.id || '',
        );
      })
      .catch(() => {
        if (!cancelled) setError('Could not load your subjects. Check your connection and try again.');
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const sourceReady = tab === 'text' ? text.trim().length >= 20 : files.length > 0;
  const includedQuestions = questions.filter(
    (item) => !(item.page_index && discardedPages.includes(item.page_index)),
  );
  const missingFields = includedQuestions.some(
    (item) =>
      !item.question.trim() ||
      !item.answer.trim() ||
      hasIncompleteComparison(item),
  );

  function addFiles(incoming: FileList | null) {
    if (!incoming) return;
    const next = Array.from(incoming).filter(
      (file) =>
        file.type.startsWith('image/') ||
        file.type === 'application/pdf' ||
        file.name.toLowerCase().endsWith('.pdf'),
    );
    const merged = [...files, ...next];
    if (merged.length > maxPages) {
      setError(`You can add up to ${maxPages} pages at a time.`);
    }
    setFiles(merged.slice(0, maxPages));
  }

  async function readQuestions() {
    if (!sourceReady || busy) return;
    setBusy(true);
    setError('');
    setJobStage('queued');
    try {
      const job = await extractJobRequest({
        text: tab === 'text' ? text : undefined,
        files: tab === 'photos' ? files : undefined,
        title: title.trim() || undefined,
        subject_id: subjectId || undefined,
      });
      const extraction = await waitForJobResult(job.job_id, setJobStage);
      const normalized = (extraction.questions ?? []).map(normalizeExtractedQuestion);
      setResult({ ...extraction, questions: normalized });
      setQuestions(normalized.map(createReviewQuestion));
      setDiscardedPages(
        (extraction.pages ?? []).filter((page) => page.suggested_discard).map((page) => page.page_index),
      );
      setExcludedUnits([]);
      setTitle(extraction.title);
      if (!subjectId && subjects[0]) setSubjectId(subjects[0].id);
    } catch (err) {
      setError(messageOf(err, 'That material could not be read.'));
    } finally {
      setBusy(false);
      setJobStage('');
    }
  }

  async function saveChapter() {
    if (!result || !subjectId || importing || missingFields || includedQuestions.length === 0) return;
    const cleaned = includedQuestions.map(cleanExtractedQuestion);
    setImporting(true);
    setError('');
    try {
      const imported = await importMaterialRequest({
        title: result.title.trim(),
        class_level: classLevel,
        subject_id: subjectId,
        upload_id: result.upload_id || undefined,
        questions: cleaned,
        textbook_text: result.textbook_text || undefined,
        content_kind: result.content_kind || undefined,
        glossary: result.glossary?.length ? result.glossary : undefined,
        units: (result.units ?? []).filter((_, unitIndex) => !excludedUnits.includes(unitIndex)),
        discarded_page_indexes: discardedPages,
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

      {!result && (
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
          </div>

          {tab === 'text' ? (
            <label className="field upload-text-field">
              <span>Questions and answers</span>
              <textarea
                value={text}
                onChange={(event) => {
                  setText(event.target.value);
                  setError('');
                }}
                rows={7}
                placeholder={'Q1. What is photosynthesis?\nAns. Photosynthesis is the process in which green plants make food using sunlight.'}
              />
            </label>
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
                  <strong>{files.length ? `${files.length} file${files.length === 1 ? '' : 's'} ready` : `Add up to ${maxPages} pages`}</strong>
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
              <select value={classLevel} onChange={(event) => setClassLevel(event.target.value)}>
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
                value={subjectId}
                onChange={(event) => setSubjectId(event.target.value)}
                disabled={!subjects.length}
              >
                {!subjects.length && <option value="">Loading subjects…</option>}
                {subjects.map((subject) => (
                  <option key={subject.id} value={subject.id}>
                    {subject.name}
                  </option>
                ))}
              </select>
            </label>
          </div>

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
              onClick={() => void readQuestions()}
              disabled={!sourceReady || busy}
            >
              {busy ? (
                <>
                  <Loader2 size={18} className="spin" aria-hidden="true" />{' '}
                  {jobStage === 'reading' ? 'Reading your pages…' : 'Reading your questions…'}
                </>
              ) : (
                'Read questions'
              )}
            </button>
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
              <select value={classLevel} onChange={(event) => setClassLevel(event.target.value)}>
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
                value={subjectId}
                onChange={(event) => setSubjectId(event.target.value)}
                disabled={!subjects.length}
              >
                {!subjects.length && <option value="">Loading subjects…</option>}
                {subjects.map((subject) => (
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
              {result.images.length} page photo{result.images.length === 1 ? '' : 's'} saved with
              this chapter. You can retry the questions without uploading again.
            </p>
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

                  <label className="field review-field">
                    <span>Answer</span>
                    <textarea
                      value={item.answer}
                      onChange={(event) =>
                        updateQuestion(index, { answer: event.target.value })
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
                                  updateComparison(index, side, {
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
                                  updateComparison(index, side, {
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
                          updateQuestion(index, {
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
                !subjectId || importing || includedQuestions.length === 0 || missingFields
              }
              aria-describedby={missingFields ? 'review-blank-note' : undefined}
            >
              {importing ? (
                <>
                  <Loader2 size={18} className="spin" aria-hidden="true" /> Saving your chapter…
                </>
              ) : (
                'Save chapter'
              )}
            </button>
          </div>
        </section>
      )}

    </div>
  );
}
