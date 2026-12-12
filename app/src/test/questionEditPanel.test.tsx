// @vitest-environment happy-dom
import { act } from 'react';
import { createRoot, type Root } from 'react-dom/client';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { QuestionEditPanel } from '../components/QuestionEditPanel';
import type { ApiEditProposal, ApiTeacherChapterQuestion } from '../lib/api';

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

interface FakeResult {
  isFinal: boolean;
  0: { transcript: string; confidence: number };
  length: number;
}

interface FakeRecognizer {
  lang: string;
  continuous: boolean;
  interimResults: boolean;
  maxAlternatives: number;
  onstart: (() => void) | null;
  onend: (() => void) | null;
  onerror: ((event: { error: string }) => void) | null;
  onresult:
    | ((event: { resultIndex: number; results: FakeResult[] }) => void)
    | null;
  start: () => void;
  stop: () => void;
  abort: () => void;
}

const h = vi.hoisted(() => ({
  propose: vi.fn(),
  apply: vi.fn(),
  supported: true,
  recognizers: [] as FakeRecognizer[],
}));

vi.mock('../lib/api', () => ({
  proposeEditByInstructionRequest: h.propose,
  applyEditByInstructionRequest: h.apply,
}));

vi.mock('../lib/speech', () => ({
  isSpeechSupported: () => h.supported,
  createRecognizer: () => {
    const recognizer: FakeRecognizer = {
      lang: 'en-IN',
      continuous: false,
      interimResults: true,
      maxAlternatives: 1,
      onstart: null,
      onend: null,
      onerror: null,
      onresult: null,
      start() {
        this.onstart?.();
      },
      stop() {
        this.onend?.();
      },
      abort() {},
    };
    h.recognizers.push(recognizer);
    return recognizer;
  },
}));

const QUESTION: ApiTeacherChapterQuestion = {
  id: 'q-1',
  number: 1,
  kind: 'recall',
  prompt: 'What is a control?',
  answer: 'A control does not change. It stays the same.',
  key_points: ['does not change', 'stays the same'],
  comparison: null,
};

const UPDATED: ApiTeacherChapterQuestion = {
  ...QUESTION,
  answer: 'A control does not change.',
};

const SUPPORTED: ApiEditProposal = {
  proposal: {
    prompt: QUESTION.prompt,
    answer: 'A control does not change.',
    key_points: QUESTION.key_points,
    comparison: null,
  },
  override_required: false,
  unsupported_sentences: [],
  base_fingerprint: 'f'.repeat(64),
  would_clear_traps: false,
};

const OVERRIDE: ApiEditProposal = {
  proposal: {
    ...SUPPORTED.proposal,
    answer: 'A control does not change. Brand new sentence.',
  },
  override_required: true,
  unsupported_sentences: ['Brand new sentence.'],
  base_fingerprint: 'e'.repeat(64),
  would_clear_traps: false,
};

let container: HTMLDivElement;
let root: Root;
let onApplied: ReturnType<typeof vi.fn>;

beforeEach(() => {
  h.propose.mockReset();
  h.apply.mockReset();
  h.supported = true;
  h.recognizers.length = 0;
  onApplied = vi.fn();
  container = document.createElement('div');
  document.body.appendChild(container);
  root = createRoot(container);
});

afterEach(() => {
  act(() => root.unmount());
  container.remove();
});

async function flushAsync() {
  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 0));
  });
  await act(async () => {
    await Promise.resolve();
  });
}

function renderPanel(overrides: Partial<Parameters<typeof QuestionEditPanel>[0]> = {}) {
  act(() =>
    root.render(
      <QuestionEditPanel
        chapterId="chp-1"
        question={QUESTION}
        chapterLanguage="en"
        draftDirty={false}
        disabled={false}
        onApplied={onApplied}
        {...overrides}
      />,
    ),
  );
}

