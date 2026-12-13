/**
 * Admission gate for assistant audio while the session is paused.
 *
 * Pause drops every server turn. The one exception is the reply to the
 * still-there check-in: when the client sends that frame it arms the
 * gate, and the NEXT assistant turn (and only that turn) may play. The
 * turn is opened by the first audio entry point that asks, stays open
 * until the turn ends, and everything after it is dropped again — so a
 * coach line or next-question prompt the server starts during the pause
 * can never slip through on the nudge's coat-tails.
 */
export interface PausedAudioGate {
  /** Arm admission for the next assistant turn (still-there was sent). */
  armNextTurn(): void;
  /** Ask admission for the current turn, opening it on first ask. */
  admitTurn(): boolean;
  /** Whether the currently open turn was admitted. */
  turnAdmitted(): boolean;
  /** Close the current turn (assistant.end or window expiry). */
  endTurn(): void;
  /** Forget everything (pause pressed or resumed). */
  reset(): void;
}

export function createPausedAudioGate(): PausedAudioGate {
  let armed = false;
  let open = false;
  let admitted = false;
  return {
    armNextTurn() {
      armed = true;
    },
    admitTurn() {
      if (!open) {
        open = true;
        admitted = armed;
        armed = false;
      }
      return admitted;
    },
    turnAdmitted() {
      return open && admitted;
    },
    endTurn() {
      open = false;
      admitted = false;
    },
    reset() {
      armed = false;
      open = false;
      admitted = false;
    },
  };
}
