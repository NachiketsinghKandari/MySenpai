import { useEffect, useRef } from 'react';

export type InputState = 'opening' | 'ready' | 'typing';

/**
 * Report how the child can answer right now; the tutor pauses its idle coach
 * while this is 'opening' (a microphone prompt is unresolved) or 'typing'.
 * The ref survives a socket reconnect so the new socket learns the state.
 */
export function useInputState(
  send: (message: Record<string, unknown>) => void,
  typedOpen: boolean,
  live: boolean,
) {
  const inputStateRef = useRef<InputState>('ready');
  const typedOpenRef = useRef(typedOpen);

  function sendInputState(state: InputState) {
    inputStateRef.current = state;
    send({ type: 'input', state });
  }

  /**
   * The microphone is now listening. If the child opened the typed panel
   * while the permission prompt was pending, their answer wins: report
   * typing, not ready, or the tutor starts coaching a child who is typing.
   */
  function listenStarted() {
    sendInputState(typedOpenRef.current ? 'typing' : 'ready');
  }

  useEffect(() => {
    typedOpenRef.current = typedOpen;
    if (!live) return;
    if (typedOpen) {
      sendInputState('typing');
    } else if (inputStateRef.current !== 'opening') {
      // Hiding the panel may also start a microphone request. Do not overwrite
      // its pending state with ready before the permission prompt resolves.
      sendInputState('ready');
    }
    // sendInputState only reads the live socket ref; a reconnect re-sends.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [typedOpen, live]);

  return { inputStateRef, sendInputState, listenStarted };
}
