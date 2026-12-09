// Starting the server from the page, through the native-messaging helper that install-autostart.ps1 registers
// (scripts/native_host.py). Only possible inside the extension: a normal web page can't start programs.

const HOST = 'my_new_tab';

type Reply = { ok: boolean; state?: 'running' | 'starting' | 'stopped'; error?: string };

/** Whether this page can ask for the server to be started at all. */
export function canStartServer(): boolean {
  return typeof browser !== 'undefined' && typeof browser?.runtime?.sendNativeMessage === 'function';
}

/** Ask the helper to start the server. Resolves when it has been told to start (not when it's ready). */
export async function startServer(): Promise<void> {
  let reply: Reply;
  try {
    reply = (await browser!.runtime!.sendNativeMessage!(HOST, { action: 'start' })) as Reply;
  } catch (e) {
    const msg = e instanceof Error ? e.message : String(e);
    if (/no such native application|not found/i.test(msg)) {
      throw new Error('The start helper isn\'t installed: run scripts\install-autostart.ps1 once');
    }
    throw new Error(msg);
  }
  if (!reply?.ok) throw new Error(reply?.error ?? "The helper couldn't start the server");
}
