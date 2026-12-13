import type { RefObject } from 'react';
import {
  AlertTriangle,
  CircleHelp,
  Mic,
  Send,
  ShieldCheck,
  Sprout,
  Volume2,
  X,
} from 'lucide-react';
import { ConversationTurns, type ConversationTurn } from './ConversationTurns';
import { Link } from '../lib/router';
import { TUTOR_NAME } from '../lib/tutor';
import type { RecitationCopy } from '../lib/recitationCopy';

/**
 * Presentational sections of the live recitation screen, extracted from
 * RecitePage unchanged: all state, refs, and voice logic stay in the page;
 * these components only render what they are handed.
 */

export function ChapterNotReady({
  title,
  message,
  backHomeLabel,
}: {
  title: string;
  message: string;
  backHomeLabel: string;
}) {
  return (
    <section className="page narrow-page centered-empty">
      <span className="empty-illustration" aria-hidden="true">
        <Sprout size={38} />
      </span>
      <h1>{title}</h1>
      <p className="muted">{message}</p>
      <Link to="/" className="button button-primary">
        {backHomeLabel}
      </Link>
    </section>
  );
}

export function ReciteLoading() {
  return (
    <div className="page recite-loading">
      <div className="skeleton skeleton-title" />
      <div className="skeleton skeleton-line" />
      <div className="skeleton skeleton-card" />
    </div>
  );
}

export function VoiceNotice({
  copy,
  notice,
  onRetry,
  onDismiss,
}: {
  copy: RecitationCopy;
  notice: string;
  onRetry: () => void;
  onDismiss: () => void;
}) {
  return (
    <div className="voice-notice" role="alert">
      <AlertTriangle size={17} aria-hidden="true" />
      <span>{notice}</span>
      <button
        type="button"
        className="voice-notice-action"
        onClick={onRetry}
      >
        {copy.notices.trySoundAgain}
      </button>
      <button
        type="button"
        className="voice-notice-close"
        onClick={onDismiss}
        aria-label={copy.notices.dismissVoice}
      >
        <X size={15} />
      </button>
    </div>
  );
}

export function TypedAnswerControls({
  copy,
  notice,
  typedOpen,
  draft,
  micUnsupported,
  onDraftChange,
  onSubmit,
  onRetryVoice,
  onOpenTyping,
  onHideTyping,
}: {
  copy: RecitationCopy;
  notice: string;
  typedOpen: boolean;
  draft: string;
  micUnsupported: boolean;
  onDraftChange: (value: string) => void;
  onSubmit: () => void;
  onRetryVoice: () => void;
  onOpenTyping: () => void;
  onHideTyping: () => void;
}) {
  return (
    <>
      {notice && (
        <div className="inline-notice" role="status">
          <CircleHelp size={17} />
          <span>{notice}</span>
        </div>
      )}

      {typedOpen && (
        <div className="typing-fallback">
          <label htmlFor="recite-typed">{copy.typeInsteadLabel}</label>
          <textarea
            id="recite-typed"
            value={draft}
            onChange={(event) => onDraftChange(event.target.value)}
            placeholder={copy.answerPlaceholder}
            rows={4}
          />
          <div className="typing-actions">
            <span className="soft-note">
              <ShieldCheck size={14} /> {copy.answerMattersNote}
            </span>
            <button type="button" className="button button-primary" onClick={onSubmit}>
              <Send size={16} /> {copy.sendAnswer}
            </button>
          </div>
        </div>
      )}

      <div className="exam-controls recite-controls">
        <button type="button" className="ink-link" onClick={onRetryVoice}>
          <Volume2 size={16} aria-hidden="true" /> {copy.hearAgain}
        </button>
        {!typedOpen ? (
          <button type="button" className="button button-secondary" onClick={onOpenTyping}>
            <Mic size={17} /> {copy.typeInstead}
          </button>
        ) : (
          <button type="button" className="button button-ghost" onClick={onHideTyping}>{copy.hideTyping}</button>
        )}
      </div>
      <p className="auto-listen-note">
        <ShieldCheck size={14} />
        {micUnsupported
          ? copy.micUnsupportedNote
          : copy.autoListenNote(TUTOR_NAME)}
      </p>
    </>
  );
}

export function ReciteConversationLog({
  copy,
  turns,
  studentName,
  bodyRef,
}: {
  copy: RecitationCopy;
  turns: ConversationTurn[];
  studentName: string;
  bodyRef: RefObject<HTMLDivElement | null>;
}) {
  return (
    <section className="recite-conversation" aria-label={copy.conversationLabel}>
      <div className="recite-conversation-head">
        <span className="soft-note">
          {turns.length ? copy.savedToSession : copy.firstQuestionWaiting}
        </span>
      </div>
      <div
        className="recite-conversation-body"
        ref={bodyRef}
        role="log"
        aria-live="polite"
        aria-relevant="additions text"
        aria-label={copy.conversationSoFar}
        tabIndex={0}
      >
        <ConversationTurns
          turns={turns}
          studentName={studentName}
          tutorName={TUTOR_NAME}
          emptyText={copy.conversationEmpty(TUTOR_NAME)}
        />
      </div>
    </section>
  );
}
