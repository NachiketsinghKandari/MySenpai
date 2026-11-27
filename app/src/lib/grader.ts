import type { KeyPoint, Question, Trap, Verdict } from '../types';

export interface GradeResult {
  score: number;
  maxScore: number;
  verdict: Verdict;
  landedPoints: KeyPoint[];
  missedPoints: KeyPoint[];
  trapsTriggered: Trap[];
  feedback: string;
  correction?: string;
  hint?: string;
  isIDontKnow: boolean;
}

const WORD_STOP = new Set([
  'a',
  'an',
  'and',
  'are',
  'as',
  'at',
  'be',
  'because',
  'by',
  'can',
  'did',
  'for',
  'from',
  'has',
  'have',
  'in',
  'is',
  'it',
  'its',
  'of',
  'on',
  'or',
  'that',
  'the',
  'their',
  'them',
  'this',
  'to',
  'was',
  'were',
  'which',
  'will',
  'with',
  'use',
  'used',
  'uses',
  'using',
]);

const NEGATIONS = new Set([
  'not',
  'no',
  'never',
  'cannot',
  "can't",
  'none',
  'without',
  'nahi',
  'nahin',
  'na',
  'mat',
  'नहीं',
  'मत',
  'बिना',
]);

const DEVANAGARI_DIGITS = '०१२३४५६७८९';

