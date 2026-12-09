# My New Tab

A personal Firefox new-tab dashboard. A small Python server on this PC gathers data such as weather, news,
streams, tasks and Anki reviews. A Svelte page, packaged as a Firefox extension, shows that data.
The page loads from disk instantly and keeps working with saved data when the server is off.
See [PLAN.md](PLAN.md) for the full design and roadmap.

```
server/      Python (FastAPI) API on http://127.0.0.1:7777
web/         Svelte + TypeScript source of the page
extension/   Firefox extension; `npm run build` puts the page in extension/dist/
scripts/     Windows helpers (autostart)
tests/       Python tests (frontend tests sit next to their code in web/src)
```

## Setup (once)

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
npm install
npm run build
```

To use your own settings, copy `config.example.json` to `config.json` and edit it. Until then, the example is used.
Secrets for later phases go in `.env`. Copy `.env.example` to get started.

## Day to day

| Task | Command |
|---|---|
| Run the server | `.venv\Scripts\python -m server` (add `--reload` to restart on code changes; on Windows it sometimes hangs mid-reload, so restart it by hand) |
| Try the extension in a temporary Firefox profile, rebuilding on change | `npm run dev` |
| Work on the page in a normal browser tab (http://localhost:5199) | `npx vite` |
| Regenerate TypeScript types after changing a widget's Python model | `npm run gen:types` |
| Tests | `.venv\Scripts\python -m pytest` and `npm test` |
| Type-check the page | `npm run check` |
| Lint the extension | `npm run ext:lint` |

API docs are at http://127.0.0.1:7777/docs while the server runs.

To try things without touching your real data, point the server at a scratch database:
`$env:NEWTAB_DB = "$env:TEMP\newtab-try.db"; .venv\Scripts\python -m server`.

## Tasks

Type a task into the box at the top of the Tasks card and press Enter. While you type, it shows what it understood.

| You type | You get |
|---|---|
| `dentist fri 3pm !1` | "dentist", this Friday at 3 PM, top priority (`!1` to `!3`) |
| `call mom tonight` | today at 8 PM |
| `pay rent the 1st every month` | the 1st of next month, repeating monthly |
| `water plants every friday` | Fridays, weekly |
| `renew passport` | no date |

Dates: `today`, `tomorrow`, weekdays (`fri`, `next monday`), `in 3 days`, `dec 20`, `12/20`, `2027-01-04`.
Times: `3pm`, `3:30pm`, `15:00`, `noon`, `at 5` (1 to 7 mean PM), `in 2 hours`. Repeats: `every day`,
`every weekday`, `every week`, `every month`, `every year`, `every <weekday>`.

Ticking off a repeating task creates the next one, counted from its due date. Hover a task to snooze or edit it
(or double-click the title); deleting can be undone for a few seconds. Adding, ticking and deleting also
work while the server is off: the changes are kept and sent when it's back. Tasks are hidden, and the task
API is locked, while privacy mode is on.

## News

Feeds are set under `news` in `config.json`: each tab has a name and a list of feeds.

```json
"news": {
  "tabs": [
    { "name": "Games", "feeds": [{ "name": "Rock Paper Shotgun", "url": "https://www.rockpapershotgun.com/feed" }] }
  ],
  "maxPerTab": 60,
  "maxAgeDays": 14
}
```

Any RSS or Atom feed works. Feeds are checked every 15 minutes. Opening a story marks it read; read
stories fade. If a site is down, its last stories stay and the card says which feed couldn't be reached.

## Twitch

List the channels you follow under `twitch` in `config.json`, by login name (the part after `twitch.tv/`):

```json
"twitch": { "channels": ["some_streamer", "another_one"] }
```

The server needs a Twitch app to ask who's live, but no Twitch login:

1. Go to [dev.twitch.tv/console/apps](https://dev.twitch.tv/console/apps) and register an application.
   Any name works. For the OAuth redirect URL use `http://localhost:7777/api/twitch/callback`, and pick any
   category. Nothing uses it today; it's this server's own port, so a Twitch login could be added later without
   changing the app.
2. Make a new client secret.
3. Put the Client ID and the secret in `.env` as `TWITCH_CLIENT_ID` and `TWITCH_CLIENT_SECRET`, then restart the server.

Live status is checked every 2 minutes. Live channels show a preview frame, title, game, viewers and
uptime; offline ones are small chips underneath. Names that aren't Twitch channels are listed in the card.

## Streaming privacy mode (OBS)

While you're live, the page hides personal information. Tasks and the calendar are hidden, the weather
drops the city name, and only bookmark groups marked `"safeOnStream": true` stay visible. The server
leaves that data out of its responses, so it never reaches the page.

To connect OBS (once):

1. In OBS, open **Tools → WebSocket Server Settings** and tick **Enable WebSocket server**. The default port is 4455.
2. Click **Show Connect Info** and copy the server password.
3. Put it in `.env` as `OBS_WEBSOCKET_PASSWORD=...`, then restart the server.

Hover the shield button at the top right of the page to see OBS's connection status. Privacy mode turns
on as soon as a stream starts. Under `privacy` in `config.json` you can also make recording or the
virtual camera turn it on, and change each widget's level (`public`, `redact` or `hide`).

- **Manual override:** click the shield, or press Alt+Shift+P once the page has focus. The cycle is
  forced on → back to automatic → forced off. Starting a new stream cancels a forced off.
- **Failing safe:** if OBS disconnects mid-stream or the server restarts, privacy mode stays on until OBS
  confirms the stream has stopped. If OBS crashed during a stream, use the shield to turn it off.

## Start the server at login

```powershell
.\scripts\install-autostart.ps1
```

This registers a hidden Task Scheduler task for your user. Logs go to `data\server.log`.
To remove it, run `.\scripts\install-autostart.ps1 -Uninstall`.

## Install the extension in your everyday Firefox

Release Firefox only keeps signed extensions. Signing is free and private ("unlisted"):

1. Create AMO API credentials at https://addons.mozilla.org/developers/addon/api/key/ (needs a Firefox account).
2. Put them in `.env` as `WEB_EXT_API_KEY` and `WEB_EXT_API_SECRET`. Then load them into the shell and sign:
   ```powershell
   Get-Content .env | Where-Object { $_ -match '^WEB_EXT_' } | ForEach-Object { $k, $v = $_ -split '=', 2; Set-Item "env:$k" $v }
   npm run build; npm run ext:sign
   ```
3. Open the `.xpi` file that appears in `web-ext-artifacts/` with Firefox and confirm the install.
4. When you open a new tab, Firefox asks whether to keep the extension's new-tab page. Choose **Keep changes**.

Bump `version` in `extension/manifest.json` before each new signed build.

## Adding a widget

1. `server/widgets/<name>.py`: a `Widget` subclass with `id`, `ttl`, `model` and `async fetch()`.
   Copy `bookmarks.py` as a template, and register the new widget in `server/widgets/__init__.py`.
   Set `privacy` to `"public"`, `"redact"` (and write `redact()`) or `"hide"` (the default) for streaming.
2. `npm run gen:types`.
3. `web/src/widgets/<Name>.svelte`: renders `entry.data`, typed as `Widgets['<name>']`. Then place it in `App.svelte`.
