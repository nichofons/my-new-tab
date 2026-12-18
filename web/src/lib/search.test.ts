import { describe, expect, it } from 'vitest';
import { asAddress, bangMatches, resolve, type SearchConfig } from './search';

const cfg = (over: Partial<SearchConfig> = {}): SearchConfig => ({ engine: 'google', bangs: {}, ...over });

describe('resolve', () => {
  it('searches the engine', () => {
    expect(resolve('cat videos', cfg())).toEqual({ url: 'https://www.google.com/search?q=cat%20videos', via: 'Google' });
    expect(resolve('a&b', cfg({ engine: 'duckduckgo' }))?.url).toBe('https://duckduckgo.com/?q=a%26b');
  });

  it('ignores empty input', () => {
    expect(resolve('   ', cfg())).toBeNull();
  });

  it('uses a bang at the start or the end', () => {
    expect(resolve('!yt lofi', cfg())?.url).toBe('https://www.youtube.com/results?search_query=lofi');
    expect(resolve('lofi beats !YT', cfg())?.url).toBe('https://www.youtube.com/results?search_query=lofi%20beats');
  });

  it('opens the site for a bare bang', () => {
    expect(resolve('!gh', cfg())?.url).toBe('https://github.com/');
    expect(resolve('!cal', cfg())?.url).toBe('https://calendar.google.com/calendar/r/eventedit');
    expect(resolve('!cal dentist', cfg())?.url).toBe('https://calendar.google.com/calendar/r/eventedit?text=dentist');
  });

  it('prefers your own bangs', () => {
    const mine = cfg({ bangs: { yt: 'https://invidious.example/search?q=%s', home: 'https://example.com/dash' } });
    expect(resolve('!yt x', mine)?.url).toBe('https://invidious.example/search?q=x');
    expect(resolve('!home', mine)?.url).toBe('https://example.com/');
    expect(resolve('!home stuff', mine)?.url).toBe('https://example.com/dash');
  });

  it('searches unknown bangs as text, or hands them to DuckDuckGo', () => {
    expect(resolve('!nope x', cfg())?.url).toBe('https://www.google.com/search?q=!nope%20x');
    expect(resolve('!nope x', cfg({ engine: 'duckduckgo' }))?.url).toBe('https://duckduckgo.com/?q=!nope%20x');
  });

  it('does not treat a ! inside a word as a bang', () => {
    expect(resolve('hello!yt', cfg())?.via).toBe('Google');
  });

  it('opens addresses', () => {
    expect(resolve('example.com/a?b=1', cfg())).toEqual({ url: 'https://example.com/a?b=1', via: 'Open' });
  });
});

describe('asAddress', () => {
  it('knows addresses from searches', () => {
    expect(asAddress('https://x.y/z')).toBe('https://x.y/z');
    expect(asAddress('github.com')).toBe('https://github.com');
    expect(asAddress('localhost:5199')).toBe('http://localhost:5199');
    expect(asAddress('192.168.1.1/admin')).toBe('http://192.168.1.1/admin');
    expect(asAddress('node.js')).toBeNull();
    expect(asAddress('node.js/docs')).toBe('https://node.js/docs');
    expect(asAddress('two words.com')).toBeNull();
    expect(asAddress('3.14')).toBeNull();
  });
});

describe('bangMatches', () => {
  it('lists matching bangs, shortest key first', () => {
    expect(bangMatches('g').map((b) => b.key)).toEqual(['g', 'gi', 'gt', 'gh']);
    expect(bangMatches('you').map((b) => b.key)).toEqual(['yt']);
    expect(bangMatches('j', { jp: 'https://jisho.org/search/%s' }).map((b) => b.key)).toEqual(['jp', 'jisho']);
  });
});
