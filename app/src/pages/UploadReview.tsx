import { Check, ChevronDown } from 'lucide-react';
import {
  extractJobStatusRequest,
  type ApiChapterGroup,
  type ApiExtractedQuestion,
  type ApiComparison,
  type ApiComparisonSide,
  type ApiGlossaryPair,
  type ApiMaterialExtraction,
  type ApiPageSegregation,
  type ApiRecitationUnit,
} from '../lib/api';

export const READ_CANCELLED = '__read_cancelled__';

export async function waitForJobResult(
  jobId: string,
  onStage: (stage: string) => void,
  shouldContinue: () => boolean = () => true,
): Promise<ApiMaterialExtraction> {
  for (let attempt = 0; attempt < 1080; attempt += 1) {
    if (!shouldContinue()) throw new Error(READ_CANCELLED);
    const status = await extractJobStatusRequest(jobId);
    onStage(status.stage);
    if (status.status === 'done' && status.result) return status.result;
    if (status.status === 'failed') {
      throw new Error(status.error || 'That material could not be read.');
    }
    await new Promise((resolve) => setTimeout(resolve, 2500));
  }
  throw new Error('Reading is taking too long. Try again.');
}

export function ChaptersNote({ chapters }: { chapters?: ApiChapterGroup[] }) {
  if (!chapters || chapters.length <= 1) return null;
  return (
    <p className="tiny-print">
      This upload holds more than one lesson. Leave out the pages below that do not belong to
      this chapter.
    </p>
  );
}

const PAGE_KIND_LABELS: Record<string, string> = {
  textbook: 'Textbook page',
  notes: 'Notes page',
  stray: 'Another lesson',
};

export function PagesDiscardList({
  pages,
  discarded,
  onToggle,
}: {
  pages: ApiPageSegregation[];
  discarded: number[];
  onToggle: (pageIndex: number, leaveOut: boolean) => void;
}) {
  if (!pages.length) return null;
  return (
    <section aria-label="Uploaded pages">
      <h3 className="review-kicker">Pages</h3>
      {pages.map((page) => (
        <label key={page.page_index} className="field">
          <span>
            Page {page.page_index} — {PAGE_KIND_LABELS[page.kind] ?? 'Page'}
            {page.chapter_key && page.chapter_key !== 'chapter-1'
              ? `, ${page.chapter_key}`
              : ''}
          </span>
          <input
            type="checkbox"
            checked={discarded.includes(page.page_index)}
            onChange={(event) => onToggle(page.page_index, event.target.checked)}
          />
          <span>Leave this page out</span>
        </label>
      ))}
    </section>
  );
}

export function TextbookBlock({ text }: { text?: string }) {
  if (!text) return null;
  return (
    <details className="upload-review-pasted">
      <summary>Textbook text</summary>
      <pre>{text}</pre>
    </details>
  );
}

export function GlossaryList({ glossary }: { glossary?: ApiGlossaryPair[] }) {
  if (!glossary?.length) return null;
  return (
    <section aria-label="Word meanings">
      <h3 className="review-kicker">Word meanings</h3>
      <ul>
        {glossary.map((pair) => (
          <li key={pair.word}>
            <span>{pair.word}</span> — <span>{pair.meaning}</span>
          </li>
        ))}
      </ul>
    </section>
  );
}

export function UnitsList({
  units,
  excluded,
  onToggle,
}: {
  units: ApiRecitationUnit[];
  excluded: number[];
  onToggle: (unitIndex: number, include: boolean) => void;
}) {
  if (!units.length) return null;
  return (
    <section aria-label="Recitation">
      <h3 className="review-kicker">Recitation</h3>
      {units.map((unit, unitIndex) => (
        <label key={unit.label} className="field">
          <span>
            {unit.label} — {unit.lines.length} line{unit.lines.length === 1 ? '' : 's'}
          </span>
          <input
            type="checkbox"
            checked={!excluded.includes(unitIndex)}
            onChange={(event) => onToggle(unitIndex, event.target.checked)}
          />
          <span>Include</span>
        </label>
      ))}
    </section>
  );
}

export function CurveballList({
  items,
  kept,
  onToggle,
}: {
  items: ApiExtractedQuestion[];
  kept: number[];
  onToggle: (itemIndex: number, include: boolean) => void;
}) {
  if (!items.length) return null;
  return (
    <section aria-label="Curveball practice">
      <h3 className="review-kicker">Curveball practice</h3>
      <p className="tiny-print">
        Twist questions made from the textbook, plus anything that fit nowhere else. Tick the
        ones to keep.
      </p>
      {items.map((item, itemIndex) => (
        <label key={`${item.question}-${itemIndex}`} className="field">
          <span>
            {item.kind === 'cloze' ? 'Fill in the blank' : 'Retell'} — {item.question}
            {item.answer && (
              <>
                <br />
                <span className="tiny-print">
                  {item.answer}
                  {item.key_points?.length
                    ? ` Points: ${item.key_points.join(' · ')}`
                    : ''}
                </span>
              </>
            )}
          </span>
          <input
            type="checkbox"
            checked={kept.includes(itemIndex)}
            onChange={(event) => onToggle(itemIndex, event.target.checked)}
          />
          <span>Keep</span>
        </label>
      ))}
    </section>
  );
}

