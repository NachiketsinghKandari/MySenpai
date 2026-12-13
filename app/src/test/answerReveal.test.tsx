// @vitest-environment happy-dom
import { describe, expect, it } from 'vitest';
import { AnswerReveal } from '../components/AnswerReveal';
import { mountReact } from './renderRoot';

describe('AnswerReveal', () => {
  // Presentation only: a static activeWord prop is not playback evidence.
  // Playback completion is proven by the media-source lifecycle in
  // reciteRevealPlayback.test.tsx, never by setting activeWord by hand.
  it('renders the answer card and points without claiming playback', () => {
    mountReact(
      <AnswerReveal
        answer="Plants make food."
        points={['make food']}
        activeWord={-1}
        question="What do plants do?"
      />,
    );

    expect(document.querySelector('.answer-reveal')).not.toBeNull();
    expect(document.querySelectorAll('.answer-reveal-text .is-said')).toHaveLength(0);
    expect(document.querySelector('.answer-reveal-points')?.textContent).toContain(
      'make food',
    );
  });

  it('keeps the card visible when no word clock is available', () => {
    // No points and no word clock: the card stays visible, with nothing said.
    mountReact(<AnswerReveal answer="Plants make food." points={[]} activeWord={-1} />);

    expect(document.querySelector('.answer-reveal')).not.toBeNull();
    expect(document.querySelectorAll('.answer-reveal-text .is-said')).toHaveLength(0);
    expect(document.querySelector('.answer-reveal-points')).toBeNull();
  });
});
