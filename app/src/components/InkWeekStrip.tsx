import { Flame } from 'lucide-react';

const DAY_LABELS = ['M', 'T', 'W', 'T', 'F', 'S', 'S'];
const DAY_NAMES = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];

export function istWeekdayIndex(date = new Date()): number {
  const name = new Intl.DateTimeFormat('en-GB', {
    timeZone: 'Asia/Kolkata',
    weekday: 'long',
  }).format(date);
  return Math.max(0, DAY_NAMES.indexOf(name));
}

export function weekLitDays(streak: number, date = new Date()): number {
  const today = istWeekdayIndex(date);
  return Math.min(Math.max(streak, 0), today + 1);
}

export function InkWeekStrip({ streak }: { streak: number }) {
  const today = istWeekdayIndex();
  const lit = weekLitDays(streak);
  return (
    <div className="ink-week-block">
      <ol
        className="ink-week"
        aria-label={`This week: ${lit} day${lit === 1 ? '' : 's'}. ${
          streak > 0 ? `${streak} day${streak === 1 ? '' : 's'} in a row.` : ''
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
          This week: {lit} day{lit === 1 ? '' : 's'}
        </strong>
      </p>
      <p className="ink-week-line ink-week-streak">
        {streak > 0 ? (
          <>
            <Flame size={16} aria-hidden="true" /> {streak} day{streak === 1 ? '' : 's'} in a row
          </>
        ) : (
          'One answer lights this week.'
        )}
      </p>
      <p className="ink-meta">Saturday and Sunday are rest days.</p>
    </div>
  );
}
