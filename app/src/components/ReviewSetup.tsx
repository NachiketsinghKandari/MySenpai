import { ArrowLeft, Mic } from 'lucide-react';
import { Link } from '../lib/router';
import type { ReviewMinutes } from '../lib/api';

/**
 * Review-mode setup face (SR2 entry): the picker already named the count,
 * so this card only opens the microphone inside the tap that creates the
 * session. A 409 nothing-due swaps the gold for the quiet SR1 notice.
 */
export function ReviewSetup({
  minutes,
  nothingDue,
  startFailed,
  onStart,
}: {
  minutes: ReviewMinutes;
  nothingDue: boolean;
  startFailed: boolean;
  onStart: () => void;
}) {
  return (
    <div className="page recite-setup-page">
      <div className="chapter-mode-row">
        <Link to="/home" className="back-link">
          <ArrowLeft size={17} /> Back to home
        </Link>
      </div>
      <section className="recite-setup-hero">
        <div>
          <p className="eyebrow">Spaced review</p>
          <h1>Due for review</h1>
          <p className="page-lead">
            Senpai picked these from your past answers. Your teacher can see this
            session.
          </p>
        </div>
      </section>

      <section className="recite-start-card">
        {nothingDue ? (
          <div className="recite-review-nothing" role="status">
            <p>Nothing is due right now.</p>
            <p className="muted">
              Senpai will bring the next question back here when it is due.
            </p>
            <Link to="/review" className="ink-link">
              Back to review
            </Link>
          </div>
        ) : (
          <>
            <div>
              <h2>{minutes} minutes of questions that are due.</h2>
              <p className="muted">
                Senpai will ask one question at a time, listen, and help you finish
                the answer. You can talk over her at any point, or type instead.
              </p>
            </div>
            {startFailed && (
              <p className="recite-review-start-error" role="status">
                Could not start. Try again.
              </p>
            )}
            <button type="button" className="button button-primary button-large" onClick={onStart}>
              <Mic size={20} /> Start review
            </button>
            <p className="tiny-print">Your browser may ask for microphone permission.</p>
          </>
        )}
      </section>
    </div>
  );
}
