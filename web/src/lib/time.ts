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
