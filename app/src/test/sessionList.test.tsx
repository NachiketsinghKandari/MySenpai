// @vitest-environment happy-dom
import { describe, expect, it } from 'vitest';
import { SessionList } from '../components/StudioBits';
import type { TeacherSessionSummary } from '../lib/api';
import { mountReact } from './renderRoot';

function summary(
  overrides: Partial<TeacherSessionSummary>,
): TeacherSessionSummary {
  return {
    session_id: 'ses-chapter',
    student_id: 'student-1',
    student_name: 'Meera',
    student_avatar_tone: 'teal',
    classroom_id: 'class-1',
    classroom_name: 'Class 7',
    chapter_id: 'chp-nutrition',
    chapter_title: 'Nutrition in Plants',
    status: 'completed',
    started_at: '2026-12-13T09:00:00+05:30',
    completed_at: '2026-12-13T09:10:00+05:30',
    completed_questions: 4,
    total_questions: 6,
    headline: null,
    xp_earned: 30,
    turn_count: 12,
    audio_segments: 0,
    has_audio: false,
    duration_ms: 0,
    ...overrides,
  };
}

describe('SessionList', () => {
  it('links a chapter session but shows a mixed review as an unlinked row', () => {
    mountReact(
      <SessionList
        sessions={[
          summary({}),
          summary({
            session_id: 'ses-review',
            chapter_id: null,
            chapter_title: 'Mixed review',
            status: 'completed',
          }),
        ]}
        emptyCopy="No sessions yet."
        showStudent={false}
      />,
    );

    const links = [...document.querySelectorAll('a')];
    expect(links.map((link) => link.getAttribute('href'))).toEqual([
      '/teacher/sessions/ses-chapter',
    ]);

    const staticRow = document.querySelector('.studio-session-row.is-static');
    expect(staticRow?.tagName).toBe('DIV');
    expect(staticRow?.textContent).toContain('Mixed review');
    expect(staticRow?.querySelector('a')).toBeNull();
  });
});
