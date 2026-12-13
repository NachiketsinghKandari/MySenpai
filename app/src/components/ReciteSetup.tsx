import {
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  Headphones,
  Mic,
  ShieldCheck,
} from 'lucide-react';
import { Link } from '../lib/router';
import type { ApiChapterDetail } from '../lib/api';
import type { RecitationCopy } from '../lib/recitationCopy';
import { ChapterModes } from './ChapterModes';
import { TUTOR_NAME } from '../lib/tutor';

/** Chapter-mode setup face (L1): title, meta, and the one gold start. */
export function ReciteSetup({
  detail,
  copy,
  backHome,
  continuing,
  onStart,
}: {
  detail: ApiChapterDetail;
  copy: RecitationCopy;
  backHome: string;
  continuing: boolean;
  onStart: () => void;
}) {
  return (
    <div className="page recite-setup-page">
      <div className="chapter-mode-row">
        <Link to="/home" className="back-link">
          <ArrowLeft size={17} /> {backHome}
        </Link>
        <ChapterModes chapterId={detail.chapter.id} active="practice" />
      </div>
      <section className="recite-setup-hero">
        <div>
          <p className="eyebrow">
            {detail.assignment ? copy.assignedBy(copy.teacherName) : copy.practiceChapter}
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
        <button type="button" className="button button-primary button-large" onClick={onStart}>
          <Mic size={20} /> {copy.startQuestion(detail.chapter.question_count)}{' '}
          <ArrowRight size={18} />
        </button>
        <p className="tiny-print">
          {continuing ? copy.continuingSession : copy.micPermission}
        </p>
      </section>

      {detail.assignment && (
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
