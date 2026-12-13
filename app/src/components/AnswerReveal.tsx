import type { RefObject } from 'react';
import { recitationCopy, type RecitationCopy } from '../lib/recitationCopy';
import type { WordMarks } from '../lib/wordTiming';

export function AnswerReveal({
  answer,
  points,
  activeWord,
  marks,
  exiting,
  question,
  copy = recitationCopy('en'),
  sectionRef,
}: {
  answer: string;
  points: string[];
  activeWord: number;
  marks?: WordMarks;
  exiting?: boolean;
  question?: string;
  copy?: RecitationCopy;
  sectionRef?: RefObject<HTMLElement | null>;
}) {
  // The server's marks own the tokenization when present, so the underline
  // index and the displayed words can never disagree.
  const words = marks
    ? marks.words.map((word) => word.text)
    : answer.split(/\s+/).filter(Boolean);
  const complete = words.length > 0 && activeWord >= words.length - 1;

  return (
    <section
      ref={sectionRef}
      className={`answer-reveal${complete ? ' is-complete' : ''}${exiting ? ' is-exiting' : ''}`}
      aria-label={copy.revealAria}
      tabIndex={-1}
    >
      {question?.trim() ? <p className="reveal-question">{question}</p> : null}
      <p className="answer-reveal-text">
        {words.map((word, index) => (
          <span key={`${word}-${index}`} className={index <= activeWord ? 'spoken-word is-said' : 'spoken-word'}>
            {word}
            {index < words.length - 1 ? ' ' : ''}
          </span>
        ))}
      </p>
      {points.length > 0 && (
        <ul className="answer-reveal-points" aria-label={copy.keyPoints}>
          {points.map((point) => (
            <li key={point}>{point}</li>
          ))}
        </ul>
      )}
    </section>
  );
}
