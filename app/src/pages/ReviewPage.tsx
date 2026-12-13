import { useEffect, useState } from 'react';
import { ArrowLeft } from 'lucide-react';
import { Link } from '../lib/router';
import {
  reviewDueRequest,
  type ReviewDue,
  type ReviewDueChapter,
  type ReviewMinutes,
  type ReviewScope,
} from '../lib/api';
import { plural } from '../lib/plural';

const MINUTES: ReviewMinutes[] = [5, 10];

export function joinNames(names: string[]): string {
  if (names.length <= 1) return names[0] ?? '';
  if (names.length === 2) return `${names[0]} and ${names[1]}`;
  return `${names.slice(0, -1).join(', ')} and ${names[names.length - 1]}`;
}

export function reviewQuestionCount(
  dueCount: number,
  caps: Record<string, number>,
  minutes: ReviewMinutes,
): number {
  const cap = caps[String(minutes)];
  const due = Math.max(0, dueCount);
  return cap == null ? due : Math.min(due, Math.max(0, cap));
}

export function scopeDueCount(
  due: ReviewDue,
  scope: ReviewScope,
  scopeId: string,
): number {
  // Session sizes promise from the selectable partition (one language per
  // session, server-side), not from the all-language due totals. Chapters
  // are single-language, so their due_count already is the selectable count.
  if (scope === 'mix') return due.selectable_count;
  if (scope === 'subject') {
    return due.subjects.find((item) => item.subject_id === scopeId)?.selectable_count ?? 0;
  }
  return due.chapters.find((item) => item.chapter_id === scopeId)?.due_count ?? 0;
}

export function reviewCaption(
  dueCount: number,
  caps: Record<string, number>,
): string {
  const five = reviewQuestionCount(dueCount, caps, 5);
  const ten = reviewQuestionCount(dueCount, caps, 10);
  const tenPart =
    dueCount === 1
      ? `1 ${plural(1, 'question')}`
      : ten < dueCount
        ? `${ten} ${plural(ten, 'question')}`
        : `all ${dueCount} due`;
  return `5 minutes takes ${five} ${plural(five, 'question')}. 10 minutes takes ${tenPart}.`;
}

export function reviewHref(
  scope: ReviewScope,
  scopeId: string,
  minutes: ReviewMinutes,
): string {
  const params = new URLSearchParams({
    scope,
    scope_id: scopeId,
    minutes: String(minutes),
  });
  return `/recite/review?${params.toString()}`;
}

export function groupChaptersBySubject(chapters: ReviewDueChapter[]) {
  const groups: Array<{
    subjectId: string;
    subjectName: string;
    chapters: ReviewDueChapter[];
  }> = [];
  for (const chapter of chapters) {
    const group = groups.find((item) => item.subjectId === chapter.subject_id);
    if (group) group.chapters.push(chapter);
    else {
      groups.push({
        subjectId: chapter.subject_id,
        subjectName: chapter.subject_name,
        chapters: [chapter],
      });
    }
  }
  return groups;
}

function ReviewHead({ meta }: { meta?: string }) {
  return (
    <header className="ink-review-head">
      <Link to="/home" className="ink-link ink-review-back">
        <ArrowLeft size={16} aria-hidden="true" /> Back to home
      </Link>
      <p className="ink-review-kicker">Spaced review</p>
      <h1 className="ink-review-title">Due for review</h1>
      {meta && <p className="ink-review-meta">{meta}</p>}
    </header>
  );
}

function ScopeOption({
  checked,
  title,
  meta,
  onSelect,
}: {
  checked: boolean;
  title: string;
  meta: string;
  onSelect: () => void;
}) {
  return (
    <label className="ink-review-option">
      <input
        type="radio"
        name="review-scope"
        checked={checked}
        onChange={onSelect}
      />
      <span className="ink-review-option-copy">
        <span className="ink-review-option-title">{title}</span>
        <span className="ink-review-option-meta">{meta}</span>
      </span>
    </label>
  );
}

function ScopeFieldset({
  due,
  scope,
  scopeId,
  onSelect,
}: {
  due: ReviewDue;
  scope: ReviewScope;
  scopeId: string;
  onSelect: (scope: ReviewScope, scopeId: string) => void;
}) {
  const mixNames = joinNames(due.mix_subject_names);
  const mixMeta = `${due.selectable_count} ${plural(due.selectable_count, 'question')}${mixNames ? `, ${mixNames}` : ''}`;
  return (
    <fieldset className="ink-review-fieldset">
      <legend className="ink-review-legend">What to review</legend>
      <ScopeOption
        checked={scope === 'mix'}
        title="Mix everything"
        meta={mixMeta}
        onSelect={() => onSelect('mix', '')}
      />
      <p className="ink-review-group">By subject</p>
      {due.subjects.map((subject) => (
        <ScopeOption
          key={subject.subject_id}
          checked={scope === 'subject' && scopeId === subject.subject_id}
          title={subject.name}
          meta={`${subject.due_count} due`}
          onSelect={() => onSelect('subject', subject.subject_id)}
        />
      ))}
      <p className="ink-review-group">By chapter</p>
      {groupChaptersBySubject(due.chapters).map((group) => (
        <div className="ink-review-chapter-group" key={group.subjectId}>
          <p className="ink-review-subject-head">{group.subjectName}</p>
          {group.chapters.map((chapter) => (
            <ScopeOption
              key={chapter.chapter_id}
              checked={scope === 'chapter' && scopeId === chapter.chapter_id}
              title={chapter.title}
              meta={`${chapter.subject_name}, ${chapter.due_count} due`}
              onSelect={() => onSelect('chapter', chapter.chapter_id)}
            />
          ))}
        </div>
      ))}
    </fieldset>
  );
}

