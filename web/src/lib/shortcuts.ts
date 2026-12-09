// Keyboard shortcuts for the new tab. They work once the page has focus: on a fresh new tab Firefox focuses the
// address bar first, so click the page (or press F6) before using them.

export type Shortcut = { keys: string; does: string };

export const SHORTCUTS: Shortcut[] = [
  { keys: '/', does: 'Search the web (!yt, !w… for other sites)' },
  { keys: 'T', does: 'Add a task' },
  { keys: '1 – 9', does: 'Open a bookmark, counting across the groups' },
  { keys: 'E', does: 'Arrange cards and reorder bookmarks' },
  { keys: 'R', does: 'Refresh everything now' },
  { keys: 'S', does: 'Open settings' },
  { keys: 'Alt + Shift + P', does: 'Privacy mode: on, automatic, off' },
  { keys: '?', does: 'Show these shortcuts' },
  { keys: 'Esc', does: 'Close this, or stop arranging' },
];

export type Action = 'search' | 'task' | 'arrange' | 'refresh' | 'settings' | 'help' | 'escape' | { bookmark: number };

/** True while typing somewhere, when plain letter keys must be left alone. */
export function typing(target: EventTarget | null): boolean {
  const el = target as HTMLElement | null;
  if (!el || !el.tagName) return false;
  return el.isContentEditable || ['INPUT', 'TEXTAREA', 'SELECT'].includes(el.tagName);
}

/** What a key press asks for, if anything. */
export function actionFor(e: Pick<KeyboardEvent, 'key' | 'ctrlKey' | 'metaKey' | 'altKey' | 'target'>): Action | null {
  if (e.key === 'Escape') return 'escape';
  if (e.ctrlKey || e.metaKey || e.altKey || typing(e.target)) return null;
  if (e.key >= '1' && e.key <= '9' && e.key.length === 1) return { bookmark: Number(e.key) };
  switch (e.key.toLowerCase()) {
    case '/':
      return 'search';
    case 't':
      return 'task';
    case 'e':
      return 'arrange';
    case 'r':
      return 'refresh';
    case 's':
      return 'settings';
    case '?':
      return 'help';
  }
  return null;
}
