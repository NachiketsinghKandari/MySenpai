import type { ApiProgress, ApiQuestion } from '../lib/api';
import { formatReviewDueLine, reviewEyebrowText } from '../lib/reviewSession';

/** SR2 card eyebrow naming the question's source subject and chapter. */
export function ReviewEyebrow({ question }: { question: ApiQuestion | null }) {
  const text = reviewEyebrowText(question);
  return text ? <p className="recite-review-eyebrow">{text}</p> : null;
}

/** SR2 due line under the prompt: last practised, landed count. */
export function ReviewDueLine({ progress }: { progress: ApiProgress | null }) {
  const text = formatReviewDueLine(progress);
  return text ? <p className="recite-review-due">{text}</p> : null;
}
