import { continuationParts, type ContinuationView } from '../lib/recitationWire';

/**
 * L3 partial-feedback sentence strip (display only).
 *
 * Heard-so-far words stay in normal ink, the words the tutor just spoke
 * carry the sayback "current" jade tint, and the remainder stays muted with
 * a dashed underline. No coverage percentage is shown: the wire carries no
 * such number. The strip is not a live region — the tutor line and the
 * conversation log already announce speech, so this stays readable on
 * demand without a second announcement competing with them.
 */
export function PartialStrip({ continuation }: { continuation: ContinuationView | null }) {
  if (!continuation || continuation.tokens.length === 0) return null;
  const parts = continuationParts(continuation);
  const sentence = continuation.tokens.join(' ');
  const next = parts.justSpoken.join(' ');
  const status = next
    ? `You have ${continuation.heardUpTo} of ${continuation.tokens.length} words. Next: "${next}".`
    : `You have ${continuation.heardUpTo} of ${continuation.tokens.length} words.`;
  return (
    <section className="partial-strip">
      <p className="partial-strip-text" aria-label={sentence}>
        {continuation.tokens.map((word, index) => {
          const zone =
            index < continuation.heardUpTo
              ? 'is-heard'
              : index < continuation.spanEnd
                ? 'is-just-spoken'
                : 'is-remainder';
          return (
            // Tokens are static for the life of this strip, so the index is
            // the stable key even when a word repeats.
            <span key={index} className={`partial-word ${zone}`}>
              {word}
              {index < continuation.tokens.length - 1 ? ' ' : ''}
            </span>
          );
        })}
      </p>
      <p className="partial-strip-status">{status}</p>
    </section>
  );
}
