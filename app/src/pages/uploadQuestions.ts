import type { ApiExtractedQuestion } from '../lib/api';
import { cleanPoints, MAX_KEY_POINTS } from '../lib/keyPoints';

export { MAX_KEY_POINTS };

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
