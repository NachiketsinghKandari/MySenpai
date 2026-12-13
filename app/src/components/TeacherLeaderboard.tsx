import type { TeacherRosterStudent } from '../lib/api';
import { plural } from '../lib/plural';

/**
 * Teacher-only class leaderboard (owner 13 Dec 2026; D16 amended): XP order
 * over the roster data the class payload already carries. Child-facing
 * rank/leagues remain banned — this never renders on a student surface.
 */
export function TeacherLeaderboard({ students }: { students: TeacherRosterStudent[] }) {
  const ranked = [...students].sort(
    (a, b) =>
      b.xp - a.xp || b.streak_weeks - a.streak_weeks || a.name.localeCompare(b.name),
  );
  return (
    <section className="studio-section" aria-labelledby="leaderboard-heading">
      <div className="studio-section-head">
        <h2 id="leaderboard-heading">Class leaderboard</h2>
        <span className="soft-note">By XP, teacher view only</span>
      </div>
      <ol className="studio-leaderboard">
        {ranked.map((student, rank) => (
          <li key={student.id} className="studio-leaderboard-row">
            <span className="studio-leaderboard-place">{rank + 1}</span>
            <span
              className={`avatar avatar-small avatar-${student.avatar_tone}`}
              aria-hidden="true"
            >
              {student.name.slice(0, 1)}
            </span>
            <strong className="studio-leaderboard-name">{student.name}</strong>
            <span className="studio-leaderboard-stat">{student.xp} XP</span>
            <span className="studio-leaderboard-stat muted">
              {student.streak_weeks > 0
                ? `${student.streak_weeks} ${plural(student.streak_weeks, 'week')} streak`
                : 'No streak yet'}
            </span>
            <span className="studio-leaderboard-stat muted">
              {student.sessions_total} {plural(student.sessions_total, 'recitation')}
            </span>
          </li>
        ))}
      </ol>
    </section>
  );
}
