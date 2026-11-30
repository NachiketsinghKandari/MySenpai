import type { RefObject } from 'react';

export function AnswerReveal({
  answer,
  points,
  activeWord,
  exiting,
  sectionRef,
}: {
  answer: string;
  points: string[];
  activeWord: number;
  exiting?: boolean;
  sectionRef?: RefObject<HTMLElement | null>;
}) {
  const words = answer.split(/\s+/).filter(Boolean);
  const complete = words.length > 0 && activeWord >= words.length - 1;

  return (
    <section
      ref={sectionRef}
      className={`answer-reveal${complete ? ' is-complete' : ''}${exiting ? ' is-exiting' : ''}`}
      aria-label="The answer Tara read"
      tabIndex={-1}
    >
      <p className="answer-reveal-text">
        {words.map((word, index) => (
          <span key={`${word}-${index}`} className={index <= activeWord ? 'is-said' : undefined}>
            {word}
            {index < words.length - 1 ? ' ' : ''}
          </span>
        ))}
      </p>
      {points.length > 0 && (
        <ul className="answer-reveal-points" aria-label="Key points">
          {points.map((point) => (
            <li key={point}>{point}</li>
          ))}
        </ul>
      )}
    </section>
  );
}
