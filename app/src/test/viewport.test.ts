import { describe, expect, it } from 'vitest';
import { appHeightFromViewport, shouldUpdateAppHeight } from '../lib/viewport';

describe('appHeightFromViewport', () => {
  it('reads the visual viewport height', () => {
    expect(appHeightFromViewport({ height: 508.4, scale: 1 }, 844)).toBe(508);
  });

  it('falls back to the layout viewport when the API is missing', () => {
    expect(appHeightFromViewport(null, 844)).toBe(844);
  });

  it('ignores a zoomed visual viewport', () => {
    expect(appHeightFromViewport({ height: 430, scale: 1.6 }, 844)).toBeNull();
  });

  it('rejects nonsense heights', () => {
    expect(appHeightFromViewport({ height: 0, scale: 1 }, 844)).toBeNull();
    expect(appHeightFromViewport(null, Number.NaN)).toBeNull();
  });
});

describe('shouldUpdateAppHeight', () => {
  it('applies the first real height', () => {
    expect(shouldUpdateAppHeight(844, 0)).toBe(true);
  });

  it('ignores keyboard-sized noise from browser chrome', () => {
    expect(shouldUpdateAppHeight(838, 844)).toBe(false);
    expect(shouldUpdateAppHeight(852, 844)).toBe(false);
  });

  it('applies a keyboard open and close', () => {
    expect(shouldUpdateAppHeight(508, 844)).toBe(true);
    expect(shouldUpdateAppHeight(844, 508)).toBe(true);
  });

  it('does nothing when the viewport cannot be measured', () => {
    expect(shouldUpdateAppHeight(null, 844)).toBe(false);
  });
});
