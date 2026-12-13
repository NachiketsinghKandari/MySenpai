import { describe, expect, it } from 'vitest';
import { messageOf } from '../lib/errors';

describe('messageOf', () => {
  it('turns a raw network failure into a usable instruction', () => {
    expect(messageOf(new TypeError('Failed to fetch'), 'Fallback')).toBe(
      'Check your connection and try again.',
    );
    expect(messageOf(new Error('Load failed'), 'Fallback')).toBe(
      'Check your connection and try again.',
    );
  });

  it('keeps a specific API message', () => {
    expect(
      messageOf(new Error('That email and password do not match.'), 'Fallback'),
    ).toBe('That email and password do not match.');
  });

  it('uses the fallback for a non-error value', () => {
    expect(messageOf(null, 'Fallback')).toBe('Fallback');
  });
});
