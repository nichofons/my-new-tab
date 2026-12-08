// Formatting helpers for times and days from the server. Times are ISO strings in the location's own
// zone ("2026-12-08T14:00:00-08:00"), so the hour and minute digits are already local: read them directly
// instead of converting through the PC's clock zone.

/** "2026-12-08T14:00" → "2 PM" */
export function hourLabel(iso: string): string {
  const h = Number(iso.slice(11, 13));
  if (Number.isNaN(h)) return '';
  const suffix = h < 12 ? 'AM' : 'PM';
  return `${h % 12 === 0 ? 12 : h % 12} ${suffix}`;
}

/** "2026-12-08T07:41" → "7:41 AM" */
export function clockLabel(iso: string): string {
  const h = Number(iso.slice(11, 13));
  const m = iso.slice(14, 16);
  if (Number.isNaN(h)) return '';
  return `${h % 12 === 0 ? 12 : h % 12}:${m} ${h < 12 ? 'AM' : 'PM'}`;
}

/** "2026-12-09" → "Today" / "Wed" relative to `today` ("YYYY-MM-DD"). */
export function dayLabel(date: string, today: string): string {
  if (date === today) return 'Today';
  const [y, m, d] = date.split('-').map(Number);
  return new Date(y, m - 1, d).toLocaleDateString('en-US', { weekday: 'short' });
}

export const round = (n: number): number => Math.round(n);
