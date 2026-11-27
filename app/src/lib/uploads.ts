/// <reference types="vite/client" />
import * as pdfjsLib from 'pdfjs-dist';
import pdfWorker from 'pdfjs-dist/build/pdf.worker.min.mjs?url';
import type { KeyPoint, Material, Question, QuestionType, Trap } from '../types';
import { makeId } from './store';

pdfjsLib.GlobalWorkerOptions.workerSrc = pdfWorker;

export const MIN_NOTES_WORDS = 45;

export function countWords(text: string): number {
  return (text.match(/[\p{L}\p{N}]+/gu) ?? []).length;
}

export function cleanExtractedText(text: string): string {
  return text
    .replace(/\u00a0/g, ' ')
    .replace(/\r\n?/g, '\n')
    .replace(/[•●▪◦]/g, '\n')
    .replace(/[ \t]+/g, ' ')
    .replace(/\n{3,}/g, '\n\n')
    .replace(/^\s*\d+\s*$/gm, '')
    .trim();
}

export interface PdfExtractionResult {
  text: string;
  pageCount: number;
  pagesWithText: number;
}

export async function extractPdfText(
  file: File,
  onProgress: (percent: number, message: string) => void,
): Promise<PdfExtractionResult> {
  onProgress(4, 'Opening your PDF…');
  const buffer = await file.arrayBuffer();
  const pdf = await pdfjsLib.getDocument({ data: buffer }).promise;
  const chunks: string[] = [];
  let pagesWithText = 0;

  for (let pageNumber = 1; pageNumber <= pdf.numPages; pageNumber += 1) {
    onProgress(
      8 + Math.round(((pageNumber - 1) / pdf.numPages) * 82),
      `Reading page ${pageNumber} of ${pdf.numPages}…`,
    );
    const page = await pdf.getPage(pageNumber);
    const content = await page.getTextContent();
    const pageText = content.items
      .map((item) => ('str' in item ? item.str : ''))
      .join(' ')
      .replace(/\s+/g, ' ')
      .trim();
    if (pageText.length > 12) pagesWithText += 1;
    if (pageText) chunks.push(pageText);
  }

  onProgress(94, 'Cleaning up the text…');
  const text = cleanExtractedText(chunks.join('\n\n'));
  onProgress(100, 'Text extracted');
  return { text, pageCount: pdf.numPages, pagesWithText };
}

export interface OcrResult {
  text: string;
  confidence: number;
}

export async function extractPhotoTexts(
  files: File[],
  onProgress: (percent: number, message: string) => void,
): Promise<OcrResult> {
  if (!files.length) throw new Error('Choose at least one photo first.');
  const { createWorker } = await import('tesseract.js');
  onProgress(4, 'Getting the Hindi, Marathi and Kannada reading packs…');
  let worker: Awaited<ReturnType<typeof createWorker>> | null = null;
  try {
    worker = await createWorker('eng+hin+mar+kan', 1, {
      logger: (message) => {
        if (typeof message.progress !== 'number') return;
        const percent = Math.max(5, Math.min(88, Math.round(8 + message.progress * 80)));
        const label =
          message.status === 'recognizing text'
            ? 'Reading the words in your photo…'
            : 'Warming up the photo reader…';
        onProgress(percent, label);
      },
    });

    const textParts: string[] = [];
    let confidenceSum = 0;
    for (let index = 0; index < files.length; index += 1) {
      onProgress(
        Math.round(10 + (index / files.length) * 75),
        `Reading photo ${index + 1} of ${files.length}…`,
      );
      const result = await worker.recognize(files[index]);
      textParts.push(result.data.text);
      confidenceSum += result.data.confidence || 0;
    }
    onProgress(95, 'Cleaning up the extracted text…');
    const text = cleanExtractedText(textParts.join('\n\n'));
    if (!text || countWords(text) < 8) {
      throw new Error(
        'I could not read enough words from that photo. Try a straighter, brighter photo, or use the paste-text option.',
      );
    }
    onProgress(100, 'Photo text ready');
    return { text, confidence: Math.round(confidenceSum / files.length) };
  } catch (error) {
    if (error instanceof Error && error.message.includes('could not read enough')) throw error;
    throw new Error(
      'The photo reader had trouble with that image. You can try another photo, or paste the text instead.',
    );
  } finally {
    if (worker) {
      await worker.terminate().catch(() => undefined);
    }
  }
}

