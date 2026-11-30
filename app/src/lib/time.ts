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

export function hourIST(date: Date = new Date()): number {
  return Number(
    new Intl.DateTimeFormat('en-US', {
      hour: 'numeric',
      hour12: false,
      timeZone: APP_TIME_ZONE,
    }).format(date),
  );
}
