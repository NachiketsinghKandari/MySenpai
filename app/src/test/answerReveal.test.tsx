// @vitest-environment happy-dom
import { act } from 'react';
import { createRoot, type Root } from 'react-dom/client';
import { afterEach, beforeEach, describe, expect, it } from 'vitest';
import { AnswerReveal } from '../components/AnswerReveal';

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

let container: HTMLDivElement;
let root: Root;

beforeEach(() => {
  container = document.createElement('div');
  document.body.appendChild(container);
  root = createRoot(container);
});

afterEach(() => {
  act(() => root.unmount());
  container.remove();
});

describe('AnswerReveal', () => {
  // Presentation only: a static activeWord prop is not playback evidence.
  // Playback completion is proven by the media-source lifecycle in
  // reciteRevealPlayback.test.tsx, never by setting activeWord by hand.
  it('renders the answer card and points without claiming playback', () => {
    act(() =>
      root.render(
        <AnswerReveal
          answer="Plants make food."
          points={['make food']}
          activeWord={-1}
          question="What do plants do?"
        />,
      ),
    );

    expect(document.querySelector('.answer-reveal')).not.toBeNull();
    expect(document.querySelectorAll('.answer-reveal-text .is-said')).toHaveLength(0);
    expect(document.querySelector('.answer-reveal-points')?.textContent).toContain(
      'make food',
    );
  });

  it('keeps the card visible when no word clock is available', () => {
    act(() =>
      root.render(
        <AnswerReveal answer="Plants make food." points={[]} activeWord={-1} />,
      ),
    );

    expect(document.querySelector('.answer-reveal')).not.toBeNull();
    expect(document.querySelectorAll('.answer-reveal-text .is-said')).toHaveLength(0);
  });
});