function MinutesFieldset({
  minutes,
  caption,
  onSelect,
}: {
  minutes: ReviewMinutes;
  caption: string;
  onSelect: (minutes: ReviewMinutes) => void;
}) {
  return (
    <fieldset className="ink-review-fieldset ink-review-length">
      <legend className="ink-review-legend">How long</legend>
      <div className="ink-review-minutes">
        {MINUTES.map((value) => (
          <label className="ink-review-minute" key={value}>
            <input
              type="radio"
              name="review-minutes"
              checked={minutes === value}
              onChange={() => onSelect(value)}
            />
            <span>{value} minutes</span>
          </label>
        ))}
      </div>
      <p className="ink-review-caption">{caption}</p>
    </fieldset>
  );
}

function ReviewPicker({
  due,
  scope,
  scopeId,
  minutes,
  onSelectScope,
  onSelectMinutes,
}: {
  due: ReviewDue;
  scope: ReviewScope;
  scopeId: string;
  minutes: ReviewMinutes;
  onSelectScope: (scope: ReviewScope, scopeId: string) => void;
  onSelectMinutes: (minutes: ReviewMinutes) => void;
}) {
  const dueCount = scopeDueCount(due, scope, scopeId);
  const count = reviewQuestionCount(dueCount, due.question_caps, minutes);
  const href = reviewHref(scope, scopeId, minutes);
  return (
    <>
      <div className="ink-review-sheet">
        <ScopeFieldset
          due={due}
          scope={scope}
          scopeId={scopeId}
          onSelect={onSelectScope}
        />
      </div>
      <MinutesFieldset
        minutes={minutes}
        caption={reviewCaption(dueCount, due.question_caps)}
        onSelect={onSelectMinutes}
      />
      <p className="ink-review-note">
        Senpai picked these from your past answers. Your teacher can see this
        session.
      </p>
      <Link to={href} className="ink-primary ink-review-start">
        Start review: {count} {plural(count, 'question')}
      </Link>
    </>
  );
}

function ReviewLoading() {
  return (
    <div className="ink-page ink-review-page" aria-busy="true">
      <ReviewHead />
      <p className="ink-report-visually-hidden" role="status">
        Finding what is due…
      </p>
      <div className="ink-review-sheet" aria-hidden="true">
        <div className="ink-review-skeleton-row" />
        <div className="ink-review-skeleton-row" />
        <div className="ink-review-skeleton-row" />
        <div className="ink-review-skeleton-row" />
      </div>
      <button type="button" className="ink-quiet ink-review-start" disabled>
        Finding what is due…
      </button>
    </div>
  );
}

function ReviewError({ onRetry }: { onRetry: () => void }) {
  return (
    <div className="ink-page ink-review-page">
      <ReviewHead meta="Senpai could not load your due questions." />
      <div className="ink-review-sheet">
        <div className="ink-review-error-actions">
          <button type="button" className="ink-quiet" onClick={onRetry}>
            Try again
          </button>
        </div>
      </div>
    </div>
  );
}

export function ReviewPage() {
  const [due, setDue] = useState<ReviewDue | null>(null);
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const [scope, setScope] = useState<ReviewScope>('mix');
  const [scopeId, setScopeId] = useState('');
  const [minutes, setMinutes] = useState<ReviewMinutes>(5);

  useEffect(() => {
    let cancelled = false;
    reviewDueRequest()
      .then((result) => {
        if (!cancelled) setDue(result);
      })
      .catch(() => {
        if (!cancelled) setFailed(true);
      });
    return () => {
      cancelled = true;
    };
  }, [attempt]);

  const retry = () => {
    setFailed(false);
    setAttempt((value) => value + 1);
  };

  if (failed && !due) return <ReviewError onRetry={retry} />;
  if (!due) return <ReviewLoading />;

  const headMeta =
    due.total_due === 0
      ? 'Nothing is due right now.'
      : `${due.selectable_count} ${plural(due.selectable_count, 'question')} ${due.selectable_count === 1 ? 'is' : 'are'} ready to say again.`;

  return (
    <div className="ink-page ink-review-page">
      <ReviewHead meta={headMeta} />
      {due.total_due === 0 ? (
        <p className="ink-review-empty">
          Senpai will bring the next question back here when it is due.
        </p>
      ) : (
        <ReviewPicker
          due={due}
          scope={scope}
          scopeId={scopeId}
          minutes={minutes}
          onSelectScope={(nextScope, nextId) => {
            setScope(nextScope);
            setScopeId(nextId);
          }}
          onSelectMinutes={setMinutes}
        />
      )}
    </div>
  );
}
