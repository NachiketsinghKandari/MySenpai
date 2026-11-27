import { describe, expect, it } from 'vitest';
import { graderFixtures } from '../data/graderFixtures';
import { seedQuestions } from '../data/seed';
import { gradeAnswer, normalizeText } from '../lib/grader';

const questionFor = (id: string) => {
  const question = seedQuestions.find((candidate) => candidate.id === id);
  if (!question) throw new Error(`Missing seeded question ${id}`);
  return question;
};

describe('seeded oral-exam grader', () => {
  for (const fixture of graderFixtures) {
    it(`${fixture.id} · ${fixture.label}`, () => {
      const result = gradeAnswer(questionFor(fixture.questionId), fixture.answer);
      expect(result.verdict).toBe(fixture.expectedVerdict);
      expect(result.score >= fixture.minScore && result.score <= fixture.maxScore).toBe(true);
    });
  }

  it('shows a specific correction for every trap fixture', () => {
    const trapFixtures = graderFixtures.filter((fixture) => fixture.expectTrap);
    const failures = trapFixtures.flatMap((fixture) => {
      const result = gradeAnswer(questionFor(fixture.questionId), fixture.answer);
      const issues: string[] = [];
      if (result.trapsTriggered.length === 0) issues.push(`${fixture.id}: no trap`);
      if (!result.correction) issues.push(`${fixture.id}: no correction`);
      if (result.correction && !result.feedback.includes(result.correction)) {
        issues.push(`${fixture.id}: correction not in feedback`);
      }
      return issues;
    });
    expect(failures).toEqual([]);
  });

  it('keeps the stomata correction kind, specific and capped', () => {
    const result = gradeAnswer(
      questionFor('q3-stomata'),
      'Stomata are roots that absorb water from soil.',
    );
    expect(result.trapsTriggered.map((trap) => trap.id)).toContain('stomata-roots');
    expect(result.correction).toContain('tiny pores on leaves');
    expect(result.score).toBeLessThanOrEqual(4);
    expect(result.feedback.toLowerCase()).not.toContain('wrong!');
  });

  it('never marks a correct answer wrong for spelling slips', () => {
    const result = gradeAnswer(
      questionFor('q1-photosynthesis'),
      'Photosinthesis uses sunlight, carbon dioxide and water to make food and releases oxigen.',
    );
    expect(result.score).toBeGreaterThanOrEqual(8);
  });

  it('normalises case, punctuation, numerals and CO2 spellings', () => {
    expect(normalizeText('  CO₂, Carbon-DIOXIDE!!  ')).toContain('co2');
    const result = gradeAnswer(
      questionFor('q6-symbiosis'),
      'DO ORGANISMS EK DUSRE KI HELP KARTE HAIN, JAIZE LICHEN.',
    );
    expect(result.verdict).toBe('correct');
  });

  it('treats "I don\'t know" as zero, with a hint and no trap blame', () => {
    const result = gradeAnswer(questionFor('q5-insectivorous'), 'I don’t know');
    expect(result.score).toBe(0);
    expect(result.hint).toBeTruthy();
    expect(result.trapsTriggered).toHaveLength(0);
  });

  it('produces teacher-like feedback, not a join of raw labels', () => {
    const result = gradeAnswer(
      questionFor('q3-stomata'),
      'Stomata are tiny pores on leaves. They help in gas exchange.',
    );
    expect(result.feedback).toMatch(/^You got /);
    expect(result.feedback).not.toContain('You got the both benefit and');
    expect(result.feedback).toContain('One');
  });
});
