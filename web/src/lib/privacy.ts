// Page-side helpers for streaming privacy mode. The server does the real redaction; these only
// cover the moment between "privacy turned on" and the redacted data arriving.
import type { Bootstrap, ManualMode, PrivacyInfo } from './api';

/**
 * Remove every non-public widget's data from a bootstrap, at once and without the server.
 * Used the instant privacy mode turns on, so nothing personal stays on screen (or in the
 * offline snapshot) while the redacted data is being fetched.
 */
export function stripPrivate(data: Bootstrap, privacy: PrivacyInfo): Bootstrap {
  const widgets = { ...data.widgets } as Record<string, Bootstrap['widgets'][keyof Bootstrap['widgets']]>;
  for (const [id, entry] of Object.entries(widgets)) {
    if (entry.privacy !== 'public') {
      widgets[id] = { ...entry, data: null, error: null, hidden: true };
    }
  }
  return { ...data, privacy, widgets: widgets as Bootstrap['widgets'] };
}

/** What the privacy button should switch to, given the current state. */
export function nextManualMode(p: PrivacyInfo): ManualMode {
  if (p.active) return p.reason === 'manual-on' ? 'auto' : 'off';
  return p.reason === 'manual-off' ? 'auto' : 'on';
}

export function describe(p: PrivacyInfo): string {
  switch (p.reason) {
    case 'profile-stream':
      return 'Streaming profile: always private. Change it under Settings → This Firefox profile.';
    case 'profile-everyday':
      return 'Off-stream profile: never private, even while you are live. Change it under Settings → This Firefox profile.';
    case 'manual-on':
      return 'Privacy mode is on (turned on by hand). Click to follow OBS again.';
    case 'manual-off':
      return 'Privacy mode is forced off. Click to follow OBS again.';
    case 'obs-live':
      return 'Privacy mode is on: OBS is live. Click to force it off.';
    case 'obs-unconfirmed':
      return 'Privacy mode is on: OBS was live and hasn\'t confirmed it stopped. Click to force it off.';
    default:
      return p.obs.enabled && !p.obs.connected
        ? `Privacy mode is off. OBS is not connected${p.obs.error ? ` (${p.obs.error})` : ''}. Click to turn it on.`
        : 'Privacy mode is off. Click to turn it on.';
  }
}
