import { useEffect, useRef, type RefObject } from 'react';
import { ArrowRight, Keyboard, Loader2, Mic, RotateCcw } from 'lucide-react';
import { alignReadback, readbackWords } from '../lib/readback';
import { recitationCopy, type RecitationCopy } from '../lib/recitationCopy';
export function Readback({
  answer,
  heard,
  done,
  busy,
  typedOpen,
  micUnsupported,
  nextLabel,
  question,
  copy = recitationCopy('en'),
  sectionRef,
  onTyped,
  onSubmit,
  onRetry,
  onToggleTyping,
  onLanded,
}: {
  answer: string;
  heard: string;
  done: boolean;
  busy: boolean;
  typedOpen: boolean;
  micUnsupported: boolean;
  nextLabel: string;
  question?: string;
  copy?: RecitationCopy;
  sectionRef?: RefObject<HTMLElement | null>;
  onTyped: (text: string) => void;
  onSubmit: (text: string) => void;
  onRetry: () => void;
  onToggleTyping: () => void;
  /** Fires once per read-back, the moment every word has landed. */
  onLanded?: () => void;
}) {
  const words = readbackWords(answer);
  const alignment = alignReadback(words, heard, done);
  const hasWords = alignment.matched > 0;
  const canSubmit = Boolean(heard.trim()) && !busy;
  const landedRef = useRef(false);

  useEffect(() => {
    if (!alignment.complete) {
      landedRef.current = false;
      return;
    }
    // D13: the correct cue fires only after the recorder closes (done),
    // never mid-utterance while the child is still being heard. Submit
    // stops capture before setting done, so the cue lands right after.
    if (!done) return;
    // One cue per read-back. "Say it again" clears the words, which re-arms it.
    if (landedRef.current) return;
    landedRef.current = true;
    onLanded?.();
  }, [alignment.complete, done, onLanded]);

  return (
    <section
      ref={sectionRef}
      className={`sayback${done ? ' is-checked' : ''}`}
      aria-label={copy.readbackAria}
      tabIndex={-1}
    >
      {question?.trim() ? <p className="reveal-question">{question}</p> : null}
      <div className="sayback-head">
        <h2>{copy.readbackHeading}</h2>
        <p className="sayback-lead">{copy.readbackLead}</p>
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
              className={`spoken-word sayback-word is-${state}${isCurrent ? ' is-current' : ''}`}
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
            ? copy.readbackMicUnsupported
            : copy.readbackStart
          : done
            ? alignment.complete
              ? copy.readbackEveryWord
              : copy.readbackMissed(alignment.missed)
            : copy.readbackMatched(alignment.matched, alignment.total)}
      </p>

      {(typedOpen || micUnsupported) && (
        <div className="typing-fallback sayback-typed">
          <label htmlFor="sayback-typed">{copy.readbackTypedLabel}</label>
          <textarea
            id="sayback-typed"
            value={heard}
            onChange={(event) => onTyped(event.target.value)}
            rows={3}
            placeholder={copy.readbackTypedPlaceholder}
          />
        </div>
      )}

      <div className="sayback-actions">
        {(hasWords || done) && (
          <button type="button" className="button button-secondary" onClick={onRetry} disabled={busy}>
            <RotateCcw size={16} /> {done ? copy.readbackSayAgain : copy.readbackStartOver}
          </button>
        )}
        {!micUnsupported && (
          <button type="button" className="button button-ghost" onClick={onToggleTyping}>
            {typedOpen ? <Mic size={16} /> : <Keyboard size={16} />}{' '}
            {typedOpen ? copy.readbackUseVoice : copy.readbackTypeInstead}
          </button>
        )}
        <button
          type="button"
          className="button button-primary"
          onClick={() => onSubmit(heard)}
          disabled={!canSubmit}
        >
          {busy ? <Loader2 size={16} className="spin" /> : null}
          {busy ? copy.saving : nextLabel}
          {!busy && <ArrowRight size={16} />}
        </button>
      </div>
    </section>
  );
}
