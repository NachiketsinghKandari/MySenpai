import { useRef, useState } from 'react';
import {
  AlertCircle,
  ArrowLeft,
  ArrowRight,
  Camera,
  Check,
  CheckCircle2,
  ChevronLeft,
  FileText,
  Info,
  Loader2,
  PenLine,
  ScanLine,
  Sparkles,
  Trash2,
  UploadCloud,
  WandSparkles,
  X,
} from 'lucide-react';
import { Link, navigate } from '../lib/router';
import { addMaterial } from '../lib/store';
import {
  countWords,
  extractPdfText,
  extractPhotoTexts,
  generateStudyCard,
  materialFromStudyCard,
  MIN_NOTES_WORDS,
  type GeneratedStudyCard,
} from '../lib/uploads';
import { useToast } from '../components/Toast';

import type { Question } from '../types';

type SourceTab = 'pdf' | 'photos' | 'paste';
type ExtractionState =
  | { status: 'idle' }
  | { status: 'working'; percent: number; message: string; fileName: string }
  | { status: 'done'; fileName: string; extra?: string }
  | { status: 'error'; message: string; canUsePhotos?: boolean; fileName?: string };

const MAX_PHOTOS = 3;

export function UploadPage() {
  const toast = useToast();
  const [tab, setTab] = useState<SourceTab>('pdf');
  const [notes, setNotes] = useState('');
  const [title, setTitle] = useState('');
  const [classLevel, setClassLevel] = useState('Class 7');
  const [subject, setSubject] = useState('Science');
  const [extraction, setExtraction] = useState<ExtractionState>({ status: 'idle' });
  const [photos, setPhotos] = useState<File[]>([]);
  const [card, setCard] = useState<GeneratedStudyCard | null>(null);
  const [buildError, setBuildError] = useState('');
  const [saved, setSaved] = useState(false);
  const pdfInputRef = useRef<HTMLInputElement>(null);
  const photoInputRef = useRef<HTMLInputElement>(null);
  const notesRef = useRef<HTMLTextAreaElement>(null);

  const working = extraction.status === 'working';
  const wordCount = countWords(notes);

  function goTab(next: SourceTab) {
    setTab(next);
    setBuildError('');
  }

  async function handlePdf(file: File | undefined) {
    if (!file) return;
    if (file.type !== 'application/pdf' && !file.name.toLowerCase().endsWith('.pdf')) {
      setExtraction({ status: 'error', message: 'Please choose a PDF file.', fileName: file.name });
      return;
    }
    setExtraction({
      status: 'working',
      percent: 2,
      message: 'Opening your PDF…',
      fileName: file.name,
    });
    try {
      const result = await extractPdfText(file, (percent, message) => {
        setExtraction({ status: 'working', percent, message, fileName: file.name });
      });
      if (countWords(result.text) < 12 || result.pagesWithText === 0) {
        setExtraction({
          status: 'error',
          fileName: file.name,
          canUsePhotos: true,
          message:
            'This PDF is like a picture: it has no selectable text for me to read. Try photo mode for the pages, or paste the notes instead. I will not pretend it worked.',
        });
        return;
      }
      setNotes(result.text);
      setExtraction({
        status: 'done',
        fileName: file.name,
        extra: `${result.pageCount} page${result.pageCount === 1 ? '' : 's'} read · ${countWords(result.text)} words`,
      });
      toast('PDF text extracted. You can edit it before building questions.', 'success');
    } catch {
      setExtraction({
        status: 'error',
        fileName: file.name,
        canUsePhotos: true,
        message:
          'That PDF could not be opened. It may be locked or damaged. Try photos or paste the text.',
      });
    }
  }

  function handlePhotoSelection(files: FileList | null) {
    if (!files?.length) return;
    const incoming = Array.from(files).filter((file) => file.type.startsWith('image/'));
    if (!incoming.length) {
      setExtraction({ status: 'error', message: 'Please choose a JPG, PNG or WEBP photo.' });
      return;
    }
    const next = [...photos, ...incoming].slice(0, MAX_PHOTOS);
    setPhotos(next);
    setExtraction({ status: 'idle' });
    if (photos.length + incoming.length > MAX_PHOTOS) {
      toast('I can read up to 3 photos at a time. I kept the first 3.', 'info');
    }
    if (photoInputRef.current) photoInputRef.current.value = '';
  }

  async function readPhotos() {
    if (!photos.length) {
      setExtraction({ status: 'error', message: 'Choose up to 3 photos first.' });
      return;
    }
    setExtraction({
      status: 'working',
      percent: 2,
      message: 'Getting the photo reader ready…',
      fileName: `${photos.length} photo${photos.length === 1 ? '' : 's'}`,
    });
    try {
      const result = await extractPhotoTexts(photos, (percent, message) => {
        setExtraction({
          status: 'working',
          percent,
          message,
          fileName: `${photos.length} photo${photos.length === 1 ? '' : 's'}`,
        });
      });
      setNotes(result.text);
      setExtraction({
        status: 'done',
        fileName: `${photos.length} photo${photos.length === 1 ? '' : 's'}`,
        extra: `Photo-reader confidence: ${result.confidence}% · ${countWords(result.text)} words`,
      });
      toast('Photo text extracted. Check the words before you build the card.', 'success');
    } catch (error) {
      setExtraction({
        status: 'error',
        canUsePhotos: false,
        message:
          error instanceof Error
            ? error.message
            : 'The photo reader could not read that image. The paste box below is always available.',
      });
    }
  }

  function buildCard() {
    setBuildError('');
    try {
      const generated = generateStudyCard(notes, title);
      setCard(generated);
      if (!title.trim()) setTitle(generated.titleSuggestion);
      setSaved(false);
      window.scrollTo({ top: 0, behavior: 'smooth' });
    } catch (error) {
      setBuildError(
        error instanceof Error
          ? error.message
          : `These notes need a little more detail. Add at least ${MIN_NOTES_WORDS} words and 4 complete ideas.`,
      );
      notesRef.current?.focus();
    }
  }

  function saveAndPractise() {
    if (!card) return;
    const material = materialFromStudyCard(title, notes, card, classLevel, subject);
    addMaterial(material);
    setSaved(true);
    toast('Study card saved. Set up your oral practice next.', 'success');
    navigate(`/practice?material=${material.id}`);
  }

  if (card) {
    return (
      <div className="page upload-page">
        <button type="button" className="back-link" onClick={() => setCard(null)}>
          <ChevronLeft size={17} /> Edit notes
        </button>
        <section className="upload-preview-hero">
          <div>
            <p className="eyebrow">
              <Sparkles size={15} /> Your study card is ready
            </p>
            <h1>
              Turned your notes into <span className="highlighter">real questions.</span>
            </h1>
            <p className="page-lead">
              Four to eight local, source-grounded questions with key points and traps. No AI service
              was called; this comes from the words you provided.
            </p>
          </div>
          <div className="study-card-mini">
            <span className="study-card-emoji">📘</span>
            <div>
              <span className="card-kicker">
                {classLevel} · {subject}
              </span>
              <strong>{title.trim() || card.titleSuggestion}</strong>
              <p>
                {card.questions.length} questions · {card.questions.length * 10} marks
              </p>
            </div>
          </div>
        </section>

        <div className="upload-preview-layout">
          <section className="generated-card">
            <div className="upload-preview-heading">
              <div>
                <p className="eyebrow">Study-card preview</p>
                <h2>Questions Tara will ask</h2>
              </div>
              <span className="quality-pill">
                <CheckCircle2 size={15} /> 2–5 key points each
              </span>
            </div>
            <div className="generated-question-list">
              {card.questions.map((question, index) => (
                <article key={question.id} className="generated-question">
                  <div className="generated-question-top">
                    <span className="question-index">{index + 1}</span>
                    <div>
                      <span className={`type-badge type-${question.type}`}>
                        {question.type.replace('-', ' / ')}
                      </span>
                      <h3>{question.prompt.en}</h3>
                    </div>
                  </div>
                  <div className="generated-keypoints">
                    {question.keyPoints.map((point) => (
                      <span key={point.id}>{point.label}</span>
                    ))}
                  </div>
                  {question.traps.length > 0 ? (
                    <p className="trap-note">
                      <AlertCircle size={14} /> Trap watch: {question.traps[0].wrongClaim}
                    </p>
                  ) : (
                    <p className="muted generated-no-trap">No common trap found in this source.</p>
                  )}
                </article>
              ))}
            </div>
            <div className="generated-card-note">
              <Info size={17} />
              <p>
                The notes stay editable. These are heuristics from your text, not an external model.
                Read them once and go back if any question does not match your chapter.
              </p>
            </div>
          </section>

          <aside className="upload-side">
            <section className="upload-side-card">
              <p className="eyebrow">Make it yours</p>
              <label className="field">
                <span>Title</span>
                <input value={title} onChange={(event) => setTitle(event.target.value)} />
              </label>
              <div className="field-row">
                <label className="field">
                  <span>Class</span>
                  <select value={classLevel} onChange={(event) => setClassLevel(event.target.value)}>
                    {Array.from({ length: 8 }, (_, index) => `Class ${index + 3}`).map((label) => (
                      <option key={label}>{label}</option>
                    ))}
                  </select>
                </label>
                <label className="field">
                  <span>Subject</span>
                  <input value={subject} onChange={(event) => setSubject(event.target.value)} />
                </label>
              </div>
              <button type="button" className="button button-primary button-full" onClick={saveAndPractise}>
                <MicIcon /> Save and practise <ArrowRight size={17} />
              </button>
              <button type="button" className="button button-ghost button-full button-small" onClick={() => setCard(null)}>
                <PenLine size={16} /> Edit extracted notes
              </button>
              <p className="tiny-print">
                Saved only in this browser under oral-buddy:v1. Meera can assign it from the teacher
                studio.
              </p>
            </section>
            <section className="safe-card side-safe">
              <FileText size={21} />
              <div>
                <strong>{wordCount} words kept</strong>
                <p>The original notes are saved with the study card so the grader stays grounded.</p>
              </div>
            </section>
          </aside>
        </div>
      </div>
    );
  }

  return (
    <div className="page upload-page">
      <Link to="/" className="back-link">
        <ArrowLeft size={17} /> Back home
      </Link>

      <section className="upload-hero">
        <div>
          <p className="eyebrow">
            <Camera size={15} /> Bring your own chapter
          </p>
          <h1>
            Snap it. Paste it. <span className="highlighter">Practise it.</span>
          </h1>
          <p className="page-lead">
            Add a chapter PDF, up to three photos, or text. I&apos;ll pull out the notes, let you fix
            them, and build a study card with honest local questions.
          </p>
          <div className="upload-hero-points">
            <span>
              <CheckCircle2 size={16} /> Editable extraction
            </span>
            <span>
              <CheckCircle2 size={16} /> 4–8 questions
            </span>
            <span>
              <CheckCircle2 size={16} /> No AI service
            </span>
          </div>
        </div>
        <div className="upload-doodle" aria-hidden="true">
          <span className="paper-stack">
            <FileText size={52} />
          </span>
          <span className="scan-badge">
            <ScanLine size={25} />
          </span>
          <span className="doodle-spark">✦</span>
        </div>
      </section>

      <div className="upload-layout">
        <section className="upload-main">
          <div className="source-card">
            <div className="source-tabs" role="tablist" aria-label="Choose a notes source">
              <button
                type="button"
                role="tab"
                aria-selected={tab === 'pdf'}
                className={tab === 'pdf' ? 'is-active' : ''}
                onClick={() => goTab('pdf')}
              >
                <FileText size={18} /> PDF
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={tab === 'photos'}
                className={tab === 'photos' ? 'is-active' : ''}
                onClick={() => goTab('photos')}
              >
                <Camera size={18} /> Photos <span className="tab-limit">up to 3</span>
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={tab === 'paste'}
                className={tab === 'paste' ? 'is-active' : ''}
                onClick={() => goTab('paste')}
              >
                <PenLine size={18} /> Paste text
              </button>
            </div>

            {tab === 'pdf' && (
              <div className="source-panel">
                <div
                  className="drop-zone"
                  onDragOver={(event) => event.preventDefault()}
                  onDrop={(event) => {
                    event.preventDefault();
                    void handlePdf(event.dataTransfer.files[0]);
                  }}
                >
                  <span className="drop-icon">
                    <UploadCloud size={28} />
                  </span>
                  <div>
                    <strong>Choose a chapter PDF</strong>
                    <p>Text PDFs are read right here. If the PDF has no selectable text, I&apos;ll tell you.</p>
                  </div>
                  <button type="button" className="button button-secondary" onClick={() => pdfInputRef.current?.click()} disabled={working}>
                    Choose PDF
                  </button>
                  <input
                    ref={pdfInputRef}
                    type="file"
                    accept="application/pdf,.pdf"
                    className="sr-only"
                    onChange={(event) => void handlePdf(event.target.files?.[0])}
                  />
                </div>
              </div>
            )}

            {tab === 'photos' && (
              <div className="source-panel">
                <div className="drop-zone photo-zone">
                  <span className="drop-icon">
                    <Camera size={27} />
                  </span>
                  <div>
                    <strong>Add up to 3 clear photos</strong>
                    <p>English, Hindi, Marathi and Kannada are supported. The first photo read downloads language data.</p>
                  </div>
                  <button type="button" className="button button-secondary" onClick={() => photoInputRef.current?.click()} disabled={working || photos.length >= MAX_PHOTOS}>
                    {photos.length ? 'Add another photo' : 'Choose photos'}
                  </button>
                  <input
                    ref={photoInputRef}
                    type="file"
                    accept="image/*"
                    multiple
                    className="sr-only"
                    onChange={(event) => handlePhotoSelection(event.target.files)}
                  />
                </div>
                {photos.length > 0 && (
                  <div className="photo-list">
                    {photos.map((photo, index) => (
                      <div key={`${photo.name}-${index}`} className="photo-chip">
                        <span className="photo-number">{index + 1}</span>
                        <span className="photo-name">{photo.name}</span>
                        <button
                          type="button"
                          className="icon-button"
                          onClick={() => setPhotos((current) => current.filter((_, photoIndex) => photoIndex !== index))}
                          aria-label={`Remove ${photo.name}`}
                          disabled={working}
                        >
                          <Trash2 size={15} />
                        </button>
                      </div>
                    ))}
                    <button type="button" className="button button-primary button-small" onClick={readPhotos} disabled={working}>
                      <ScanLine size={16} /> Read my {photos.length === 1 ? 'photo' : 'photos'}
                    </button>
                  </div>
                )}
              </div>
            )}

            {tab === 'paste' && (
              <div className="source-panel paste-panel">
                <div className="paste-callout">
                  <PenLine size={22} />
                  <div>
                    <strong>Type or paste your chapter notes below</strong>
                    <p>
                      Include at least four complete ideas. Facts, reasons and examples make the
                      best questions.
                    </p>
                  </div>
                  <button
                    type="button"
                    className="button button-secondary button-small"
                    onClick={() => {
                      notesRef.current?.focus();
                      notesRef.current?.scrollIntoView({ behavior: 'smooth', block: 'center' });
                    }}
                  >
                    Go to notes
                  </button>
                </div>
              </div>
            )}

            {extraction.status === 'working' && (
              <div className="extraction-progress" role="status" aria-live="polite">
                <div className="progress-title">
                  <span>
                    <Loader2 size={17} className="spin" /> {extraction.message}
                  </span>
                  <strong>{extraction.percent}%</strong>
                </div>
                <div className="progress-track">
                  <span style={{ width: `${extraction.percent}%` }} />
                </div>
                <p>{extraction.fileName}</p>
              </div>
            )}

            {extraction.status === 'done' && (
              <div className="extraction-done">
                <CheckCircle2 size={19} />
                <div>
                  <strong>{extraction.fileName} read</strong>
                  <p>{extraction.extra} · edit the notes before building.</p>
                </div>
              </div>
            )}

            {extraction.status === 'error' && (
              <div className="extraction-error" role="alert">
                <AlertCircle size={20} />
                <div>
                  <strong>That one did not work</strong>
                  <p>{extraction.message}</p>
                  <div className="error-actions">
                    {extraction.canUsePhotos && (
                      <button
                        type="button"
                        className="button button-secondary button-small"
                        onClick={() => {
                          setTab('photos');
                          setExtraction({ status: 'idle' });
                        }}
                      >
                        <Camera size={15} /> Use photos instead
                      </button>
                    )}
                    <button
                      type="button"
                      className="button button-ghost button-small"
                      onClick={() => {
                        setTab('paste');
                        setExtraction({ status: 'idle' });
                        notesRef.current?.focus();
                      }}
                    >
                      <PenLine size={15} /> Paste text instead
                    </button>
                    {extraction.canUsePhotos && (
                      <button
                        type="button"
                        className="text-button"
                        onClick={() => pdfInputRef.current?.click()}
                      >
                        Try another PDF
                      </button>
                    )}
                  </div>
                </div>
                <button
                  type="button"
                  className="icon-button"
                  onClick={() => setExtraction({ status: 'idle' })}
                  aria-label="Dismiss error"
                >
                  <X size={16} />
                </button>
              </div>
            )}

            <div className="photo-network-note">
              <Info size={15} />
              PDFs work offline. Photo reading downloads Tesseract language data on first use; typing
              and this whole prototype otherwise stay local.
            </div>
          </div>

          <section className="notes-editor-card">
            <div className="section-heading-row">
              <div>
                <p className="eyebrow">
                  <WandSparkles size={15} /> Editable notes
                </p>
                <h2>Check what I found</h2>
              </div>
              <span className={`word-count ${wordCount >= MIN_NOTES_WORDS ? 'is-ready' : ''}`}>
                {wordCount} words
              </span>
            </div>
            <label htmlFor="chapter-title" className="field compact-field">
              <span>Chapter title (optional)</span>
              <input
                id="chapter-title"
                value={title}
                onChange={(event) => setTitle(event.target.value)}
                placeholder="e.g. Our Body — Digestion"
              />
            </label>
            <label htmlFor="chapter-notes" className="field">
              <span>Your chapter notes</span>
              <textarea
                id="chapter-notes"
                ref={notesRef}
                value={notes}
                onChange={(event) => {
                  setNotes(event.target.value);
                  setBuildError('');
                }}
                rows={12}
                placeholder="Paste your notes here. Four complete ideas are enough for a useful study card…"
              />
            </label>
            <div className="notes-footer">
              <span className="soft-note">
                <Info size={14} /> At least {MIN_NOTES_WORDS} words and 4 complete ideas.
              </span>
              <button type="button" className="button button-primary button-large" onClick={buildCard} disabled={working}>
                <WandSparkles size={19} /> Build my study card <ArrowRight size={17} />
              </button>
            </div>
            {buildError && (
              <div className="inline-error" role="alert">
                <AlertCircle size={18} />
                <p>{buildError}</p>
              </div>
            )}
          </section>
        </section>

        <aside className="upload-side">
          <article className="upload-side-card">
            <p className="eyebrow">What I can read</p>
            <ul className="upload-check-list">
              <li>
                <Check size={15} /> Text-based PDFs, page by page
              </li>
              <li>
                <Check size={15} /> JPG, PNG or WEBP photos
              </li>
              <li>
                <Check size={15} /> English, हिन्दी, मराठी, ಕನ್ನಡ
              </li>
              <li>
                <Check size={15} /> Pasted notes from anywhere
              </li>
            </ul>
            <div className="upload-side-tip">
              <Sparkles size={18} />
              <p>
                Scanning is not perfect. You always get the editable text before any question is
                built.
              </p>
            </div>
          </article>
          <article className="safe-card side-safe">
            <Info size={21} />
            <div>
              <strong>Questions stay honest</strong>
              <p>
                Local rules find facts and make definition, explain, cloze and cause/effect
                questions. No external model writes your test.
              </p>
            </div>
          </article>
        </aside>
      </div>
    </div>
  );
}

function MicIcon() {
  return (
    <span aria-hidden="true" className="inline-mic-icon">
      🎙️
    </span>
  );
}
