import { describe, expect, it } from 'vitest';
import { createPausedAudioGate } from '../lib/pausedAudioGate';

describe('paused audio gate', () => {
  it('drops every turn until armed', () => {
    const gate = createPausedAudioGate();
    expect(gate.admitTurn()).toBe(false);
    expect(gate.turnAdmitted()).toBe(false);
  });

  it('admits only the first turn after arming, whole', () => {
    const gate = createPausedAudioGate();
    gate.armNextTurn();
    expect(gate.admitTurn()).toBe(true);
    // Same turn keeps admission across chunks.
    expect(gate.admitTurn()).toBe(true);
    expect(gate.turnAdmitted()).toBe(true);
    gate.endTurn();
    // The arming is spent: the next turn is dropped again.
    expect(gate.admitTurn()).toBe(false);
    expect(gate.turnAdmitted()).toBe(false);
  });

  it('a dropped turn stays dropped until the next arm', () => {
    const gate = createPausedAudioGate();
    expect(gate.admitTurn()).toBe(false);
    gate.armNextTurn();
    // Arming mid-turn must not retro-admit the open turn.
    expect(gate.admitTurn()).toBe(false);
    gate.endTurn();
    expect(gate.admitTurn()).toBe(true);
  });

  it('reset forgets the arming', () => {
    const gate = createPausedAudioGate();
    gate.armNextTurn();
    gate.reset();
    expect(gate.admitTurn()).toBe(false);
  });
});