export function SectionModes({
  modes,
  onChange,
}: {
  modes: Record<string, string>;
  onChange: (name: string, mode: string) => void;
}) {
  return (
    <section aria-label="Section choices">
      <h3 className="review-kicker">Sections</h3>
      {Object.entries(modes).map(([name, mode]) => (
        <label className="field" key={name}>
          <span>{name}</span>
          <span className="ink-select-wrap">
            <select className="ink-select" value={mode} onChange={(event) => onChange(name, event.target.value)}>
            <option value="append">Add new</option>
            <option value="replace">Replace section</option>
            <option value="keep">Keep existing</option>
          </select>
            <ChevronDown size={16} aria-hidden="true" className="ink-select-chevron" />
          </span>
        </label>
      ))}
    </section>
  );
}

export function SpeechPagesPicker({
  files,
  onFiles,
}: {
  files: File[];
  onFiles: (files: FileList | null) => void;
}) {
  return (
    <label className="drop-zone">
      <input
        type="file"
        accept="image/*,application/pdf,.pdf"
        multiple
        hidden
        aria-label="Speech pages"
        onChange={(event) => onFiles(event.target.files)}
      />
      <div>
        <strong>
          {files.length
            ? `${files.length} speech page${files.length === 1 ? '' : 's'} ready`
            : 'Or photograph the speech pages'}
        </strong>
        <p className="muted">Pages are read and turned into points to recite out loud.</p>
      </div>
    </label>
  );
}

export function CorrectionBlock({
  question,
  answer,
  sourceQuestion,
  sourceAnswer,
  onUseNotes,
}: {
  question: string;
  answer: string;
  sourceQuestion: string;
  sourceAnswer: string;
  onUseNotes: () => void;
}) {
  const corrected = Boolean(
    (sourceQuestion && sourceQuestion !== question) ||
      (sourceAnswer && sourceAnswer !== answer),
  );
  if (!corrected) return null;
  return (
    <div>
      <p className="review-note">
        Spelling was corrected against the textbook. Check the change below.
      </p>
      <details className="upload-review-pasted">
        <summary>From your notes, before correction</summary>
        <pre>{[sourceQuestion, sourceAnswer].filter(Boolean).join('\n')}</pre>
      </details>
      <button type="button" className="button button-ghost button-small" onClick={onUseNotes}>
        Use notes wording
      </button>
    </div>
  );
}

const MAX_KEY_POINTS = 8;

const READING_STEPS = ['Photo received', 'Reading questions and answers', 'Checking the lines'];

/**
 * U2 reading state: the next screen already shaped — step card at final
 * size, three skeleton rows, no spinner, quiet Cancel back to U1 (the
 * chosen photo/text is kept; only the wait is abandoned).
 */
export function ReadingState({
  stage,
  onCancel,
}: {
  stage: string;
  onCancel: () => void;
}) {
  const current = stage === 'reading' ? 1 : 0;
  return (
    <section className="notes-editor-card reading-card" aria-busy="true">
      <h2 className="reading-title">Reading your page</h2>
      <p>We are reading the photo. Your questions appear here when they are ready.</p>
      <ol className="reading-steps">
        {READING_STEPS.map((label, index) => (
          <li
            key={label}
            className={
              index < current
                ? 'is-done'
                : index === current
                  ? 'is-current'
                  : 'is-muted'
            }
            aria-current={index === current ? 'step' : undefined}
          >
            <span className="reading-step-mark" aria-hidden="true">
              {index < current ? <Check size={14} /> : ''}
            </span>
            <span>{label}</span>
          </li>
        ))}
      </ol>
      <div aria-hidden="true">
        <div className="skeleton reading-skeleton" />
        <div className="skeleton reading-skeleton" />
        <div className="skeleton reading-skeleton" />
      </div>
      <p className="reading-status" role="status">
        {stage === 'reading' ? 'Reading the page…' : 'Sending your pages…'}
      </p>
      <button type="button" className="button button-ghost reading-cancel" onClick={onCancel}>
        Cancel
      </button>
    </section>
  );
}

/** Comparison sides when the extraction has them, else the key-points list. */
export function ComparisonOrKeyPoints({
  comparison,
  keyPoints,
  index,
  onComparison,
  onKeyPoints,
}: {
  comparison: ApiComparison | null;
  keyPoints: string[];
  index: number;
  onComparison: (side: 'left' | 'right', patch: Partial<ApiComparisonSide>) => void;
  onKeyPoints: (value: string) => void;
}) {
  if (comparison) {
    return (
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
                    onComparison(side, { label: event.target.value })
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
                    onComparison(side, { points: event.target.value.split('\n') })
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
    );
  }
  if (keyPoints.length === 0) return null;
  return (
    <label className="field review-field">
      <span>Key points</span>
      <textarea
        defaultValue={keyPoints.slice(0, MAX_KEY_POINTS).join('\n')}
        onChange={(event) => onKeyPoints(event.target.value)}
        rows={3}
        placeholder="One point per line"
        aria-label={`Key points for question ${index + 1}`}
      />
    </label>
  );
}

export type ReviewQuestion = ApiExtractedQuestion & { reviewKey: string };

let reviewKeySeed = 0;

export function createReviewQuestion(item: ApiExtractedQuestion): ReviewQuestion {
  reviewKeySeed += 1;
  return { ...item, reviewKey: `review-${reviewKeySeed}` };
}

export function normalizeExtractedQuestion(item: ApiExtractedQuestion): ApiExtractedQuestion {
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

export function cleanExtractedQuestion(item: ReviewQuestion): ApiExtractedQuestion {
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

export function hasIncompleteComparison(item: ApiExtractedQuestion): boolean {
  const comparison = item.comparison;
  if (!comparison) return false;
  return (
    !comparison.left.label.trim() ||
    !comparison.right.label.trim() ||
    !comparison.left.points.some((point) => point.trim()) ||
    !comparison.right.points.some((point) => point.trim())
  );
}
