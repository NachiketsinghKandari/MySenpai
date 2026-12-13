import { useEffect, useRef, type RefObject } from 'react';
import { ArrowRight, Keyboard, Loader2, Mic, RotateCcw } from 'lucide-react';
import { alignReadback, readbackWords } from '../lib/readback';
import { recitationCopy, type RecitationCopy } from '../lib/recitationCopy';
import { prefersReducedMotion } from '../lib/motion';

const CONFETTI_MS = 1500;

/**
 * A small paper burst when every word of the read-back matches.
 *
 * This is the completion flash's confetti, sized down to one card: same paper
 * colours, no sound (the mic is open), and nothing at all in reduced motion.
 */
function burst(canvas: HTMLCanvasElement | null): void {
  if (!canvas) return;
  if (prefersReducedMotion()) return;
  const ctx = canvas.getContext('2d');
  if (!ctx) return;

  const styles = getComputedStyle(canvas);
  const colors = [
    '--lamp-gold',
    '--lamp-stamp',
    '--lamp-jade',
    '--lamp-paper-raised',
    '--lamp-paper',
  ]
    .map((name) => styles.getPropertyValue(name).trim())
    .filter(Boolean);
  if (!colors.length) return;

  const box = canvas.getBoundingClientRect();
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  canvas.width = Math.max(1, Math.round(box.width * dpr));
  canvas.height = Math.max(1, Math.round(box.height * dpr));
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

  const pieces = Array.from({ length: 28 }, (_, index) => {
    const side = index % 2 === 0 ? 1 : -1;
    return {
      x: box.width / 2 + side * (10 + Math.random() * 46),
      y: box.height - 10 - Math.random() * 6,
      vx: side * (1.2 + Math.random() * 2.4),
      vy: -(4.5 + Math.random() * 4),
      size: 4 + Math.random() * 4,
      color: colors[index % colors.length],
      rotation: Math.random() * Math.PI,
      spin: (Math.random() - 0.5) * 0.28,
    };
  });

  const start = performance.now();
  const frame = (now: number) => {
    const elapsed = now - start;
    ctx.clearRect(0, 0, box.width, box.height);
    for (const piece of pieces) {
      piece.vy += 0.18;
      piece.vx *= 0.995;
      piece.x += piece.vx;
      piece.y += piece.vy;
      piece.rotation += piece.spin;
      ctx.save();
      ctx.translate(piece.x, piece.y);
      ctx.rotate(piece.rotation);
      ctx.globalAlpha = Math.max(0, 1 - elapsed / CONFETTI_MS);
      ctx.fillStyle = piece.color;
      ctx.fillRect(-piece.size / 2, -piece.size / 4, piece.size, piece.size * 0.55);
      ctx.restore();
    }
    if (elapsed < CONFETTI_MS) {
      requestAnimationFrame(frame);
    } else {
      ctx.clearRect(0, 0, box.width, box.height);
    }
  };
  requestAnimationFrame(frame);
}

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
}) {
  const words = readbackWords(answer);
  const alignment = alignReadback(words, heard, done);
  const hasWords = alignment.matched > 0;
  const canSubmit = Boolean(heard.trim()) && !busy;
  const confettiRef = useRef<HTMLCanvasElement | null>(null);
  const burstRef = useRef(false);

  useEffect(() => {
    if (!alignment.complete) {
      burstRef.current = false;
      return;
    }
    // One burst per read-back. "Say it again" clears the words, which re-arms it.
    if (burstRef.current) return;
    burstRef.current = true;
    burst(confettiRef.current);
  }, [alignment.complete]);

  return (
    <section
      ref={sectionRef}
      className={`sayback${done ? ' is-checked' : ''}`}
      aria-label={copy.readbackAria}
      tabIndex={-1}
    >
      <canvas ref={confettiRef} className="sayback-confetti" aria-hidden="true" />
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
