// @vitest-environment happy-dom
import { useState } from 'react';
import { act } from 'react';
import { createRoot, type Root } from 'react-dom/client';
import { afterEach, beforeEach, describe, expect, it } from 'vitest';
import { Modal } from '../components/Modal';

// React 19 only batches updates inside act() when this flag is set.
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

/**
 * React tracks the last value it wrote on each input, so assigning
 * `input.value` directly looks like "nothing changed". Go through the
 * prototype setter to simulate a real keystroke.
 */
function typeInto(input: HTMLInputElement, text: string) {
  const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value')?.set;
  setter?.call(input, text);
  input.dispatchEvent(new Event('input', { bubbles: true }));
}

/**
 * Mirrors the real call sites: the dialog's `onClose` is an inline arrow,
 * so it is a new function on every parent render — which is exactly what
 * typing causes.
 */
function Harness() {
  const [open, setOpen] = useState(true);
  const [value, setValue] = useState('');
  return (
    <Modal open={open} onClose={() => setOpen(false)} title="New class">
      <input aria-label="Class name" value={value} onChange={(event) => setValue(event.target.value)} />
    </Modal>
  );
}

describe('Modal focus trap', () => {
  it('keeps focus in a dialog field while the parent re-renders on every keystroke', () => {
    act(() => root.render(<Harness />));
    const input = document.querySelector<HTMLInputElement>('input[aria-label="Class name"]');
    expect(input).not.toBeNull();
    if (!input) return;

    act(() => input.focus());
    expect(document.activeElement).toBe(input);

    act(() => typeInto(input, '6'));
    expect(input.value).toBe('6');
    expect(document.activeElement).toBe(input);

    act(() => typeInto(input, '6A'));
    expect(input.value).toBe('6A');
    expect(document.activeElement).toBe(input);

    act(() => typeInto(input, '6A '));
    expect(input.value).toBe('6A ');
    expect(document.activeElement).toBe(input);
  });

  it('still focuses the dialog itself when it opens without an autofocused field', () => {
    act(() => root.render(<Harness />));
    const panel = document.querySelector('[role="dialog"]');
    expect(document.activeElement).toBe(panel);
  });
});
