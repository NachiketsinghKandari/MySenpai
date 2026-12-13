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
        buttonRef={createRef<HTMLButtonElement>()}
        onPress={() => undefined}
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
        buttonRef={createRef<HTMLButtonElement>()}
        onPress={() => undefined}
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
        buttonRef={createRef<HTMLButtonElement>()}
        onPress={() => undefined}
      />,
    );
    const button = dockButton();
    expect(button.querySelector('.mic-eq')).toBeNull();
    expect(button.querySelector('.mic-state-label')).toBeNull();
  });
});

describe('ReciteTopbar brick pause/play (D26)', () => {
  const base = {
    chapterTitle: 'Nutrition in Plants',
    chapterMeta: 'Class 7 · Science',
    language: 'English',
    muted: false,
    copy,
    onToggleSound: () => undefined,
    onEnd: () => undefined,
  };

  it('unpaused reads Pause session and fires the toggle', () => {
    const onTogglePause = vi.fn();
    mountReact(<ReciteTopbar {...base} paused={false} onTogglePause={onTogglePause} />);
    const button = document.querySelector<HTMLButtonElement>('.recite-pause-toggle')!;
    expect(button.getAttribute('aria-label')).toBe(copy.pauseSession);
    expect(button.getAttribute('aria-pressed')).toBe('false');
    button.click();
    expect(onTogglePause).toHaveBeenCalledTimes(1);
  });

  it('paused reads Resume session', () => {
    mountReact(<ReciteTopbar {...base} paused onTogglePause={() => undefined} />);
    const button = document.querySelector<HTMLButtonElement>('.recite-pause-toggle')!;
    expect(button.getAttribute('aria-label')).toBe(copy.resumeSession);
    expect(button.getAttribute('aria-pressed')).toBe('true');
  });
});

describe('RecitePausedPanel', () => {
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