const PLANT_TRAP_CONTEXT =
  /\b(?:plants?|photosynth\w*|chlorophyll|chloroplasts?|stomata|symbiosis|lichen|rhizobium|insectivorous|pitcher plants?|venus flytraps?)\b/i;

const KNOWN_TRAPS: Array<{ pattern: RegExp; trap: Omit<Trap, 'id'> }> = [
  {
    pattern: /\bphotosynth\w*\b|\bsunlight\b|\bglucose\b/i,
    trap: {
      wrongClaim: 'Plants get their food from the soil.',
      correction:
        'Plants make food in their leaves. The soil supplies water and minerals, not ready-made food.',
      accepts: [
        'plants get food from the soil',
        'plants get their food from the soil',
        'food from soil',
        'khaana mitti se',
        'soil se khaana',
      ],
    },
  },
  {
    pattern: /\bchlorophyll\b|\bchloroplasts?\b/i,
    trap: {
      wrongClaim: "Chlorophyll is the plant's food.",
      correction:
        'Chlorophyll is the green pigment that traps sunlight; the leaf uses that light to make food.',
      accepts: [
        "chlorophyll is the plant's food",
        'chlorophyll is food',
        'chlorophyll plant ka khaana',
      ],
    },
  },
  {
    pattern: /\bstomata\b|\bstoma\b|\bgas exchange\b/i,
    trap: {
      wrongClaim: 'Stomata are roots that absorb water from the soil.',
      correction:
        'Stomata are tiny pores on leaves. They handle gas exchange; roots absorb water.',
      accepts: [
        'stomata are roots',
        'stomata roots absorb water',
        'stomata jad hain',
      ],
    },
  },
  {
    pattern: /\bsymbiosis\b|\blichen\b|\brhizobium\b/i,
    trap: {
      wrongClaim: 'In symbiosis, one organism benefits and the other is harmed.',
      correction:
        'When one is harmed, that is parasitism. In symbiosis, both living things benefit.',
      accepts: [
        'one benefits and the other is harmed',
        'one organism benefits and the other is harmed',
        'ek ko fayda dusre ko nuksan',
      ],
    },
  },
  {
    pattern: /\binsectivorous\b|\bpitcher plants?\b|\bvenus flytraps?\b/i,
    trap: {
      wrongClaim: 'Insectivorous plants eat insects for energy instead of making food.',
      correction:
        'They trap insects for nitrogen, not energy. They still make their own food by photosynthesis.',
      accepts: [
        'eat insects for energy',
        'insects for energy instead of food',
        'keede energy ke liye',
      ],
    },
  },
  {
    pattern: /\bleaves?\b/i,
    trap: {
      wrongClaim: 'Leaves only store food; the plant takes food from the soil.',
      correction:
        'Leaves make food, send it to other plant parts, and store only some of it.',
      accepts: ['leaves only store food', 'food from soil'],
    },
  },
];

function hasPlantContext(text: string): boolean {
  if (PLANT_TRAP_CONTEXT.test(text)) return true;
  // "Leaves" is also a verb ("food leaves the body"), so require a second
  // plant or food-making signal before applying the leaf misconception.
  return (
    /\bleaves?\b/i.test(text) &&
    /\b(?:food|sunlight|carbon dioxide|oxygen|photosynth\w*)\b/i.test(text)
  );
}

