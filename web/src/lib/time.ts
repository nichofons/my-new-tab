/** "just now", "5 min ago", "3 h ago", "2 d ago" for a unix-seconds timestamp. */
export function ago(unixSeconds: number | null | undefined, now: number = Date.now()): string {
  if (unixSeconds == null) return 'never';
  const s = Math.max(0, Math.round(now / 1000 - unixSeconds));
  if (s < 60) return 'just now';
  if (s < 3600) return `${Math.floor(s / 60)} min ago`;
  if (s < 86400) return `${Math.floor(s / 3600)} h ago`;
  return `${Math.floor(s / 86400)} d ago`;
}

/** How long a stream has been live: "45m", "2h 05m". */
export function uptime(startIso: string | null | undefined, now: number = Date.now()): string {
  if (!startIso) return '';
  const m = Math.max(0, Math.floor((now - Date.parse(startIso)) / 60_000));
  return m < 60 ? `${m}m` : `${Math.floor(m / 60)}h ${String(m % 60).padStart(2, '0')}m`;
}

/** Viewer counts: 950, "1.2K", "12K", "1.5M". */
export function compactCount(n: number): string {
  if (n < 1000) return String(n);
  if (n < 1_000_000) return `${(n / 1000).toFixed(n < 10_000 ? 1 : 0).replace(/\.0$/, '')}K`;
  return `${(n / 1_000_000).toFixed(1).replace(/\.0$/, '')}M`;
}

/** A video's length: "0:45", "12:05", "1:02:03". */
export function duration(seconds: number | null | undefined): string {
  if (!seconds) return '';
  const h = Math.floor(seconds / 3600);
  const m = Math.floor((seconds % 3600) / 60);
  const s = String(seconds % 60).padStart(2, '0');
  return h ? `${h}:${String(m).padStart(2, '0')}:${s}` : `${m}:${s}`;
}

/** Time until a scheduled start: "in 25 min", "in 3 h", "in 2 d"; "any minute" once it's due. */
export function until(iso: string | null | undefined, now: number = Date.now()): string {
  if (!iso) return '';
  const m = Math.round((Date.parse(iso) - now) / 60_000);
  if (m <= 1) return 'any minute';
  if (m < 60) return `in ${m} min`;
  if (m < 48 * 60) return `in ${Math.round(m / 60)} h`;
  return `in ${Math.round(m / 1440)} d`;
}
