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
  extractMaterialRequest,
  homeRequest,
  importMaterialRequest,
  materialLimitsRequest,
  type ApiMaterialExtraction,
  type ApiSubject,
} from '../lib/api';

type SourceTab = 'text' | 'photos';

const CLASS_LEVELS = ['Class 6', 'Class 7', 'Class 8'];
const DEFAULT_MAX_PAGES = 10;

export function UploadPage() {
  const { user } = useAuth();
  const [tab, setTab] = useState<SourceTab>('text');
  const [text, setText] = useState('');
  const [title, setTitle] = useState('');
  const [files, setFiles] = useState<File[]>([]);
  const [maxPages, setMaxPages] = useState(DEFAULT_MAX_PAGES);
  const [subjects, setSubjects] = useState<ApiSubject[]>([]);
  const [subjectId, setSubjectId] = useState('');
  const [classLevel, setClassLevel] = useState(user?.class_level ?? 'Class 7');
  const [busy, setBusy] = useState(false);
  const [importing, setImporting] = useState(false);
  const [error, setError] = useState('');
  const [result, setResult] = useState<ApiMaterialExtraction | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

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

  function addFiles(incoming: FileList | null) {
    if (!incoming) return;
    const next = Array.from(incoming).filter((file) => file.type.startsWith('image/'));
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
    try {
      const extraction = await extractMaterialRequest({
        text: tab === 'text' ? text : undefined,
        files: tab === 'photos' ? files : undefined,
        title: title.trim() || undefined,
      });
      setResult(extraction);
      setTitle(extraction.title);
      if (!subjectId && subjects[0]) setSubjectId(subjects[0].id);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'That material could not be read.');
    } finally {
      setBusy(false);
    }
  }

  async function startReciting() {
    if (!result || !subjectId || importing) return;
    setImporting(true);
    setError('');
    try {
      const imported = await importMaterialRequest({
        title: result.title,
        class_level: classLevel,
        subject_id: subjectId,
        upload_id: result.upload_id || undefined,
        questions: result.questions,
      });
      navigate(
        user?.role === 'teacher'
          ? '/teacher'
          : `/recite/${encodeURIComponent(imported.chapter_id)}`,
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : 'That chapter could not be saved.');
      setImporting(false);
    }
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
              aria-selected={tab === 'text'}
              className={tab === 'text' ? 'is-selected' : ''}
              onClick={() => setTab('text')}
            >
              <FileText size={16} aria-hidden="true" /> Paste text
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={tab === 'photos'}
              className={tab === 'photos' ? 'is-selected' : ''}
              onClick={() => setTab('photos')}
            >
              <Camera size={16} aria-hidden="true" /> Photos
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
                accept="image/*"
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
                  <strong>{files.length ? `${files.length} page${files.length === 1 ? '' : 's'} ready` : `Add up to ${maxPages} photos`}</strong>
                  <p className="muted">
                    Straight, bright pages read best. {maxPages} pages per chapter.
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
                  <Loader2 size={18} className="spin" aria-hidden="true" /> Reading your questions…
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
            <div>
              <p className="card-kicker">{result.questions.length} questions found</p>
              <h2>{result.title}</h2>
            </div>
            <button
              type="button"
              className="button button-ghost button-small"
              onClick={() => {
                setResult(null);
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

          {result.images?.length > 0 && (
            <p className="tiny-print">
              {result.images.length} page photo{result.images.length === 1 ? '' : 's'} saved with
              this chapter. You can retry the questions without uploading again.
            </p>
          )}

          <ol className="extracted-list">
            {result.questions.map((item, index) => (
              <li key={`${item.question}-${index}`} className="extracted-item">
                <p className="extracted-question">
                  <span>{index + 1}.</span> {item.question}
                </p>
                <p className="extracted-answer">{item.answer}</p>
              </li>
            ))}
          </ol>

          {error && (
            <p className="inline-error" role="alert">
              {error}
            </p>
          )}

          {result.questions.length === 0 && (
            <p className="inline-error" role="alert">
              No questions found. Check the material and try again.
            </p>
          )}

          <div className="upload-primary-bar">
            <button
              type="button"
              className="button button-primary button-large button-full"
              onClick={() => void startReciting()}
              disabled={!subjectId || importing || result.questions.length === 0}
            >
              {importing ? (
                <>
                  <Loader2 size={18} className="spin" aria-hidden="true" /> Saving your chapter…
                </>
              ) : (
                'Start reciting'
              )}
            </button>
          </div>
        </section>
      )}
    </div>
  );
}
