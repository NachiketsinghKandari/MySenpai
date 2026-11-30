/**
 * All human-facing times are India Standard Time, regardless of the device's
 * own zone. Storage and API payloads stay UTC-aware; this is the display edge.
 */
export const APP_TIME_ZONE = 'Asia/Kolkata';

export function formatDateIST(
  iso?: string | null,
  options: Intl.DateTimeFormatOptions = {},
): string {
  if (!iso) return '';
  return new Intl.DateTimeFormat('en-IN', {
    day: 'numeric',
    month: 'short',
    timeZone: APP_TIME_ZONE,
    ...options,
  }).format(new Date(iso));
}

export function formatDateTimeIST(iso?: string | null): string {
  if (!iso) return '';
  return new Intl.DateTimeFormat('en-IN', {
    day: 'numeric',
    month: 'short',
    hour: 'numeric',
    minute: '2-digit',
    timeZone: APP_TIME_ZONE,
    timeZoneName: 'short',
  }).format(new Date(iso));
}

/** "42s", "4m 12s", "1h 06m" — for a recording, never a stopwatch. */
export function formatDuration(ms?: number | null): string {
  if (!ms || ms < 1000) return '0s';
  const total = Math.round(ms / 1000);
  const hours = Math.floor(total / 3600);
  const minutes = Math.floor((total % 3600) / 60);
  const seconds = total % 60;
  if (hours) return `${hours}h ${String(minutes).padStart(2, '0')}m`;
  if (minutes) return `${minutes}m ${String(seconds).padStart(2, '0')}s`;
  return `${seconds}s`;
}

/** "06:02:25" in IST, for a transcript line. */
export function formatClockIST(iso?: string | null): string {
  if (!iso) return '';
  return new Intl.DateTimeFormat('en-IN', {
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false,
    timeZone: APP_TIME_ZONE,
  }).format(new Date(iso));
}

export function formatRelativeIST(iso?: string | null): string {
  if (!iso) return '';
  return new Intl.DateTimeFormat('en-IN', {
    weekday: 'short',
    day: 'numeric',
    month: 'short',
    hour: 'numeric',
    minute: '2-digit',
    timeZone: APP_TIME_ZONE,
  }).format(new Date(iso));
}

export function hourIST(date: Date = new Date()): number {
  return Number(
    new Intl.DateTimeFormat('en-US', {
      hour: 'numeric',
      hour12: false,
      timeZone: APP_TIME_ZONE,
    }).format(date),
  );
}