function notesTrapFor(text: string): Trap | null {
  for (const known of hasPlantContext(text) ? KNOWN_TRAPS : []) {
    if (known.pattern.test(text)) {
      return { id: makeId('trap'), ...known.trap };
    }
  }
  const negation = text.match(
    /^(.*?)\b(?:is|are|does|do|can|will|should)\s+not\b\s*(.+)$/i,
  );
  if (negation && negation[1].trim().length > 3 && negation[2].trim().length > 3) {
    const claimed = `${negation[1].trim()} ${negation[2].trim()}`;
    return {
      id: makeId('trap'),
      wrongClaim: claimed,
      correction: `Check the notes: ${text.trim()}`,
      accepts: [claimed],
    };
  }
  return null;
}

function normalizeSegment(segment: string): string {
  return segment
    .replace(/^[-–—:;,\s]+|[-–—:;,\s]+$/g, '')
    .replace(/\s+/g, ' ')
    .trim();
}

function splitIntoIdeas(sentence: string): string[] {
  const trimmed = sentence.replace(/[.!?।]+$/g, '').trim();
  const connectorSplit = trimmed
    .split(
      /[,;:]|\b(?:because|using|which|that|while|whereas|so that|so|but|and|or|with)\b/i,
    )
    .map(normalizeSegment)
    .filter((segment) => segment.length > 2);
  const deduped = Array.from(new Set(connectorSplit.map((segment) => segment.toLowerCase())));
  return connectorSplit.filter((segment, index) => deduped.indexOf(segment.toLowerCase()) === index);
}

function extractSubject(sentence: string): { subject: string; verb: string } {
  const match = sentence.match(
    /\b(is|are|was|were|means|refers to|helps?|allows?|makes?|prepares?|uses?|takes?|releases?|absorbs?|traps?|digests?|live[s]?|needs?|gets?|gives?|contains?|grows?|happens?|called|begins?|starts?|carries|moves?|churns?|removes?|forms?|breaks?|mixes?|turns?|passes?|travels?|enters?|leaves?|causes?|produces?|creates?|protects?|supports?|controls?|regulates?|stores?|sends?)\b/i,
  );
  if (!match || match.index === undefined) {
    const clause = sentence.replace(/[.!?।]+$/g, '').split(/[,;:]/)[0].trim();
    const words = clause.split(/\s+/).slice(0, 8).join(' ');
    return { subject: words, verb: '' };
  }
  let before = normalizeSegment(sentence.slice(0, match.index));
  if (!before) before = sentence.split(/\s+/).slice(0, 3).join(' ');
  const words = before.split(/\s+/);
  const subject = words.slice(Math.max(0, words.length - 7)).join(' ');
  return { subject, verb: match[1].toLowerCase() };
}

function shortenForLabel(text: string): string {
  const words = text.split(/\s+/);
  return words.slice(0, 9).join(' ');
}

function weightsForCount(count: number): number[] {
  if (count <= 1) return [10];
  if (count === 2) return [5, 5];
  if (count === 3) return [4, 3, 3];
  if (count === 4) return [3, 3, 2, 2];
  return [2, 2, 2, 2, 2];
}

function pointsFromIdeas(ideas: string[], subject: string): KeyPoint[] {
  const subjectWords = new Set(subject.toLowerCase().split(/\s+/));
  const cleaned = ideas
    .map(normalizeSegment)
    .filter((idea) => idea.split(/\s+/).length >= 1)
    .filter((idea) => idea.toLowerCase() !== subject.toLowerCase())
    .filter((idea) => {
      const words = idea.toLowerCase().split(/\s+/).filter(Boolean);
      return words.some((word) => !subjectWords.has(word) && word.length > 2);
    })
    .slice(0, 4);

  let selected = cleaned;
  if (selected.length < 2) {
    const fallbackWords = Array.from(
      new Set(
        (subject + ' ' + ideas.join(' '))
          .toLowerCase()
          .split(/\s+/)
          .map((word) => word.replace(/[^a-z0-9]/g, ''))
          .filter((word) => word.length >= 5 && !subjectWords.has(word)),
      ),
    ).slice(0, 3);
    selected = [...selected, ...fallbackWords].slice(0, Math.max(2, selected.length));
  }
  const counts = Math.min(5, Math.max(2, selected.length));
  const weights = weightsForCount(counts);
  return weights.map((weight, index) => {
    const idea = selected[index] ?? subject;
    return {
      id: makeId('point'),
      label: shortenForLabel(idea),
      accepts: [idea, idea.replace(/^(the|a|an)\s+/i, '')],
      weight,
    };
  });
}

