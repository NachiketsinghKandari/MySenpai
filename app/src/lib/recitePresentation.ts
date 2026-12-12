import type { ApiProgress } from './api';

/**
 * Whether the "points said" chips belong to the prompt on screen.
 *
 * The follow-up prompt reuses the answered question's progress frame. Those
 * chips describe the main answer, not the follow-up, so they must not follow
 * the child into the extra question. The same guard drops a late progress
 * frame from a different question instead of painting its labels on this one.
 */
export function shouldShowSaidPoints({
  stage,
  reveal,
  summary,
  progress,
  questionId,
  visibleCount,
}: {
  stage: string;
  reveal: boolean;
  summary: boolean;
  progress: ApiProgress | null;
  questionId: string | null;
  visibleCount: number;
}): boolean {
  if (stage !== 'live' || reveal || summary || visibleCount === 0) return false;
  if (progress?.stage === 'followup') return false;
  if (progress && questionId && progress.question_id !== questionId) return false;
  return true;
}
