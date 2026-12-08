// Keeps the last data the server sent, so the page can draw it instantly and work while offline.
// Uses the extension's storage when running as the new tab, and localStorage under the dev server.

const hasExtensionStorage = typeof browser !== 'undefined' && !!browser?.storage?.local;

export async function load<T>(key: string): Promise<T | null> {
  try {
    if (hasExtensionStorage) {
      const items = await browser!.storage.local.get(key);
      return (items[key] as T) ?? null;
    }
    const raw = localStorage.getItem(key);
    return raw ? (JSON.parse(raw) as T) : null;
  } catch {
    return null;
  }
}

export async function save<T>(key: string, value: T): Promise<void> {
  try {
    if (hasExtensionStorage) await browser!.storage.local.set({ [key]: value });
    else localStorage.setItem(key, JSON.stringify(value));
  } catch {
    // Storage full or unavailable: the page still works, it just won't have an offline copy.
  }
}
