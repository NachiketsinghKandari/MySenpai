import type { RefObject } from 'react';
import { Camera, ChevronDown, FileText, Loader2, Mic, Trash2, UploadCloud } from 'lucide-react';
import type { ApiSubject } from '../lib/api';
import { CLASS_LEVELS } from '../lib/classes';
import { plural } from '../lib/plural';
import { SpeechPagesPicker } from './UploadReview';

export type SourceTab = 'text' | 'photos' | 'speech';

export function UploadSourceSection({
  tab,
  onTabChange,
  text,
  onTextChange,
  speechFiles,
  onSpeechFiles,
  files,
  maxPages,
  onAddFiles,
  onRemoveFile,
  fileInputRef,
  classLevel,
  onClassLevelChange,
  effectiveSubjectId,
  subjectOptions,
  onSubjectChange,
  existingChapters,
  existingChapterId,
  onExistingChapterChange,
  isTeacher,
  title,
  onTitleChange,
  error,
  busy,
  jobStage,
  sourceReady,
  onPrimary,
}: {
  tab: SourceTab;
  onTabChange: (tab: SourceTab) => void;
  text: string;
  onTextChange: (value: string) => void;
  speechFiles: File[];
  onSpeechFiles: (list: FileList | null) => void;
  files: File[];
  maxPages: number;
  onAddFiles: (list: FileList | null) => void;
  onRemoveFile: (index: number) => void;
  fileInputRef: RefObject<HTMLInputElement | null>;
  classLevel: string;
  onClassLevelChange: (level: string) => void;
  effectiveSubjectId: string;
  subjectOptions: ApiSubject[];
  onSubjectChange: (id: string) => void;
  existingChapters: { id: string; title: string }[];
  existingChapterId: string;
  onExistingChapterChange: (id: string) => void;
  isTeacher: boolean;
  title: string;
  onTitleChange: (value: string) => void;
  error: string;
  busy: boolean;
  jobStage: string;
  sourceReady: boolean;
  onPrimary: () => void | Promise<void>;
}) {
  return (
    <section className="notes-editor-card" aria-busy={busy}>
      <div className="source-switch" role="tablist" aria-label="Where are your questions?">
        <button
          type="button"
          role="tab"
          aria-selected={tab === 'photos'}
          className={tab === 'photos' ? 'is-selected' : ''}
          onClick={() => onTabChange('photos')}
        >
          <Camera size={16} aria-hidden="true" /> Photos
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={tab === 'text'}
          className={tab === 'text' ? 'is-selected' : ''}
          onClick={() => onTabChange('text')}
        >
          <FileText size={16} aria-hidden="true" /> Paste text
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={tab === 'speech'}
          className={tab === 'speech' ? 'is-selected' : ''}
          onClick={() => onTabChange('speech')}
        >
          <Mic size={16} aria-hidden="true" /> Speech / debate
        </button>
      </div>

      {tab !== 'photos' ? (
        <>
          <label className="field upload-text-field">
            <span>
              {tab === 'speech' ? 'Your speech or debate points' : 'Questions and answers'}
            </span>
            <textarea
              value={text}
              onChange={(event) => onTextChange(event.target.value)}
              rows={7}
              placeholder={
                tab === 'speech'
                  ? '- First point of the speech\n- Second point\n- Closing line'
                  : 'Q1. What is photosynthesis?\nAns. Photosynthesis is the process in which green plants make food using sunlight.'
              }
            />
          </label>
          {tab === 'speech' && <SpeechPagesPicker files={speechFiles} onFiles={onSpeechFiles} />}
        </>
      ) : (
        <div className="upload-photo-body">
          <input
            ref={fileInputRef}
            type="file"
            accept="image/*,application/pdf,.pdf"
            multiple
            hidden
            onChange={(event) => onAddFiles(event.target.files)}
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
              <strong>
                {files.length
                  ? `${files.length} ${plural(files.length, 'file')} ready`
                  : `Add up to ${maxPages} pages`}
              </strong>
              <p className="muted">Photos or a PDF. Straight, bright pages read best.</p>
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
                    onClick={() => onRemoveFile(index)}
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
          <span className="ink-select-wrap">
            <select className="ink-select" value={classLevel} onChange={(event) => onClassLevelChange(event.target.value)}>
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
            onChange={(event) => onSubjectChange(event.target.value)}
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

      {existingChapters.length > 0 && (
        <label className="field">
          <span>Add to an existing chapter (optional)</span>
          <span className="ink-select-wrap">
            <select className="ink-select"
            value={existingChapterId}
            onChange={(event) => onExistingChapterChange(event.target.value)}
          >
            <option value="">New chapter</option>
            {existingChapters.map((chapter) => (
              <option key={chapter.id} value={chapter.id}>
                {chapter.title}
              </option>
            ))}
          </select>
            <ChevronDown size={16} aria-hidden="true" className="ink-select-chevron" />
          </span>
        </label>
      )}
      {existingChapterId && !isTeacher && (
        <p className="tiny-print">
          Your additions go to the teacher for review before they go live.
        </p>
      )}

      <label className="field">
        <span>Chapter name (optional)</span>
        <input
          value={title}
          onChange={(event) => onTitleChange(event.target.value)}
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
          onClick={() => void onPrimary()}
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
  );
}