function buttonByText(text: string): HTMLButtonElement | undefined {
  return [...document.querySelectorAll('button')].find((button) =>
    button.textContent?.includes(text),
  ) as HTMLButtonElement | undefined;
}

function instructionBox(): HTMLTextAreaElement {
  return document.querySelector(
    'textarea[aria-label="Instruction"]',
  ) as HTMLTextAreaElement;
}

function typeInstruction(value: string) {
  const textarea = instructionBox();
  const setter = Object.getOwnPropertyDescriptor(
    HTMLTextAreaElement.prototype,
    'value',
  )?.set;
  act(() => {
    setter?.call(textarea, value);
    textarea.dispatchEvent(new Event('input', { bubbles: true }));
  });
}

async function proposeWith(instruction: string) {
  typeInstruction(instruction);
  const suggest = buttonByText('Suggest an edit');
  expect(suggest, 'suggest button').toBeTruthy();
  expect(suggest?.disabled).toBe(false);
  act(() => suggest?.click());
  await flushAsync();
}

function emitResult(transcript: string, isFinal: boolean) {
  const recognizer = h.recognizers[h.recognizers.length - 1];
  const result: FakeResult = {
    isFinal,
    0: { transcript, confidence: 1 },
    length: 1,
  };
  act(() => {
    recognizer.onresult?.({ resultIndex: 0, results: [result] });
  });
}

