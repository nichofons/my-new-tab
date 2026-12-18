// The header search bar: turns what you typed into a URL. "!yt cats" (or "cats !yt") searches YouTube, a bare
// "!yt" opens YouTube, something that looks like an address opens it, and anything else goes to your engine.

import type { components } from './api-types';

export type SearchConfig = components['schemas']['SearchConfig'];
export type Engine = SearchConfig['engine'];

export const ENGINES: Record<Engine, { name: string; url: string }> = {
  google: { name: 'Google', url: 'https://www.google.com/search?q=%s' },
  duckduckgo: { name: 'DuckDuckGo', url: 'https://duckduckgo.com/?q=%s' },
  bing: { name: 'Bing', url: 'https://www.bing.com/search?q=%s' },
  brave: { name: 'Brave Search', url: 'https://search.brave.com/search?q=%s' },
  startpage: { name: 'Startpage', url: 'https://www.startpage.com/do/search?q=%s' },
  kagi: { name: 'Kagi', url: 'https://kagi.com/search?q=%s' },
  ecosia: { name: 'Ecosia', url: 'https://www.ecosia.org/search?q=%s' },
};

export type Bang = { key: string; name: string; url: string; home?: string }; // home: where the bang alone goes (default: the site)

export const BUILT_IN_BANGS: Bang[] = [
  { key: 'g', name: 'Google', url: ENGINES.google.url },
  { key: 'ddg', name: 'DuckDuckGo', url: ENGINES.duckduckgo.url },
  { key: 'b', name: 'Bing', url: ENGINES.bing.url },
  { key: 'brave', name: 'Brave Search', url: ENGINES.brave.url },
  { key: 'sp', name: 'Startpage', url: ENGINES.startpage.url },
  { key: 'kagi', name: 'Kagi', url: ENGINES.kagi.url },
  { key: 'gi', name: 'Google Images', url: 'https://www.google.com/search?tbm=isch&q=%s' },
  // A new event: the text after !cal becomes its title; !cal alone opens a blank one.
  { key: 'cal', name: 'New Google Calendar event', url: 'https://calendar.google.com/calendar/r/eventedit?text=%s', home: 'https://calendar.google.com/calendar/r/eventedit' },
  { key: 'maps', name: 'Google Maps', url: 'https://www.google.com/maps/search/%s' },
  { key: 'gt', name: 'Google Translate', url: 'https://translate.google.com/?sl=auto&tl=en&text=%s' },
  { key: 'yt', name: 'YouTube', url: 'https://www.youtube.com/results?search_query=%s' },
  { key: 'tw', name: 'Twitch', url: 'https://www.twitch.tv/search?term=%s' },
  { key: 'w', name: 'Wikipedia', url: 'https://en.wikipedia.org/w/index.php?search=%s' },
  { key: 'wt', name: 'Wiktionary', url: 'https://en.wiktionary.org/w/index.php?search=%s' },
  { key: 'r', name: 'Reddit', url: 'https://www.reddit.com/search/?q=%s' },
  { key: 'gh', name: 'GitHub', url: 'https://github.com/search?q=%s' },
  { key: 'so', name: 'Stack Overflow', url: 'https://stackoverflow.com/search?q=%s' },
  { key: 'mdn', name: 'MDN', url: 'https://developer.mozilla.org/en-US/search?q=%s' },
  { key: 'npm', name: 'npm', url: 'https://www.npmjs.com/search?q=%s' },
  { key: 'pypi', name: 'PyPI', url: 'https://pypi.org/search/?q=%s' },
  { key: 'a', name: 'Amazon', url: 'https://www.amazon.com/s?k=%s' },
  { key: 'imdb', name: 'IMDb', url: 'https://www.imdb.com/find/?q=%s' },
  { key: 'steam', name: 'Steam', url: 'https://store.steampowered.com/search/?term=%s' },
  { key: 'jisho', name: 'Jisho', url: 'https://jisho.org/search/%s' },
  { key: 'deepl', name: 'DeepL', url: 'https://www.deepl.com/translator#auto/en/%s' },
];

/** Built-in bangs plus yours; yours win when the key is the same. */
export function allBangs(custom: Record<string, string> = {}): Bang[] {
  const mine = Object.entries(custom).map(([key, url]) => ({ key, name: siteName(url), url }));
  const taken = new Set(mine.map((b) => b.key));
  return [...mine, ...BUILT_IN_BANGS.filter((b) => !taken.has(b.key))];
}

/** Bangs whose key starts with `prefix` (without the "!"), closest first. */
export function bangMatches(prefix: string, custom: Record<string, string> = {}, limit = 6): Bang[] {
  const p = prefix.toLowerCase();
  return allBangs(custom)
    .filter((b) => b.key.startsWith(p) || (p.length > 1 && b.name.toLowerCase().startsWith(p)))
    .sort((x, y) => Number(!x.key.startsWith(p)) - Number(!y.key.startsWith(p)) || x.key.length - y.key.length)
    .slice(0, limit);
}

function siteName(url: string): string {
  try {
    return new URL(url.replace('%s', 'x')).hostname.replace(/^www\./, '');
  } catch {
    return url;
  }
}

function fill(template: string, query: string): string {
  return template.includes('%s') ? template.replaceAll('%s', encodeURIComponent(query)) : template;
}

function home(template: string): string {
  try {
    return new URL(template.replace('%s', '')).origin + '/';
  } catch {
    return template;
  }
}

// Endings that make "word.ending" an address rather than a search, e.g. "example.com" but not "node.js".
const TLDS = new Set(
  'com net org io dev app co uk de jp ca us gov edu me tv gg info ai xyz moe fm ly sh to be fr nl eu au nz in'.split(' '),
);

/** The address `text` names, if it looks like one. */
export function asAddress(text: string): string | null {
  if (/\s/.test(text)) return null;
  if (/^https?:\/\/\S+$/i.test(text)) return text;
  const m = text.match(/^((?:[a-z0-9-]+\.)+([a-z]{2,24})|localhost|\d{1,3}(?:\.\d{1,3}){3})(:\d{1,5})?([/?#]\S*)?$/i);
  if (!m) return null;
  const [, host, tld, port, rest] = m;
  const local = host.toLowerCase() === 'localhost' || /^\d/.test(host);
  if (!local && !TLDS.has(tld.toLowerCase()) && !rest) return null;
  return `${local ? 'http' : 'https'}://${text}`;
}

export type Target = { url: string; via: string };

/** Where Enter takes you for `input`, or null when there's nothing to search. */
export function resolve(input: string, config: SearchConfig): Target | null {
  const text = input.trim();
  if (!text) return null;
  const engine = ENGINES[config.engine] ?? ENGINES.google;

  const bang = text.match(/(?:^|\s)!([^\s!]+)(?=\s|$)/);
  if (bang) {
    const found = allBangs(config.bangs).find((b) => b.key === bang[1].toLowerCase());
    if (found) {
      const rest = (text.slice(0, bang.index) + ' ' + text.slice(bang.index! + bang[0].length)).trim();
      return { url: rest ? fill(found.url, rest) : (found.home ?? home(found.url)), via: found.name };
    }
    // DuckDuckGo knows thousands of bangs, so let it try ones we don't.
    if (config.engine === 'duckduckgo') return { url: fill(engine.url, text), via: engine.name };
  }

  const address = asAddress(text);
  if (address) return { url: address, via: 'Open' };
  return { url: fill(engine.url, text), via: engine.name };
}
