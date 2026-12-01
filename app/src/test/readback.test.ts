import { describe, expect, it } from 'vitest';
import { alignReadback, mergeHeard, readbackWords } from '../lib/readback';

const words = (text: string) => readbackWords(text);

describe('readback alignment', () => {
  it('marks every word when the answer is read exactly', () => {
    const target = words('Photosynthesis is a process.');
    const result = alignReadback(target, 'photosynthesis is a process');
    expect(result.states).toEqual(['said', 'said', 'said', 'said']);
    expect(result.complete).toBe(true);
    expect(result.missed).toBe(0);
  });

  it('marks a skipped word once the child moves past it', () => {
    const target = words('Photosynthesis is a process in which plants make food.');
    const result = alignReadback(target, 'photosynthesis is process in which plants make food');
    expect(result.states[2]).toBe('missed');
    expect(result.states[0]).toBe('said');
    expect(result.states[result.states.length - 1]).toBe('said');
    expect(result.complete).toBe(false);
  });

  it('does not mark words ahead of the child as missed while they are talking', () => {
    const target = words('The plant uses sunlight to make food.');
    const result = alignReadback(target, 'the plant uses');
    expect(result.states.slice(0, 3)).toEqual(['said', 'said', 'said']);
    expect(result.states.slice(3).every((state) => state === 'pending')).toBe(true);
  });

  it('marks every unsaid word when the child finishes early', () => {
    const target = words('The plant uses sunlight to make food.');
    const result = alignReadback(target, 'the plant uses', true);
    expect(result.missed).toBe(4);
    expect(result.states.slice(3).every((state) => state === 'missed')).toBe(true);
  });

  it('keeps duplicate words aligned with the right slot', () => {
    const target = words('the leaf makes food and the leaf stores it');
    const result = alignReadback(target, 'the leaf makes food and the leaf');
    expect(result.states.slice(0, 7).every((state) => state === 'said')).toBe(true);
    expect(result.states[7]).toBe('pending');
  });

  it('ignores punctuation and case', () => {
    const target = words('Water, light, and air.');
    const result = alignReadback(target, 'WATER LIGHT AND AIR');
    expect(result.complete).toBe(true);
  });

  it('handles Devanagari words', () => {
    const target = words('प्रकाश संश्लेषण एक प्रक्रिया है');
    const result = alignReadback(target, 'प्रकाश संश्लेषण एक प्रक्रिया');
    expect(result.states).toEqual(['said', 'said', 'said', 'said', 'pending']);
    expect(result.matched).toBe(4);
  });

  it('treats Devanagari vowel signs as part of the word', () => {
    const target = words('कुत्र्याचे नाव भुलू होते');
    const result = alignReadback(target, 'कुत्र्याच नाव भुलू होते', true);
    expect(result.states[0]).toBe('missed');
    expect(result.missed).toBe(1);
    expect(result.complete).toBe(false);
  });

  it('completes a full Hindi and Marathi answer', () => {
    const hindi = words('हामिद और उसकी दादी अमीना इस कहानी के मुख्य पात्र हैं');
    const marathi = words('भुलूला मोठ्या आवाजाची आणि वादळाची भीती वाटत होती');

    expect(
      alignReadback(hindi, 'हामिद और उसकी दादी अमीना इस कहानी के मुख्य पात्र हैं', true)
        .complete,
    ).toBe(true);
    expect(
      alignReadback(marathi, 'भुलूला मोठ्या आवाजाची आणि वादळाची भीती वाटत होती', true)
        .complete,
    ).toBe(true);
  });

  it('returns an empty alignment for an empty answer', () => {
    const result = alignReadback([], 'anything');
    expect(result.total).toBe(0);
    expect(result.complete).toBe(false);
    expect(result.current).toBe(-1);
  });
});

describe('read-along transcript joining', () => {
  it('keeps the newer text when it repeats and continues the old one', () => {
    expect(mergeHeard('Photosynthesis is', 'Photosynthesis is the process')).toBe(
      'Photosynthesis is the process',
    );
  });

  it('does not repeat the seam between two segments', () => {
    expect(mergeHeard('Photosynthesis is the', 'the process in which')).toBe(
      'Photosynthesis is the process in which',
    );
  });

  it('appends a segment that does not overlap', () => {
    expect(mergeHeard('Photosynthesis is', 'a process')).toBe(
      'Photosynthesis is a process',
    );
  });

  it('turns a correctly-read answer into zero misses', () => {
    const answer =
      'Photosynthesis is the process in which green plants use sunlight, carbon dioxide and water to make food, and release oxygen.';
    // What Deepgram actually sends: one segment per pause.
    const segments = [
      'Photosynthesis is the process',
      'in which green plants use sunlight',
      'carbon dioxide and water',
      'to make food and release oxygen',
    ];
    const heard = segments.reduce((current, segment) => mergeHeard(current, segment), '');
    const result = alignReadback(words(answer), heard, true);
    expect(result.missed).toBe(0);
    expect(result.complete).toBe(true);
  });
});
