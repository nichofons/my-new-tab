// Who's live right now, from the Twitch and YouTube widgets: one "face" per stream, for the Live card (or, on a
// narrow page, the bookmarks card).
import type { TwitchData, YouTubeData } from './api';
import { compactCount, uptime } from './time';

export type Face = { key: string; site: 'twitch' | 'youtube'; name: string; avatar: string | null; url: string; tip: string };

export function liveFaces(tw: TwitchData | null | undefined, yt: YouTubeData | null | undefined, now: number): Face[] {
  const out: Face[] = [];
  for (const c of tw?.channels ?? []) {
    if (!c.live) continue;
    out.push({
      key: 't' + c.login,
      site: 'twitch',
      name: c.name,
      avatar: c.avatar ?? null,
      url: `https://www.twitch.tv/${c.login}`,
      tip: `${c.name} · ${c.game || 'live'} · ${compactCount(c.viewers)} watching · ${uptime(c.startedAt, now)}\n${c.title}`,
    });
  }
  const avatars = new Map(yt?.channels.map((c) => [c.id, c.avatar]) ?? []);
  for (const v of yt?.live ?? []) {
    const watching = v.viewers != null ? ` · ${compactCount(v.viewers)} watching` : '';
    out.push({
      key: 'y' + v.id,
      site: 'youtube',
      name: v.channel,
      avatar: avatars.get(v.channelId) ?? null,
      url: `https://www.youtube.com/watch?v=${v.id}`,
      tip: `${v.channel} · YouTube${watching} · ${uptime(v.startedAt, now)}\n${v.title}`,
    });
  }
  return out;
}
