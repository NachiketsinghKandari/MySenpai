// Word matching for "Now you say it".
//
// The child reads the model answer back while the browser hears them. This is
// not a grade; it is a read-along. The alignment is order-aware and forgiving:
// a word counts as said when it appears in the same order as the answer, and a
// word the child skipped turns vermilion once they have moved past it.

export type ReadbackWordState = 'pending' | 'said' | 'missed';

export interface ReadbackAlignment {
  states: ReadbackWordState[];
  matched: number;
  missed: number;
  total: number;
  complete: boolean;
  /** First word still waiting to be said, or -1 when the answer is done. */
  current: number;
}

export function readbackWords(text: string): string[] {
  return (text || '').split(/\s+/).filter(Boolean);
}

function clean(word: string): string {
  return word
    .toLowerCase()
    .normalize('NFKD')
    .replace(/[\u0300-\u036f]/g, '')
    // Keep combining marks. Devanagari vowel signs are marks, not letters;
    // dropping them would make "कुत्र्याचे" and "कुत्र्याच" compare equal.
    .replace(/[^\p{L}\p{M}\p{N}]/gu, '');
}

function heardWords(text: string): string[] {
  return readbackWords(text).map(clean).filter(Boolean);
}

/**
 * Join two read-along transcripts without dropping or duplicating words.
 *
 * Deepgram ends a segment at each pause and the browser can revise the word it
 * is still hearing. Keep the fuller version when one contains the other, and
 * join on the longest shared seam otherwise. Replacing instead of joining was
 * what made a correctly-read answer look like only its final clause was said.
 */
export function mergeHeard(previous: string, next: string): string {
  const a = (previous || '').trim();
  const b = (next || '').trim();
  if (!a) return b;
  if (!b) return a;
  const aWords = heardWords(a);
  const bWords = heardWords(b);
  if (!aWords.length) return b;
  if (!bWords.length) return a;
  if (bWords.length >= aWords.length && aWords.every((word, index) => word === bWords[index])) {
    return b;
  }
  if (aWords.length >= bWords.length && bWords.every((word, index) => word === aWords[index])) {
    return a;
  }
  const limit = Math.min(aWords.length, bWords.length);
  for (let overlap = limit; overlap > 0; overlap -= 1) {
    if (
      aWords.slice(aWords.length - overlap).join(' ') ===
      bWords.slice(0, overlap).join(' ')
    ) {
      const extra = readbackWords(b).slice(overlap).join(' ');
      return extra ? `${a} ${extra}` : a;
    }
  }
  return `${a} ${b}`;
}

/**
 * Align what was heard against the answer.
 *
 * `finished` turns every word that was not said into a miss. While the child is
 * still talking, only words they have already moved past are marked, so the
 * line does not fill with crosses ahead of them.
 */
export function alignReadback(
  targetWords: string[],
  heard: string,
  finished = false,
): ReadbackAlignment {
  const target = targetWords.map(clean);
  const heardWords = readbackWords(heard).map(clean).filter(Boolean);
  const rows = target.length;
  const columns = heardWords.length;

  // Longest common subsequence, suffix table. The answers are short; this is
  // cheap even at 60 words and it keeps duplicate words in the right place.
  const table = Array.from({ length: rows + 1 }, () => new Int32Array(columns + 1));
  for (let row = rows - 1; row >= 0; row -= 1) {
    for (let column = columns - 1; column >= 0; column -= 1) {
      table[row][column] =
        target[row] && target[row] === heardWords[column]
          ? table[row + 1][column + 1] + 1
          : Math.max(table[row + 1][column], table[row][column + 1]);
    }
  }

  const said = new Array<boolean>(rows).fill(false);
  let row = 0;
  let column = 0;
  let furthest = -1;
  while (row < rows && column < columns) {
    if (
      target[row] &&
      target[row] === heardWords[column] &&
      table[row][column] === table[row + 1][column + 1] + 1
    ) {
      said[row] = true;
      furthest = row;
      row += 1;
      column += 1;
    } else if (table[row + 1][column] >= table[row][column + 1]) {
      row += 1;
    } else {
      column += 1;
    }
  }

  const states = target.map((word, index): ReadbackWordState => {
    if (said[index]) return 'said';
    if (index < furthest) return 'missed';
    return 'pending';
  });
  if (finished) {
    for (let index = 0; index < states.length; index += 1) {
      if (!said[index]) states[index] = 'missed';
    }
  }

  const matched = states.filter((state) => state === 'said').length;
  const missed = states.filter((state) => state === 'missed').length;
  const current = states.findIndex((state) => state === 'pending');

  return {
    states,
    matched,
    missed,
    total: rows,
    complete: rows > 0 && matched === rows,
    current,
  };
}
