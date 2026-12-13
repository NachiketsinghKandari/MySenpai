// @vitest-environment happy-dom
import { createRef } from 'react';
import { describe, expect, it, vi } from 'vitest';
import { MicDock } from '../components/MicDock';
import { RecitePausedPanel } from '../components/RecitePausedPanel';
import { ReciteTopbar } from '../components/ReciteTopbar';
import { recitationCopy } from '../lib/recitationCopy';
import { mountReact } from './renderRoot';

const copy = recitationCopy('en');

function dockButton(): HTMLButtonElement {
  return document.querySelector<HTMLButtonElement>('.mic-orb')!;
}

describe('MicDock status pill (D26)', () => {
  it('listening shows equaliser bars and the Listening label in the pill', () => {
    mountReact(
      <MicDock
        copy={copy}
        micStatus="listening"
        voiceStatus="listening"
        isSpeaking={false}
        liveTranscript=""
        revealActive={false}
        paused={false}
        buttonRef={createRef<HTMLButtonElement>()}
        onPress={() => undefined}
        onTogglePause={() => undefined}
      />,
    );
    const button = dockButton();
    expect(button.dataset.state).toBe('listening');
    expect(button.classList.contains('is-listening')).toBe(true);
    expect(button.querySelector('.mic-eq')).not.toBeNull();
    expect(button.querySelector('.mic-stop')).toBeNull();
    expect(button.textContent).toContain('Listening');
  });

  it('tutor speaking shows equaliser bars and the Speaking label', () => {
    mountReact(
      <MicDock
        copy={copy}
        micStatus="idle"
        voiceStatus="speaking"
        isSpeaking
        liveTranscript=""
        revealActive={false}
        paused={false}
        buttonRef={createRef<HTMLButtonElement>()}
        onPress={() => undefined}
        onTogglePause={() => undefined}
      />,
    );
    const button = dockButton();
    expect(button.classList.contains('is-speaking')).toBe(true);
    expect(button.querySelector('.mic-eq')).not.toBeNull();
    expect(button.textContent).toContain('Speaking');
  });

  it('idle keeps the plain mic glyph with no pill label', () => {
    mountReact(
      <MicDock
        copy={copy}
        micStatus="idle"
        voiceStatus="ready"
        isSpeaking={false}
        liveTranscript=""
        revealActive={false}
        paused={false}
        buttonRef={createRef<HTMLButtonElement>()}
        onPress={() => undefined}
        onTogglePause={() => undefined}
      />,
    );
    const button = dockButton();
    expect(button.querySelector('.mic-eq')).toBeNull();
    expect(button.querySelector('.mic-state-label')).toBeNull();
  });
});

describe('Dock pause/play in the old brick square spot (D27)', () => {
  it('the brick dock button reads Pause session and fires the toggle', () => {
    const onTogglePause = vi.fn();
    mountReact(
      <MicDock
        copy={copy}
        micStatus="idle"
        voiceStatus="ready"
        isSpeaking={false}
        liveTranscript=""
        revealActive={false}
        paused={false}
        buttonRef={createRef<HTMLButtonElement>()}
        onPress={() => undefined}
        onTogglePause={onTogglePause}
      />,
    );
    const button = document.querySelector<HTMLButtonElement>('.recite-dock-pause')!;
    expect(button.getAttribute('aria-label')).toBe(copy.pauseSession);
    button.click();
    expect(onTogglePause).toHaveBeenCalledTimes(1);
  });

  it('paused reads Resume session', () => {
    mountReact(
      <MicDock
        copy={copy}
        micStatus="idle"
        voiceStatus="ready"
        isSpeaking={false}
        liveTranscript=""
        revealActive={false}
        paused
        buttonRef={createRef<HTMLButtonElement>()}
        onPress={() => undefined}
        onTogglePause={() => undefined}
      />,
    );
    const button = document.querySelector<HTMLButtonElement>('.recite-dock-pause')!;
    expect(button.getAttribute('aria-label')).toBe(copy.resumeSession);
    expect(button.getAttribute('aria-pressed')).toBe('true');
  });
});

describe('ReciteTopbar red End session (D27)', () => {
  it('carries no pause toggle; End is the red button and fires onEnd', () => {
    const onEnd = vi.fn();
    mountReact(
      <ReciteTopbar
        chapterTitle="Nutrition in Plants"
        chapterMeta="Class 7 · Science"
        language="English"
        muted={false}
        copy={copy}
        onToggleSound={() => undefined}
        onEnd={onEnd}
      />,
    );
    expect(document.querySelector('.recite-pause-toggle')).toBeNull();
    expect(document.querySelector('.recite-dock-pause')).toBeNull();
    const end = document.querySelector<HTMLButtonElement>('.recite-end-toggle')!;
    expect(end.textContent).toContain(copy.endSession);
    end.click();
    expect(onEnd).toHaveBeenCalledTimes(1);
    // The arrow is a button on the same leave-sheet path, never a bare
    // navigation that abandons the session unended.
    const arrow = document.querySelector<HTMLButtonElement>('button.recite-home-link')!;
    expect(arrow.getAttribute('aria-label')).toBe(copy.endSession);
    arrow.click();
    expect(onEnd).toHaveBeenCalledTimes(2);
  });
});

describe('RecitePausedPanel', () => {
  it('the dock-slot square is a real resume button, not a span', () => {
    const onResume = vi.fn();
    mountReact(<RecitePausedPanel copy={copy} onResume={onResume} onEnd={() => undefined} />);
    const square = document.querySelector<HTMLButtonElement>('button.recite-paused-icon')!;
    expect(square.getAttribute('aria-label')).toBe(copy.resumeSession);
    square.click();
    expect(onResume).toHaveBeenCalledTimes(1);
  });

  it('renders the held copy and fires resume', () => {
    const onResume = vi.fn();
    mountReact(<RecitePausedPanel copy={copy} onResume={onResume} onEnd={() => undefined} />);
    expect(document.body.textContent).toContain(copy.sessionPausedTitle);
    expect(document.body.textContent).toContain(copy.sessionPausedBody);
    const resume = [...document.querySelectorAll('button')].find((b) =>
      b.textContent.includes(copy.resumeSession),
    )!;
    resume.click();
    expect(onResume).toHaveBeenCalledTimes(1);
  });
});
