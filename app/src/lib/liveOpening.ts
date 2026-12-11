// The live lesson opens in one order: the server waits for a `ready` frame and
// speaks the first question; the audio-ended paths then open the mic.

const PLAYABLE_TIMEOUT_MS = 1500;

/**
 * A suspended playback context swallows the opening words, but resume() can
 * hang forever. Wait briefly and move on: the server must not sit on its
 * watchdog while the lesson looks silent.
 */
export async function waitForPlayable(context: AudioContext): Promise<void> {
  await Promise.race([
    context.resume().catch(() => undefined),
    new Promise((resolve) => window.setTimeout(resolve, PLAYABLE_TIMEOUT_MS)),
  ]);
}
