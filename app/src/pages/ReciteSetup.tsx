import {
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  Headphones,
  Mic,
  ShieldCheck,
} from 'lucide-react';
import { ChapterModes } from '../components/ChapterModes';
import { Link } from '../lib/router';
import { TUTOR_NAME } from '../lib/tutor';
import { REVIEW_CHAPTER_ID, type ApiChapterDetail, type ApiReviewDue } from '../lib/api';
import { asAnswerLanguage } from '../lib/languages';
import type { RecitationCopy } from '../lib/recitationCopy';

interface SetupCopy {
  copy: RecitationCopy;
  uiCopy: { backHome: string };
}

interface ReciteSetupProps extends SetupCopy {
  detail: ApiChapterDetail;
  onStart: () => void;
  /** An open session exists for this chapter; Start continues it. */
  resuming: boolean;
  /** Review sessions have no chapter pages, so the mode tabs stay off. */
  isReview: boolean;
}

/** The chapter-detail card a review session renders, from the due summary. */
export function reviewDetailFrom(due: ApiReviewDue): ApiChapterDetail {
  const language = asAnswerLanguage(due.language || 'en');
  return {
    chapter: {
      id: REVIEW_CHAPTER_ID,
      title: 'Mixed review',
      summary: 'Questions from your chapters that are due for practice.',
      language,
      emoji: '',
      class_level: 'Mixed',
      subject_id: '',
      teacher_id: null,
      ncert_ref: null,
      question_count: due.due_count,
    },
    subject: {
      id: REVIEW_CHAPTER_ID,
      name: 'Mixed review',
      code: 'REVIEW',
      class_level: 'Mixed',
      is_language: false,
      configurable: false,
    },
    questions: [],
    assignment: null,
  };
}

/** The setup stage: what this practice is, and the one action that starts it. */
export function ReciteSetup({
  detail,
  onStart,
  resuming,
  isReview,
  copy,
  uiCopy,
}: ReciteSetupProps) {
  return (
    <div className="page recite-setup-page">
      <div className="chapter-mode-row">
        <Link to="/" className="back-link">
          <ArrowLeft size={17} /> {uiCopy.backHome}
        </Link>
        {!isReview && <ChapterModes chapterId={detail.chapter.id} active="practice" />}
      </div>
      <section className="recite-setup-hero">
        <div>
          <p className="eyebrow">
            {isReview
              ? 'Due for review'
              : detail.assignment
                ? copy.assignedBy(copy.teacherName)
                : copy.practiceChapter}
          </p>
          <h1>
            {copy.letsPractiseBefore}
            <span className="highlighter">
              {detail.chapter.title}
              {copy.letsPractiseAfter}
            </span>
          </h1>
          <p className="page-lead">{detail.chapter.summary}</p>
          <div className="meta-row">
            <span>
              <Headphones size={15} /> {copy.questionsCount(detail.chapter.question_count)}
            </span>
            <span>
              <Mic size={15} /> {copy.voiceFirst}
            </span>
            <span>
              <ShieldCheck size={15} /> {copy.noTimer}
            </span>
          </div>
        </div>
      </section>

      <section className="recite-start-card">
        <div>
          <h2>{copy.startCardTitle(detail.chapter.question_count)}</h2>
          <p className="muted">{copy.startCardBody(TUTOR_NAME)}</p>
        </div>
        <button
          type="button"
          className="button button-primary button-large"
          data-testid="recite-start-button"
          onClick={onStart}
        >
          <Mic size={20} /> {isReview ? 'Test your memory' : copy.startPractice} <ArrowRight size={18} />
        </button>
        <p className="tiny-print">
          {resuming ? copy.continuingSession : copy.micPermission}
        </p>
      </section>

      {!isReview && detail.assignment && (
        <section className="recite-assignment-note">
          <CheckCircle2 size={18} />
          <div>
            <strong>{detail.assignment.title}</strong>
            <p>{detail.assignment.instructions}</p>
          </div>
        </section>
      )}
    </div>
  );
}
