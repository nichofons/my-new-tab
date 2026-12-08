/** "just now", "5 min ago", "3 h ago", "2 d ago" for a unix-seconds timestamp. */
export function ago(unixSeconds: number | null | undefined, now: number = Date.now()): string {
  if (unixSeconds == null) return 'never';
  const s = Math.max(0, Math.round(now / 1000 - unixSeconds));
  if (s < 60) return 'just now';
  if (s < 3600) return `${Math.floor(s / 60)} min ago`;
  if (s < 86400) return `${Math.floor(s / 3600)} h ago`;
  return `${Math.floor(s / 86400)} d ago`;
}
