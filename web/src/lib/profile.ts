// This Firefox profile's mode, kept in the profile itself (localStorage), so each profile can have its own:
//   auto: privacy mode follows OBS and the shield button (the default)
//   stream: always private, for the profile you stream from
//   everyday: never private, for a profile that never appears on stream
// It goes with every request to the server, which decides what to send (see server/privacy.py).
import { save } from './storage';

export type ProfileMode = 'auto' | 'stream' | 'everyday';
export const PROFILE_KEY = 'profile-mode';
const SNAPSHOT_KEY = 'bootstrap-snapshot'; // the offline copy in connection.svelte.ts

export function profileMode(): ProfileMode {
  try {
    const v = localStorage.getItem(PROFILE_KEY);
    return v === 'stream' || v === 'everyday' ? v : 'auto';
  } catch {
    return 'auto';
  }
}

/** Switch modes. The offline copy is dropped: it may hold data this profile mustn't show any more. */
export async function setProfileMode(mode: ProfileMode): Promise<void> {
  await save(SNAPSHOT_KEY, null);
  if (mode === 'auto') localStorage.removeItem(PROFILE_KEY);
  else localStorage.setItem(PROFILE_KEY, mode);
}

/** Headers that tell the server this profile's mode. None for "auto", so plain requests need no CORS preflight. */
export function profileHeaders(): Record<string, string> {
  const mode = profileMode();
  return mode === 'auto' ? {} : { 'X-Profile': mode };
}