function definitionPrompt(subject: string, verb: string, sentence: string): string {
  const cleanSubject = subject.replace(/\s+/g, ' ').trim();
  if (/^(is|are|was|were)$/.test(verb)) {
    const plural = /^(are|were)$/.test(verb) || /s$/i.test(cleanSubject.split(/\s+/).slice(-1)[0] ?? '');
    return `What ${plural ? 'are' : 'is'} ${cleanSubject.toLowerCase()}?`;
  }
  if (verb === 'means' || verb === 'refers to') {
    return `What does "${cleanSubject}" mean in these notes?`;
  }
  if (verb === 'begins' || verb === 'starts') {
    return `What happens during ${cleanSubject.toLowerCase()}?`;
  }
  return `What is the main idea about ${cleanSubject.toLowerCase()} in your notes?`;
}

function makeCloze(sentence: string, ideas: string[]): { prompt: string; answers: string[] } | null {
  const candidates = [...ideas]
    .map((idea) => normalizeSegment(idea))
    .filter((idea) => idea.split(/\s+/).length <= 10)
    .sort((a, b) => b.length - a.length);
  const chosen: string[] = [];
  let prompt = sentence.replace(/[.!?।]+$/g, '').trim();
  for (const candidate of candidates) {
    if (chosen.length >= 3) break;
    if (!candidate || candidate.length < 4) continue;
    const escaped = candidate.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    const regex = new RegExp(escaped, 'i');
    if (!regex.test(prompt)) continue;
    prompt = prompt.replace(regex, `_____${chosen.length + 1}_____`);
    chosen.push(candidate);
  }
  if (chosen.length < 2) return null;
  return { prompt: `Fill in the blanks: ${prompt}.`, answers: chosen };
}

export interface GeneratedStudyCard {
  titleSuggestion: string;
  summary: string;
  questions: Question[];
}

