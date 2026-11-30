import type { RefObject } from 'react';
import { ArrowRight, Keyboard, Loader2, Mic, RotateCcw } from 'lucide-react';
import { alignReadback, readbackWords } from '../lib/readback';

export function Readback({
  answer,
  heard,
  done,
  busy,
  typedOpen,
  micUnsupported,
  nextLabel,
  sectionRef,
  onHeard,
  onSubmit,
  onRetry,
  onToggleTyping,
}: {
  answer: string;
  heard: string;
  done: boolean;
  busy: boolean;
  typedOpen: boolean;
  micUnsupported: boolean;
  nextLabel: string;
  sectionRef?: RefObject<HTMLElement | null>;
  onHeard: (text: string) => void;
  onSubmit: (text: string) => void;
  onRetry: () => void;
  onToggleTyping: () => void;
}) {
  const words = readbackWords(answer);
  const alignment = alignReadback(words, heard, done);
  const hasWords = alignment.matched > 0;
  const canSubmit = Boolean(heard.trim()) && !busy;

  return (
    <section
      ref={sectionRef}
      className={`sayback${done ? ' is-checked' : ''}`}
      aria-label="Now you say it"
      tabIndex={-1}
    >
      <div className="sayback-head">
        <h2>Now you say it.</h2>
        <p className="sayback-lead">
          Read the answer back to me, out loud, at your own pace. Each word you say
          turns ink; a word you skip gets a mark.
        </p>
      </div>

      <p className="sayback-text" aria-label={answer}>
        {words.map((word, index) => {
          const state = alignment.states[index];
          const isCurrent = !done && index === alignment.current;
          return (
            <span
              // The answer is static for the life of this panel, so the index is
              // the stable key even when a word repeats.
              key={index}
              className={`sayback-word is-${state}${isCurrent ? ' is-current' : ''}`}
            >
              {word}
              {state === 'missed' && (
                <span className="sayback-miss" aria-hidden="true">
                  ×
                </span>
              )}
              {index < words.length - 1 ? ' ' : ''}
            </span>
          );
        })}
      </p>

      <p className="sayback-status" role="status" aria-live="polite">
        {!heard.trim()
          ? micUnsupported
            ? 'Your browser cannot hear you here. Type the answer instead.'
            : 'Start reading when you are ready.'
          : done
            ? alignment.complete
              ? 'Every word matched.'
              : `${alignment.missed} ${alignment.missed === 1 ? 'word' : 'words'} missed.`
            : `${alignment.matched} of ${alignment.total} words matched.`}
      </p>

      {(typedOpen || micUnsupported) && (
        <div className="typing-fallback sayback-typed">
          <label htmlFor="sayback-typed">Type what you said instead</label>
          <textarea
            id="sayback-typed"
            value={heard}
            onChange={(event) => onHeard(event.target.value)}
            rows={3}
            placeholder="Type the answer as you said it…"
          />
        </div>
      )}

      <div className="sayback-actions">
        {(hasWords || done) && (
          <button type="button" className="button button-secondary" onClick={onRetry} disabled={busy}>
            <RotateCcw size={16} /> {done ? 'Say it again' : 'Start over'}
          </button>
        )}
        {!micUnsupported && (
          <button type="button" className="button button-ghost" onClick={onToggleTyping}>
            {typedOpen ? <Mic size={16} /> : <Keyboard size={16} />}{' '}
            {typedOpen ? 'Use my voice' : 'Type instead'}
          </button>
        )}
        <button
          type="button"
          className="button button-primary"
          onClick={() => onSubmit(heard)}
          disabled={!canSubmit}
        >
          {busy ? <Loader2 size={16} className="spin" /> : null}
          {busy ? 'Saving…' : nextLabel}
          {!busy && <ArrowRight size={16} />}
        </button>
      </div>
    </section>
  );
}
