import { describe, expect, it } from 'vitest';
import { move, validationMessages } from './settings';

describe('validationMessages', () => {
  it('turns locations into readable paths', () => {
    expect(
      validationMessages([
        { loc: ['body', 'weather', 'latitude'], msg: 'Input should be less than or equal to 90' },
        { loc: ['body', 'news', 'tabs', 0, 'feeds', 2, 'url'], msg: 'Field required' },
        { loc: ['body'], msg: 'Invalid JSON' },
      ]),
    ).toEqual([
      'weather → latitude: Input should be less than or equal to 90',
      'news → tabs → #1 → feeds → #3 → url: Field required',
      'Invalid JSON',
    ]);
  });
  it('passes a plain message through', () => {
    expect(validationMessages('Unknown secret: X')).toEqual(['Unknown secret: X']);
    expect(validationMessages(null)).toEqual([]);
  });
});

describe('move', () => {
  it('moves within bounds only', () => {
    const l = ['a', 'b', 'c'];
    move(l, 0, 2);
    expect(l).toEqual(['b', 'c', 'a']);
    move(l, 0, -1);
    expect(l).toEqual(['b', 'c', 'a']);
  });
});
