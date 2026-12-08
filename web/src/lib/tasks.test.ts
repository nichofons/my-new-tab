import { describe, expect, it } from 'vitest';
import { addDays, applyOps, compact, dueLabel, nextMonday, remapId, sections, timeLabel, type Op, type Task } from './tasks';

const task = (over: Partial<Task>): Task => ({
  id: 1,
  title: 't',
  notes: '',
  due: null,
  dueTime: null,
  priority: 0,
  repeat: null,
  done: false,
  doneAt: null,
  list: 'local',
  createdAt: 100,
  updatedAt: 100,
  ...over,
});

const TODAY = '2026-12-08'; // a Tuesday

describe('dates', () => {
  it('adds days across months and years', () => {
    expect(addDays('2026-12-31', 1)).toBe('2027-01-01');
    expect(addDays('2026-03-01', -1)).toBe('2026-02-28');
  });

  it('finds next Monday like quick-add does', () => {
    expect(nextMonday(TODAY)).toBe('2026-12-14');
    expect(nextMonday('2026-12-14')).toBe('2026-12-21'); // on a Monday: a week on
    expect(nextMonday('2026-12-13')).toBe('2026-12-14'); // Sunday
  });
});

describe('labels', () => {
  it('formats times', () => {
    expect(timeLabel('15:00:00')).toBe('3 PM');
    expect(timeLabel('09:30:00')).toBe('9:30 AM');
    expect(timeLabel('00:15:00')).toBe('12:15 AM');
    expect(timeLabel('12:00:00')).toBe('12 PM');
  });

  it('labels due dates relative to today', () => {
    expect(dueLabel({ due: null, dueTime: null }, TODAY)).toBe('');
    expect(dueLabel({ due: TODAY, dueTime: null }, TODAY)).toBe('Today');
    expect(dueLabel({ due: TODAY, dueTime: '15:00:00' }, TODAY)).toBe('3 PM');
    expect(dueLabel({ due: '2026-12-09', dueTime: null }, TODAY)).toBe('Tomorrow');
    expect(dueLabel({ due: '2026-12-11', dueTime: '09:30:00' }, TODAY)).toBe('Fri 9:30 AM');
    expect(dueLabel({ due: '2026-12-20', dueTime: null }, TODAY)).toBe('Dec 20');
    expect(dueLabel({ due: '2027-01-04', dueTime: null }, TODAY)).toBe('Jan 4');
    expect(dueLabel({ due: '2027-12-20', dueTime: null }, TODAY)).toBe('Dec 20, 2027');
    expect(dueLabel({ due: '2026-12-07', dueTime: '15:00:00' }, TODAY)).toBe('Yesterday');
    expect(dueLabel({ due: '2026-12-05', dueTime: null }, TODAY)).toBe('3 days late');
  });
});

describe('sections', () => {
  const dayStart = 1000;

  it('sorts tasks into sections', () => {
    const s = sections(
      [
        task({ id: 1, due: '2026-12-01' }),
        task({ id: 2, due: TODAY }),
        task({ id: 3, due: '2026-12-10' }),
        task({ id: 4 }),
        task({ id: 5, done: true, doneAt: 2000 }),
        task({ id: 6, done: true, doneAt: 500 }), // ticked yesterday: gone
      ],
      TODAY,
      dayStart,
    );
    expect([s.overdue, s.today, s.upcoming, s.someday, s.done].map((l) => l.map((t) => t.id))).toEqual([
      [1],
      [2],
      [3],
      [4],
      [5],
    ]);
  });

  it('orders by date, then time, then priority, then age', () => {
    const s = sections(
      [
        task({ id: 1, due: TODAY }),
        task({ id: 2, due: TODAY, dueTime: '15:00:00' }),
        task({ id: 3, due: TODAY, dueTime: '09:00:00' }),
        task({ id: 4, due: TODAY, priority: 3 }),
        task({ id: 5, due: TODAY, priority: 1 }),
        task({ id: 6, due: TODAY, priority: 1, createdAt: 50 }),
      ],
      TODAY,
      dayStart,
    );
    expect(s.today.map((t) => t.id)).toEqual([3, 2, 6, 5, 4, 1]);
  });
});

describe('offline queue', () => {
  const server = [task({ id: 1, title: 'a' }), task({ id: 2, title: 'b' })];

  it('shows queued changes on top of the server list', () => {
    const ops: Op[] = [
      { kind: 'add', tempId: -5, text: 'new one', at: 300 },
      { kind: 'complete', id: 1, done: true, at: 301 },
      { kind: 'delete', id: 2, at: 302 },
    ];
    const out = applyOps(server, ops);
    expect(out.map((t) => [t.id, t.title, t.done, t.pending ?? false])).toEqual([
      [1, 'a', true, true],
      [-5, 'new one', false, true],
    ]);
    expect(out[0].doneAt).toBe(301);
    expect(server[0].done).toBe(false); // the server copy isn't changed
  });

  it('points later changes at the real id once a task is created', () => {
    const ops: Op[] = [
      { kind: 'complete', id: -5, done: true, at: 1 },
      { kind: 'delete', id: 2, at: 2 },
    ];
    expect(remapId(ops, -5, 42)).toEqual([
      { kind: 'complete', id: 42, done: true, at: 1 },
      { kind: 'delete', id: 2, at: 2 },
    ]);
  });

  it('drops a task added and deleted while offline', () => {
    const ops: Op[] = [
      { kind: 'add', tempId: -5, text: 'oops', at: 1 },
      { kind: 'complete', id: -5, done: true, at: 2 },
      { kind: 'complete', id: 1, done: true, at: 3 },
      { kind: 'delete', id: -5, at: 4 },
    ];
    expect(compact(ops)).toEqual([{ kind: 'complete', id: 1, done: true, at: 3 }]);
  });
});
