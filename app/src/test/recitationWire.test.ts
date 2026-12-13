import { describe, expect, it } from 'vitest';
import { continuationParts, parseContinuation } from '../lib/recitationWire';

const tokens = ['Chlorophyll', 'is', 'the', 'green', 'pigment', 'in', 'leaves', 'that', 'captures', 'sunlight'];

const valid = { tokens, heard_up_to: 7, span_start: 5, span_end: 9 };

describe('parseContinuation', () => {
  it('parses a well-formed wire frame', () => {
    expect(parseContinuation(valid)).toEqual({
      tokens,
      heardUpTo: 7,
      spanStart: 5,
      spanEnd: 9,
    });
  });

  it('returns null when the field is absent or not an object', () => {
    expect(parseContinuation(undefined)).toBeNull();
    expect(parseContinuation(null)).toBeNull();
    expect(parseContinuation('continuation')).toBeNull();
    expect(parseContinuation(7)).toBeNull();
    expect(parseContinuation([valid])).toBeNull();
  });

  it('returns null for malformed tokens', () => {
    expect(parseContinuation({ ...valid, tokens: undefined })).toBeNull();
    expect(parseContinuation({ ...valid, tokens: 'Chlorophyll is' })).toBeNull();
    expect(parseContinuation({ ...valid, tokens: [] })).toBeNull();
    expect(parseContinuation({ ...valid, tokens: [...tokens.slice(0, 9), 42] })).toBeNull();
    expect(parseContinuation({ ...valid, tokens: [...tokens.slice(0, 9), '  '] })).toBeNull();
  });

  it('returns null for missing or non-integer indices', () => {
    expect(parseContinuation({ ...valid, heard_up_to: undefined })).toBeNull();
    expect(parseContinuation({ ...valid, heard_up_to: 7.5 })).toBeNull();
    expect(parseContinuation({ ...valid, span_start: Number.NaN })).toBeNull();
    expect(parseContinuation({ ...valid, span_end: '9' })).toBeNull();
  });

  it('rejects out-of-range or misordered indices instead of clamping', () => {
    expect(parseContinuation({ ...valid, span_start: -1 })).toBeNull();
    expect(parseContinuation({ ...valid, span_start: 8 })).toBeNull();
    expect(parseContinuation({ ...valid, heard_up_to: 10 })).toBeNull();
    expect(parseContinuation({ ...valid, span_end: 11 })).toBeNull();
    expect(parseContinuation({ ...valid, span_end: 5 })).toBeNull();
    expect(parseContinuation({ ...valid, span_start: 7, span_end: 7 })).toBeNull();
  });

  it('accepts boundary indices at the ends of the answer', () => {
    expect(parseContinuation({ tokens, heard_up_to: 0, span_start: 0, span_end: 2 })).toEqual({
      tokens,
      heardUpTo: 0,
      spanStart: 0,
      spanEnd: 2,
    });
    expect(parseContinuation({ ...valid, heard_up_to: 9, span_end: 10 })).toEqual({
      tokens,
      heardUpTo: 9,
      spanStart: 5,
      spanEnd: 10,
    });
  });
});

describe('continuationParts', () => {
  it('slices heard, just-spoken, remainder and the spoken line', () => {
    const view = parseContinuation(valid);
    expect(view).not.toBeNull();
    if (!view) return;
    expect(continuationParts(view)).toEqual({
      heard: tokens.slice(0, 7),
      justSpoken: ['that', 'captures'],
      remainder: ['sunlight'],
      spokenLine: ['in', 'leaves', 'that', 'captures'],
    });
  });

  it('leaves an empty remainder when the span reaches the last token', () => {
    const view = parseContinuation({ ...valid, heard_up_to: 9, span_end: 10 });
    expect(view).not.toBeNull();
    if (!view) return;
    expect(continuationParts(view).remainder).toEqual([]);
  });
});
