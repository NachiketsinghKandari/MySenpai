// @vitest-environment happy-dom
import { act } from 'react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

const signIn = vi.hoisted(() => vi.fn());
const signUp = vi.hoisted(() => vi.fn());

vi.mock('../lib/auth', () => ({
  useAuth: () => ({
    user: null,
    loading: false,
    error: '',
    signIn,
    signUp,
    updatePrimaryLanguage: vi.fn(),
    signOut: vi.fn(),
    refresh: vi.fn(),
  }),
}));

import { AuthStoryPanel } from '../components/AuthStoryPanel';
import { LoginPage } from '../pages/LoginPage';
import { SignupPage } from '../pages/SignupPage';
import { flushAsync, mountReact } from './renderRoot';

/**
 * React tracks the last value it wrote on each input, so assigning
 * `input.value` directly looks like "nothing changed". Go through the
 * prototype setter to simulate a real keystroke (see modal-focus.test).
 */
function typeInto(input: HTMLInputElement, text: string) {
  const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value')?.set;
  setter?.call(input, text);
  input.dispatchEvent(new Event('input', { bubbles: true }));
}

function emailInput(): HTMLInputElement {
  const input = document.querySelector<HTMLInputElement>('input[type="email"]');
  if (!input) throw new Error('email input not found');
  return input;
}

function passwordInput(): HTMLInputElement {
  const input = document.querySelector<HTMLInputElement>('input[type="password"]');
  if (!input) throw new Error('password input not found');
  return input;
}

function submitButton(label: string): HTMLButtonElement {
  const button = [...document.querySelectorAll<HTMLButtonElement>('button')].find((b) =>
    b.textContent?.trim().startsWith(label),
  );
  if (!button) throw new Error(`button "${label}" not found`);
  return button;
}

async function submitForm() {
  const form = document.querySelector('form');
  if (!form) throw new Error('form not found');
  act(() => {
    form.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }));
  });
  await flushAsync();
}

beforeEach(() => {
  vi.clearAllMocks();
  window.scrollTo = vi.fn();
});

describe('LoginPage (A1/X-01)', () => {
  it('starts with empty fields, no demo rows and no install prompt', async () => {
    mountReact(<LoginPage />);
    await flushAsync();

    expect(emailInput().value).toBe('');
    expect(passwordInput().value).toBe('');
    const text = document.body.textContent ?? '';
    expect(text).not.toMatch(/demo account/i);
    expect(text).not.toContain('Aryan');
    expect(text).not.toContain('Meera');
    expect(text).not.toContain('Student view');
    // The privacy footnote is the last line on the page (A1 step 7).
    expect(text.trim().endsWith('Your teacher can read your answers.')).toBe(true);
  });

  it('focuses the email field on load', async () => {
    mountReact(<LoginPage />);
    await flushAsync();
    expect(document.activeElement).toBe(emailInput());
  });

  it('keeps Sign in quiet-disabled with a reason until both fields have text', async () => {
    mountReact(<LoginPage />);
    await flushAsync();

    const button = submitButton('Sign in');
    expect(button.disabled).toBe(true);
    expect(document.body.textContent).toContain('Enter both fields to sign in.');

    act(() => typeInto(emailInput(), '  aryan@school.edu.in '));
    expect(button.disabled).toBe(true);

    act(() => typeInto(passwordInput(), 'chapter123'));
    expect(button.disabled).toBe(false);
    expect(document.body.textContent).not.toContain('Enter both fields to sign in.');
  });

  it('enables Sign in when a password manager fills the fields with change only, no input event', async () => {
    mountReact(<LoginPage />);
    await flushAsync();

    const button = submitButton('Sign in');
    expect(button.disabled).toBe(true);

    // Autofill simulation: native setter + a `change` event, deliberately
    // no `input` event (what some browsers/managers emit on saved-password fill).
    const fill = (input: HTMLInputElement, text: string) => {
      const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value')?.set;
      setter?.call(input, text);
      input.dispatchEvent(new Event('change', { bubbles: true }));
    };
    act(() => fill(emailInput(), 'aryan@school.edu.in'));
    expect(button.disabled).toBe(true);
    act(() => fill(passwordInput(), 'chapter123'));
    expect(button.disabled).toBe(false);
  });

  it('signs in with the typed email (trimmed) and password', async () => {
    signIn.mockResolvedValue(undefined);
    mountReact(<LoginPage />);
    await flushAsync();

    act(() => typeInto(emailInput(), '  aryan@school.edu.in '));
    act(() => typeInto(passwordInput(), 'chapter123'));
    await submitForm();

    expect(signIn).toHaveBeenCalledWith('aryan@school.edu.in', 'chapter123');
  });

  it('shows the server mismatch copy in an ink error notice and re-enables the form', async () => {
    signIn.mockRejectedValue(new Error('That email and password do not match.'));
    mountReact(<LoginPage />);
    await flushAsync();

    act(() => typeInto(emailInput(), 'aryan@school.edu.in'));
    act(() => typeInto(passwordInput(), 'wrong-password'));
    await submitForm();

    const notice = document.querySelector('p.ink-auth-error');
    expect(notice).not.toBeNull();
    expect(notice?.textContent).toBe('That email and password do not match.');
    expect(notice?.getAttribute('role')).toBe('alert');
    expect(document.querySelector('p.form-error')).toBeNull();
    expect(submitButton('Sign in').disabled).toBe(false);
    expect(emailInput().disabled).toBe(false);
  });
});

