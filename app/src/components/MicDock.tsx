import { Loader2, Mic, Pause, Play } from 'lucide-react';
import type { RefObject } from 'react';
import type { RecitationCopy } from '../lib/recitationCopy';

/**
 * The mic dock (D6, amended D26/D27): a rounded-square control at rest, and a
 * compact status pill while listening or while Senpai speaks — animated
 * bars plus a label, so the state reads at a glance instead of one large
 * square. Beside it sits the brick pause/play square, in the spot the old
 * full-size listening square occupied (D27). Playfulness comes from
 * motion, never hue: a 2px press, three checking dots, equaliser bars.
 * Off and error stay tappable so the mic is always its own retry path
 * (D22); checking and disabled are inert while the typed answer stays
 * below.
 */
export type MicDockState = 'idle' | 'listening' | 'checking' | 'off' | 'error' | 'disabled';

export type MicDockMicStatus = 'idle' | 'requesting' | 'listening' | 'denied' | 'unsupported';
export type MicDockVoiceStatus =
  | 'connecting'
  | 'ready'
  | 'speaking'
  | 'listening'
  | 'thinking'
  | 'error';

export interface MicDockProps {
  copy: RecitationCopy;
  micStatus: MicDockMicStatus;
  voiceStatus: MicDockVoiceStatus;
  isSpeaking: boolean;
  liveTranscript: string;
  /** A reveal or read-back is mounted: the dock stays, the status copy hides. */
  revealActive: boolean;
  paused: boolean;
  buttonRef: RefObject<HTMLButtonElement | null>;
  onPress: () => void;
  onTogglePause: () => void;
}

/**
 * One state wins: grading first, then mic off, then a dead socket, then waiting.
 * Requesting keeps the idle glyph and stays tappable: the no-prompt notice
 * tells the child to tap again, and the single-flight request makes it safe.
 */
function deriveMicState(micStatus: MicDockMicStatus, voiceStatus: MicDockVoiceStatus): MicDockState {
  if (voiceStatus === 'thinking') return 'checking';
  if (micStatus === 'denied' || micStatus === 'unsupported') return 'off';
  if (voiceStatus === 'error') return 'error';
  if (voiceStatus === 'connecting') return 'disabled';
  if (micStatus === 'listening') return 'listening';
  return 'idle';
}

function micAriaLabel(
  copy: RecitationCopy,
  state: MicDockState,
  isSpeaking: boolean,
): string {
  if (isSpeaking) return copy.interruptAndSpeakAria;
  if (state === 'checking') return copy.statusChecking;
  if (state === 'listening') return copy.statusListening;
  return copy.startSpeakingAria;
}

function statusTitle(
  copy: RecitationCopy,
  micStatus: MicDockMicStatus,
  voiceStatus: MicDockVoiceStatus,
  isSpeaking: boolean,
): string {
  if (micStatus === 'requesting') return copy.openingMic;
  if (micStatus === 'listening') return copy.statusListening;
  if (voiceStatus === 'thinking') return `${copy.statusChecking}…`;
  if (isSpeaking) return copy.statusSpeaking;
  return copy.tapToAnswer;
}

function MicEq() {
  return (
    <span className="mic-eq" aria-hidden="true">
      <i />
      <i />
      <i />
    </span>
  );
}

function MicGlyph({ state, isSpeaking }: { state: MicDockState; isSpeaking: boolean }) {
  if (state === 'listening') return <MicEq />;
  if (isSpeaking && state === 'idle') return <MicEq />;
  if (state === 'checking') {
    return (
      <span className="mic-dots" aria-hidden="true">
        <i />
        <i />
        <i />
      </span>
    );
  }
  return (
    <>
      <Mic size={34} aria-hidden="true" />
      {state === 'off' && (
        <svg className="mic-slash" viewBox="0 0 88 88" aria-hidden="true" focusable="false">
          <line x1="20" y1="68" x2="68" y2="20" />
        </svg>
      )}
    </>
  );
}

export function MicDock({
  copy,
  micStatus,
  voiceStatus,
  isSpeaking,
  liveTranscript,
  revealActive,
  paused,
  buttonRef,
  onPress,
  onTogglePause,
}: MicDockProps) {
  const state = deriveMicState(micStatus, voiceStatus);
  const speaking = isSpeaking && state === 'idle';
  return (
    <div className="recite-voice-zone">
      <div className="recite-dock-main">
        <button
        ref={buttonRef}
        type="button"
        className={`mic-orb is-${state}${speaking ? ' is-speaking' : ''}`}
        data-state={state}
        onClick={onPress}
        tabIndex={revealActive ? -1 : 0}
        disabled={state === 'checking' || state === 'disabled'}
        aria-pressed={state === 'listening' ? true : undefined}
        aria-label={micAriaLabel(copy, state, isSpeaking)}
      >
        <MicGlyph state={state} isSpeaking={isSpeaking} />
        {state === 'listening' && <span className="mic-state-label">{copy.statusListening}</span>}
        {speaking && <span className="mic-state-label">{copy.statusSpeaking}</span>}
        </button>
        <button
          type="button"
          className="recite-dock-pause"
          aria-pressed={paused}
          aria-label={paused ? copy.resumeSession : copy.pauseSession}
          onClick={onTogglePause}
        >
          {paused ? (
            <Play size={22} aria-hidden="true" />
          ) : (
            <Pause size={22} aria-hidden="true" />
          )}
        </button>
      </div>
      {!revealActive && (
        <div className="voice-copy">
          <strong>{statusTitle(copy, micStatus, voiceStatus, isSpeaking)}</strong>
          <p>{micStatus === 'listening' ? copy.pauseWhenDone : copy.typeBelowHint}</p>
          {liveTranscript && (
            <div className="live-transcript" aria-live="polite">
              <span className="live-dot" />
              {liveTranscript}
            </div>
          )}
          {voiceStatus === 'thinking' && (
            <span className="recite-thinking">
              <Loader2 size={15} className="spin" /> {copy.thinkingWithYou}
            </span>
          )}
        </div>
      )}
    </div>
  );
}
