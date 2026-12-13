import { Flame } from 'lucide-react';
import { plural } from '../lib/plural';

const DAY_LABELS = ['M', 'T', 'W', 'T', 'F', 'S', 'S'];
const DAY_NAMES = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];

export function istWeekdayIndex(date = new Date()): number {
  const name = new Intl.DateTimeFormat('en-GB', {
    timeZone: 'Asia/Kolkata',
    weekday: 'long',
  }).format(date);
  return Math.max(0, DAY_NAMES.indexOf(name));
}

export function weekLitDays(thisWeekDays: number, date = new Date()): number {
  const today = istWeekdayIndex(date);
  return Math.min(Math.max(thisWeekDays, 0), today + 1);
}

export function InkWeekStrip({
  thisWeekDays,
  streakWeeks,
}: {
  thisWeekDays: number;
  streakWeeks: number;
}) {
  const today = istWeekdayIndex();
  const lit = weekLitDays(thisWeekDays);
  return (
    <div className="ink-week-block">
      <ol
        className="ink-week"
        aria-label={`This week: ${lit} ${plural(lit, 'day')}. ${
          streakWeeks > 0 ? `${streakWeeks} ${plural(streakWeeks, 'week')} in a row.` : ''
        }`}
      >
        {DAY_LABELS.map((label, index) => (
          <li
            key={index}
            className={`ink-day ${index < lit ? 'is-lit' : ''} ${
              index === today ? 'is-today' : ''
            } ${index >= 5 ? 'is-weekend' : ''}`}
          >
            <span aria-hidden="true">{label}</span>
            <span className="sr-only">{DAY_NAMES[index]}</span>
          </li>
        ))}
      </ol>
      <p className="ink-week-line">
        <strong>
          This week: {lit} {plural(lit, 'day')}
        </strong>
      </p>
      <p className="ink-week-line ink-week-streak">
        {streakWeeks > 0 ? (
          <>
            <Flame size={16} aria-hidden="true" /> {streakWeeks} {plural(streakWeeks, 'week')} in a
            row
          </>
        ) : (
          'One answer lights this week.'
        )}
      </p>
      <p className="ink-meta">Saturday and Sunday are rest days.</p>
    </div>
  );
}