export function normalizeText(input: string): string {
  const cleaned = input
    .normalize('NFKD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/[₀₁₂₃₄₅₆₇₈₉]/g, (digit) => String('₀₁₂₃₄₅₆₇₈₉'.indexOf(digit)))
    .replace(/[०-९]/g, (digit) => String(DEVANAGARI_DIGITS.indexOf(digit)))
    .toLowerCase()
    .replace(/[’‘`]/g, "'")
    .replace(/[^a-z0-9\u0900-\u097f\u0c80-\u0cff\u0d00-\u0d7f']+/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();

  return cleaned
    .replace(/\bco\s*2\b/g, 'co2')
    .replace(/\bc\s*o\s*2\b/g, 'co2')
    .replace(/\bco\s*two\b/g, 'co2');
}

function tokenize(text: string): string[] {
  return normalizeText(text).split(' ').filter(Boolean);
}

function contentTokens(phrase: string): string[] {
  const all = tokenize(phrase);
  const content = all.filter((token) => !WORD_STOP.has(token));
  return content.length ? content : all;
}

function editDistanceAtMost(a: string, b: string, maxDistance: number): boolean {
  if (a === b) return true;
  if (Math.abs(a.length - b.length) > maxDistance) return false;
  const previous = new Array(b.length + 1);
  for (let j = 0; j <= b.length; j += 1) previous[j] = j;
  for (let i = 1; i <= a.length; i += 1) {
    let lastDiagonal = previous[0];
    previous[0] = i;
    let rowMin = previous[0];
    for (let j = 1; j <= b.length; j += 1) {
      const oldDiagonal = previous[j];
      const cost = a[i - 1] === b[j - 1] ? 0 : 1;
      previous[j] = Math.min(previous[j] + 1, previous[j - 1] + 1, lastDiagonal + cost);
      lastDiagonal = oldDiagonal;
      rowMin = Math.min(rowMin, previous[j]);
    }
    if (rowMin > maxDistance) return false;
  }
  return previous[b.length] <= maxDistance;
}

function allowedSpellingDistance(token: string): number {
  if (token.length < 6) return 0;
  if (token.length <= 8) return 1;
  return 2;
}

function tokenMatches(expected: string, actual: string): boolean {
  if (expected === actual) return true;
  // Only long words get a spelling allowance. Short words such as make/take are
  // different claims, not spelling slips, and must never be treated as synonyms.
  if (expected.length < 6 || actual.length < 6) return false;
  return editDistanceAtMost(expected, actual, allowedSpellingDistance(expected));
}

function hasToken(answerTokens: string[], expected: string): boolean {
  return answerTokens.some((token) => tokenMatches(expected, token));
}

function phraseStarts(normalized: string, phrase: string): number[] {
  if (!phrase) return [];
  const positions: number[] = [];
  const padded = ` ${normalized} `;
  const needle = ` ${phrase} `;
  let from = 0;
  while (from < padded.length) {
    const found = padded.indexOf(needle, from);
    if (found < 0) break;
    positions.push(found);
    from = found + 1;
  }
  return positions;
}

function isNegatedAt(normalized: string, index: number): boolean {
  const before = normalized.slice(0, index).trim().split(' ').slice(-4);
  return before.some((token) => NEGATIONS.has(token));
}

/**
 * A phrase counts only when the student expresses it. Exact phrases are accepted
 * directly; flexible matching only checks that every meaningful word appeared.
 * Fuzzy matching is limited to small spelling slips and never invents a claim.
 */
export function expressesPhrase(rawAnswer: string, acceptedPhrase: string): boolean {
  const answer = normalizeText(rawAnswer);
  const phrase = normalizeText(acceptedPhrase);
  if (!answer || !phrase) return false;

  if (phraseStarts(answer, phrase).some((position) => !isNegatedAt(answer, position))) {
    return true;
  }

  const answerTokens = answer.split(' ');
  const expectedTokens = contentTokens(phrase);
  if (!expectedTokens.length) return false;
  return expectedTokens.every((token) => hasToken(answerTokens, token));
}

function trapIsPresent(rawAnswer: string, trap: Trap): boolean {
  const answer = normalizeText(rawAnswer);
  return trap.accepts.some((accepted) => {
    const phrase = normalizeText(accepted);
    if (!phrase) return false;
    const padded = ` ${answer} `;
    return phraseStarts(answer, phrase).some((position) => !isNegatedAt(answer, position)) && padded.includes(` ${phrase} `);
  });
}

function joinNatural(items: string[]): string {
  if (items.length === 0) return '';
  if (items.length === 1) return items[0];
  if (items.length === 2) return `${items[0]} and ${items[1]}`;
  return `${items.slice(0, -1).join(', ')} and ${items[items.length - 1]}`;
}

function plural(count: number, singular: string, pluralWord: string): string {
  return count === 1 ? singular : pluralWord;
}

function buildFeedback(
  landedPoints: KeyPoint[],
  missedPoints: KeyPoint[],
  trapsTriggered: Trap[],
  isIDontKnow: boolean,
): { feedback: string; correction?: string } {
  const correction = trapsTriggered[0]?.correction;
  const landed = landedPoints.map((point) => point.label);
  const missed = missedPoints.map((point) => point.label);

  if (isIDontKnow) {
    return {
      feedback:
        "It's okay not to know yet. Look at Tara's hint, take your time, and then try the question again.",
    };
  }

  if (trapsTriggered.length > 0) {
    const lead =
      landed.length > 0
        ? `You already found ${joinNatural(landed)}. Let's fix one idea before we add more.`
        : "Let's fix this one together — there is no rush.";
    return {
      feedback: `${lead} ${correction}`,
      correction,
    };
  }

  if (landed.length === 0) {
    return {
      feedback: `Let's build this answer together. Start with ${missed[0] ?? 'one key idea'}, then add one more detail. You can try as many times as you like.`,
    };
  }

  if (landed.length >= 3) {
    const extra = missed.length
      ? ` One thing to add: ${missed[0]}.`
      : ' You covered every key idea.';
    return { feedback: `You got ${joinNatural(landed)} exactly right.${extra}` };
  }

  const next = missed[0];
  if (landed.length === 2) {
    return {
      feedback: `You got ${joinNatural(landed)} exactly right. ${
        next ? `One piece to add: ${next}.` : 'That covers every key idea.'
      }`,
    };
  }

  return {
    feedback: `You got ${landed[0]} exactly right. ${
      next ? `Now add ${next}.` : 'That covers every key idea.'
    }`,
  };
}

export function gradeAnswer(question: Question, rawAnswer: string): GradeResult {
  const answer = normalizeText(rawAnswer);
  const maxScore = question.keyPoints.reduce((sum, point) => sum + point.weight, 0) || 10;

  if (!answer) {
    return {
      score: 0,
      maxScore,
      verdict: 'incorrect',
      landedPoints: [],
      missedPoints: question.keyPoints,
      trapsTriggered: [],
      feedback: 'Take your time. Tap the mic when you are ready, or type your answer.',
      isIDontKnow: false,
    };
  }

  const iDontKnowPatterns = [
    "i don't know",
    'i dont know',
    'i do not know',
    'no idea',
    'not sure',
    'pata nahi',
    'nahi pata',
    'mujhe nahi pata',
    'पता नहीं',
    'मुझे नहीं पता',
    'नहीं मालूम',
  ];
  const isIDontKnow =
    iDontKnowPatterns.some((pattern) => answer.includes(normalizeText(pattern))) &&
    answer.split(' ').length <= 9;

  if (isIDontKnow) {
    return {
      score: 0,
      maxScore,
      verdict: 'incorrect',
      landedPoints: [],
      missedPoints: question.keyPoints,
      trapsTriggered: [],
      feedback: buildFeedback([], question.keyPoints, [], true).feedback,
      hint: question.hint.en,
      isIDontKnow: true,
    };
  }

  const landedPoints = question.keyPoints.filter((point) =>
    point.accepts.some((accepted) => expressesPhrase(rawAnswer, accepted)),
  );
  const missedPoints = question.keyPoints.filter((point) => !landedPoints.includes(point));
  const trapsTriggered = question.traps.filter((candidate) => trapIsPresent(rawAnswer, candidate));

  const rawScore = Math.min(
    maxScore,
    landedPoints.reduce((sum, point) => sum + point.weight, 0),
  );
  const score = trapsTriggered.length ? Math.min(rawScore, 4) : rawScore;
  const verdict: Verdict = score >= 8 ? 'correct' : score >= 4 ? 'partial' : 'incorrect';
  const copy = buildFeedback(landedPoints, missedPoints, trapsTriggered, false);

  return {
    score,
    maxScore,
    verdict,
    landedPoints,
    missedPoints,
    trapsTriggered,
    feedback: copy.feedback,
    correction: copy.correction,
    hint: score < 4 ? question.hint.en : undefined,
    isIDontKnow: false,
  };
}

export function expectedAnswerConversationText(question: Question): string {
  return question.expectedAnswer;
}
