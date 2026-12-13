// @vitest-environment happy-dom
import { describe, expect, it } from 'vitest';

import { mountReact } from './renderRoot';
import { useInputState, type InputState } from '../lib/useInputState';

type Api = {
  state: () => InputState;
  sendInputState: (state: InputState) => void;
};

let api: Api;

function Probe({
  send,
  typedOpen,
  live,
}: {
  send: (message: Record<string, unknown>) => void;
  typedOpen: boolean;
  live: boolean;
}) {
  const { inputStateRef, sendInputState } = useInputState(send, typedOpen, live);
  api = {
    state: () => inputStateRef.current,
    sendInputState,
  };
  return null;
}

function mount(
  sent: Array<Record<string, unknown>>,
  typedOpen: boolean,
  live = true,
) {
  mountReact(
    <Probe send={(message) => sent.push(message)} typedOpen={typedOpen} live={live} />,
  );
}

describe('useInputState', () => {
  it('reports typing while the typed panel is open, ready once it closes', () => {
    const sent: Array<Record<string, unknown>> = [];
    mount(sent, true);
    expect(sent.at(-1)).toEqual({ type: 'input', state: 'typing' });

    mount(sent, false);
    expect(sent.at(-1)).toEqual({ type: 'input', state: 'ready' });
  });

  it('stays silent before the lesson is live', () => {
    const sent: Array<Record<string, unknown>> = [];
    mount(sent, true, false);
    expect(sent).toEqual([]);
  });

  it('keeps a pending mic prompt from being overwritten by ready', () => {
    const sent: Array<Record<string, unknown>> = [];
    mount(sent, true);
    api.sendInputState('opening');

    // Hiding the panel may itself have started a microphone request; the
    // permission prompt is still unresolved, so ready would be a lie.
    mount(sent, false);
    expect(api.state()).toBe('opening');
    expect(sent.at(-1)).toEqual({ type: 'input', state: 'opening' });
  });
});