export function generateStudyCard(notes: string, preferredTitle?: string): GeneratedStudyCard {
  const cleaned = cleanExtractedText(notes);
  const words = countWords(cleaned);
  if (words < MIN_NOTES_WORDS) {
    throw new Error(
      `These notes are a little too short. Add at least 3 complete ideas (about ${MIN_NOTES_WORDS} words) so I can ask 4 honest questions. Try adding what, why and an example.`,
    );
  }

  const rawSentences = cleaned
    .split(/(?<=[.!?।])\s+|\n+/u)
    .map((sentence) =>
      normalizeSegment(
        sentence
          .replace(/^(\d+[.)]|[-–—•])\s*/, '')
          .replace(/\s+/g, ' '),
      ),
    )
    .filter((sentence) => sentence.split(/\s+/).length >= 7)
    .filter((sentence) => /[a-zA-Z\u0900-\u097f]{3,}/.test(sentence));

  const uniqueSentences = rawSentences.filter(
    (sentence, index) =>
      rawSentences.findIndex((candidate) => candidate.toLowerCase() === sentence.toLowerCase()) === index,
  );
  if (uniqueSentences.length < 4) {
    throw new Error(
      'I need at least 4 complete ideas to build a useful study card. Add a few more sentences with facts, reasons or examples, then try again.',
    );
  }

  const bases = uniqueSentences.slice(0, 8);
  const pattern: QuestionType[] = ['definition', 'explain', 'cause-effect', 'cloze'];
  const questions: Question[] = [];
  let clozeCount = 0;

  for (let index = 0; index < bases.length; index += 1) {
    const sentence = bases[index];
    const ideas = splitIntoIdeas(sentence);
    const { subject, verb } = extractSubject(sentence);
    const preferredType = pattern[index % 4];
    let type = preferredType;
    let prompt = '';
    let keyIdeas = ideas;
    let expectedAnswer = sentence;

    if (preferredType === 'definition') {
      prompt = definitionPrompt(subject, verb, sentence);
    } else if (preferredType === 'explain') {
      prompt = `Tell me about ${subject.toLowerCase()} in your own words.`;
    } else if (preferredType === 'cause-effect') {
      prompt = `Why does ${subject.toLowerCase()} matter in this topic?`;
    } else {
      const cloze = makeCloze(sentence, ideas);
      if (cloze) {
        clozeCount += 1;
        prompt = cloze.prompt;
        keyIdeas = cloze.answers;
        expectedAnswer = cloze.answers.join(' · ');
      } else {
        type = 'explain';
        prompt = `Explain what ${subject.toLowerCase()} does in your own words.`;
      }
    }

    const points = pointsFromIdeas(keyIdeas, subject);
    if (!prompt || points.length < 2) continue;
    const trapCandidate = notesTrapFor(sentence);
    questions.push({
      id: makeId('question'),
      number: questions.length + 1,
      type,
      prompt: { en: prompt, hi: prompt, hinglish: prompt },
      hint: {
        en: `Look back at the notes about ${subject.toLowerCase()}. Say the idea in your own words, one part at a time.`,
        hi: `Look back at the notes about ${subject.toLowerCase()}. Say the idea in your own words, one part at a time.`,
        hinglish: `Notes mein ${subject.toLowerCase()} wali line dekho. Apne shabdon mein, ek-ek hissa bol do.`,
      },
      expectedAnswer,
      keyPoints: points,
      traps: trapCandidate
        ? [
            {
              ...trapCandidate,
              id: makeId('trap'),
            },
          ]
        : [],
    });
    if (questions.length >= 8) break;
  }

  if (questions.length < 4) {
    throw new Error(
      'I could not find enough complete ideas to ask 4 questions. Add a few full sentences about what something is, why it happens, or give an example.',
    );
  }

  if (clozeCount === 0) {
    const cloze = makeCloze(bases[3] ?? bases[0], splitIntoIdeas(bases[3] ?? bases[0]));
    if (cloze) {
      const target = questions[3];
      const source = bases[3] ?? bases[0];
      const { subject } = extractSubject(source);
      const points = pointsFromIdeas(cloze.answers, subject);
      target.type = 'cloze';
      target.prompt = { ...target.prompt, en: cloze.prompt };
      target.expectedAnswer = cloze.answers.join(' · ');
      target.keyPoints = points;
    }
  }

  const firstLine = cleaned.split('\n').find((line) => line.trim().length > 3)?.trim() ?? '';
  const titleSuggestion =
    preferredTitle?.trim() ||
    (firstLine.length <= 60 && !/[.!?।]$/.test(firstLine) ? firstLine : 'My study notes');

  return {
    titleSuggestion,
    summary: uniqueSentences[0].slice(0, 240),
    questions,
  };
}

export function materialFromStudyCard(
  title: string,
  notes: string,
  card: GeneratedStudyCard,
  classLevel: string,
  subject: string,
): Material {
  return {
    id: makeId('material'),
    title: title.trim() || card.titleSuggestion,
    chapter: title.trim() || card.titleSuggestion,
    subject,
    classLevel,
    emoji: '📘',
    summary: card.summary,
    notes: cleanExtractedText(notes),
    taraNotes: card.questions
      .slice(0, 5)
      .map((question) => question.expectedAnswer)
      .filter(Boolean),
    questions: card.questions,
    source: 'upload',
    createdAt: new Date().toISOString(),
  };
}