describe('SignupPage (X-02)', () => {
  it('uses the create-account sub-line and Student/Teacher segmented labels', async () => {
    mountReact(<SignupPage />);
    await flushAsync();

    const text = document.body.textContent ?? '';
    expect(text).toContain('Your class code can be added later.');
    expect(text).not.toContain('Say the chapter out loud.');
    expect(text).not.toContain("I'm a student");
    expect(text).not.toContain("I'm a teacher");
    expect(text).not.toContain('Your teacher can read your answers.');

    const pressed = [...document.querySelectorAll<HTMLButtonElement>('button[aria-pressed]')];
    expect(pressed.map((b) => b.textContent?.trim())).toEqual(['Student', 'Teacher']);
    expect(pressed[0]?.getAttribute('aria-pressed')).toBe('true');

    const link = [...document.querySelectorAll('a')].find((a) =>
      a.textContent?.includes('I already have an account.'),
    );
    expect(link?.getAttribute('href')).toBe('/login');
    expect(link?.querySelector('svg')).toBeNull();
  });

  it('places the segmented control after the password field', async () => {
    mountReact(<SignupPage />);
    await flushAsync();

    const group = document.querySelector('[role="group"]');
    expect(group).not.toBeNull();
    // Node.DOCUMENT_POSITION_FOLLOWING (4): password comes before the group.
    expect(passwordInput().compareDocumentPosition(group as Node) & 4).toBe(4);
  });

  it('hides class and app-language fields for a teacher account', async () => {
    mountReact(<SignupPage />);
    await flushAsync();

    expect(document.body.textContent).toContain('App language');
    const teacher = [...document.querySelectorAll<HTMLButtonElement>('button[aria-pressed]')].find(
      (b) => b.textContent?.trim() === 'Teacher',
    );
    act(() => teacher?.dispatchEvent(new MouseEvent('click', { bubbles: true })));
    expect(document.body.textContent).not.toContain('App language');
    expect(teacher?.getAttribute('aria-pressed')).toBe('true');
  });

  it('disables every field while creating the account', async () => {
    signUp.mockReturnValue(new Promise(() => {}));
    mountReact(<SignupPage />);
    await flushAsync();

    const name = document.querySelector<HTMLInputElement>('input[autocomplete="name"]');
    if (!name) throw new Error('name input not found');
    act(() => typeInto(name, 'Meera Nair'));
    act(() => typeInto(emailInput(), 'meera@school.edu.in'));
    act(() => typeInto(passwordInput(), 'chapter123'));
    await submitForm();

    expect(emailInput().disabled).toBe(true);
    expect(passwordInput().disabled).toBe(true);
    const select = document.querySelector<HTMLSelectElement>('select');
    expect(select?.disabled).toBe(true);
    const button = submitButton('Creating your account');
    expect(button.disabled).toBe(true);
  });

  it('shows the duplicate-email copy in an ink error notice', async () => {
    signUp.mockRejectedValue(new Error('This email already has an account. Sign in instead.'));
    mountReact(<SignupPage />);
    await flushAsync();

    const name = document.querySelector<HTMLInputElement>('input[autocomplete="name"]');
    if (!name) throw new Error('name input not found');
    act(() => typeInto(name, 'Meera Nair'));
    act(() => typeInto(emailInput(), 'meera@school.edu.in'));
    act(() => typeInto(passwordInput(), 'chapter123'));
    await submitForm();

    const notice = document.querySelector('p.ink-auth-error');
    expect(notice?.textContent).toBe('This email already has an account. Sign in instead.');
    expect(emailInput().disabled).toBe(false);
  });
});

describe('AuthStoryPanel (D24/R2)', () => {
  // Amended 13 Dec 2026 (owner): the panel carries the brand lockup — the
  // flame in a rounded tile with the wordmark beside it — not a bare mark.
  it('shows the brand lockup with the wordmark and no action', async () => {
    mountReact(<AuthStoryPanel />);
    await flushAsync();

    expect(document.querySelector('.brand-lockup-name')?.textContent).toBe('MySenpai');
    const mark = document.querySelector('.brand-lockup-tile svg');
    expect(mark?.getAttribute('width')).toBe('44');
    expect(document.querySelector('a, button')).toBeNull();
  });
});
