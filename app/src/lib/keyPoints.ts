/** The most key points one question can carry. */
export const MAX_KEY_POINTS = 8;

/** Trim, drop blanks and cap: the one key-point normaliser for upload and edit. */
export function cleanPoints(points: string[], max: number = MAX_KEY_POINTS): string[] {
  return points.map((point) => point.trim()).filter(Boolean).slice(0, max);
}