describe('QuestionEditPanel', () => {
  it('typing an instruction enables Suggest and proposes with the instruction only', async () => {
    h.propose.mockResolvedValue(SUPPORTED);
    renderPanel();

    const suggest = buttonByText('Suggest an edit');
    expect(suggest?.disabled).toBe(true);

    await proposeWith('Make it shorter.');

    expect(h.propose).toHaveBeenCalledTimes(1);
    expect(h.propose).toHaveBeenCalledWith('chp-1', 'q-1', {
      instruction: 'Make it shorter.',
    });
  });

  it('a supported proposal shows Current and Suggested, then applies as text', async () => {
    h.propose.mockResolvedValue(SUPPORTED);
    h.apply.mockResolvedValue(UPDATED);
    renderPanel();

    await proposeWith('Make it shorter.');

    expect(document.body.textContent).toContain('Suggested change');
    expect(document.body.textContent).toContain('Current');
    expect(document.body.textContent).toContain('Suggested');
    expect(document.body.textContent).toContain('A control does not change.');
    expect(document.querySelector('input[type="checkbox"]')).toBeNull();

    const apply = buttonByText('Apply suggestion');
    expect(apply, 'apply button').toBeTruthy();
    act(() => apply?.click());
    await flushAsync();

    expect(h.apply).toHaveBeenCalledWith('chp-1', 'q-1', {
      proposal: SUPPORTED.proposal,
      instruction: 'Make it shorter.',
      input_kind: 'text',
      answer_override: false,
      base_fingerprint: 'f'.repeat(64),
    });
    expect(onApplied).toHaveBeenCalledWith(UPDATED);
    expect(document.body.textContent).toContain('Suggestion applied.');
    expect(instructionBox().value).toBe('');
  });

  it('an override proposal needs the checkbox before Apply sends true', async () => {
    h.propose.mockResolvedValue(OVERRIDE);
    h.apply.mockResolvedValue(UPDATED);
    renderPanel();

    await proposeWith('Add a closing line.');

    expect(document.body.textContent).toContain(
      'This suggestion adds new wording that is not in the saved answer.',
    );
    expect(document.body.textContent).toContain('Brand new sentence.');
    const apply = buttonByText('Apply suggestion');
    expect(apply?.disabled).toBe(true);

    const checkbox = document.querySelector(
      'input[type="checkbox"]',
    ) as HTMLInputElement;
    expect(checkbox).toBeTruthy();
    act(() => checkbox.click());
    expect(buttonByText('Apply suggestion')?.disabled).toBe(false);

    act(() => buttonByText('Apply suggestion')?.click());
    await flushAsync();

    expect(h.apply).toHaveBeenCalledWith(
      'chp-1',
      'q-1',
      expect.objectContaining({
        answer_override: true,
        base_fingerprint: 'e'.repeat(64),
      }),
    );
  });

  it('dictation fills the instruction and applies as dictated', async () => {
    h.propose.mockResolvedValue(SUPPORTED);
    h.apply.mockResolvedValue(UPDATED);
    renderPanel();

    const mic = document.querySelector(
      'button[aria-label="Dictate the instruction"]',
    ) as HTMLButtonElement;
    expect(mic, 'mic button').toBeTruthy();
    act(() => mic.click());
    expect(document.body.textContent).toContain('Listening. Tap the mic to stop.');

    emitResult('Make it', false);
    expect(instructionBox().value).toBe('Make it');
    emitResult('Make it shorter.', true);
    expect(instructionBox().value).toBe('Make it shorter.');

    act(() => buttonByText('Suggest an edit')?.click());
    await flushAsync();
    expect(h.propose).toHaveBeenCalledWith('chp-1', 'q-1', {
      instruction: 'Make it shorter.',
    });

    act(() => buttonByText('Apply suggestion')?.click());
    await flushAsync();
    expect(h.apply).toHaveBeenCalledWith(
      'chp-1',
      'q-1',
      expect.objectContaining({ input_kind: 'dictated' }),
    );
  });

  it('a manual keystroke after dictation applies as text', async () => {
    h.propose.mockResolvedValue(SUPPORTED);
    h.apply.mockResolvedValue(UPDATED);
    renderPanel();

    const mic = document.querySelector(
      'button[aria-label="Dictate the instruction"]',
    ) as HTMLButtonElement;
    act(() => mic.click());
    emitResult('Make it shorter.', true);
    typeInstruction('Make it shorter please.');

    act(() => buttonByText('Suggest an edit')?.click());
    await flushAsync();
    act(() => buttonByText('Apply suggestion')?.click());
    await flushAsync();

    expect(h.apply).toHaveBeenCalledWith(
      'chp-1',
      'q-1',
      expect.objectContaining({
        input_kind: 'text',
        instruction: 'Make it shorter please.',
      }),
    );
  });

  it('hides the mic when speech recognition is unsupported', () => {
    h.supported = false;
    renderPanel();

    expect(
      document.querySelector('button[aria-label="Dictate the instruction"]'),
    ).toBeNull();
  });

  it('Discard clears the proposal but keeps the instruction', async () => {
    h.propose.mockResolvedValue(SUPPORTED);
    renderPanel();

    await proposeWith('Make it shorter.');
    expect(document.body.textContent).toContain('Suggested change');

    act(() => buttonByText('Discard suggestion')?.click());
    await flushAsync();

    expect(document.body.textContent).not.toContain('Suggested change');
    expect(instructionBox().value).toBe('Make it shorter.');
  });

  it('a propose failure shows the server detail and keeps the instruction', async () => {
    h.propose.mockRejectedValue(new Error('The suggestion service is down.'));
    renderPanel();

    await proposeWith('Make it shorter.');

    const alert = document.querySelector('[role="alert"]');
    expect(alert?.textContent).toContain('The suggestion service is down.');
    expect(instructionBox().value).toBe('Make it shorter.');
  });

  it('a dirty draft blocks suggestions with the saved-question note', () => {
    renderPanel({ draftDirty: true });

    expect(document.body.textContent).toContain(
      'Save your changes to this question first. Suggestions use the saved question.',
    );
    expect(buttonByText('Suggest an edit')?.disabled).toBe(true);
    expect(instructionBox().disabled).toBe(true);
    const mic = document.querySelector(
      'button[aria-label="Dictate the instruction"]',
    ) as HTMLButtonElement;
    expect(mic.disabled).toBe(true);
  });
});
