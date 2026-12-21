# My New Tab

This is a personal project to add a more personalized new tab than Firefox's normal new tab. One of those
things I've always wanted to have, but going thru and writing all the API calls was a little too tedious.
Very good project for AI to tackle. Below is the AI generated README.

===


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
`$env:NEWTAB_CONFIG_DIR` does the same for `config.json` and `.env`, so saving settings doesn't touch your own.

## Layout and shortcuts

Columns are a fixed 420 px wide, up to 5 of them: 5 from a window about 2250 px wide (2 at half of a 2560 px
screen). Room left over goes to the sides, so cards never stretch. News is three columns wide. Each column
count keeps its own arrangement, so each window size you use can look different. Until you arrange one, cards
go wherever the columns are shortest, so short cards don't leave gaps.

To rearrange, click the layout button at the bottom right of the page (next to the gear) or press **E**. Drag a card to move
it, and drag its right edge to make it 1–3 columns wide. Changes save when you let go, and other open tabs pick
them up. **Reset to automatic** forgets the arrangement for the current column count. The bookmark groups share
one card, three columns wide by default, as one grid of icons.
While arranging, drag a bookmark's icon to put it somewhere else, including into another group: the group names
show then, with whether each is shown or hidden while you stream. Drag anywhere else on the card to move the card.

Keyboard shortcuts (press **?** for the list):

| Key | Does |
|---|---|
| / | Search the web |
| T | Add a task |
| 1 – 9 | Open a bookmark, counting across the groups from the left |
| E | Arrange cards, and drag bookmarks into a new order |
| R | Refresh everything now |
| S | Open settings |
| Alt+Shift+P | Privacy mode: on, automatic, off |
| Esc | Close the list, or stop arranging |

They work once the page has focus. A new tab starts with the address bar focused, so click the page first, or
press F6.

## Settings

The gear at the bottom right of the new tab (or Firefox's Add-ons page → My New Tab → Options) opens the settings page:

- **Secrets**: API keys and passwords (Twitch, OBS, YouTube, Todoist), saved in `.env`. The page only shows
  whether each one is set; values are never read back.
- **Everything else** in `config.json`: time zone, weather location (with a place search), search engine and
  your own bangs, bookmarks, news
  feeds, Twitch and YouTube channels, and privacy mode. Saving checks it first and says what's wrong if anything
  is. Sections without a form yet (tasks) can be edited as JSON under Advanced.

Changes apply at once, with no restart, and open new tabs reload by themselves. The first save creates
`config.json` from the example. Settings are hidden while privacy mode is on.

Editing `config.json` or `.env` by hand still works; restart the server afterwards.

## Search

The bar in the header searches your engine (Google unless you pick another under Settings → Search), or opens
what you typed if it looks like an address (`github.com`, `localhost:5199`). Ctrl+Enter or Alt+Enter opens the
result in a new tab.

Start or end a search with a **bang** to search another site instead: `!yt lofi`, `cats !w`, `!jisho 猫`. A bang
on its own opens that site. Type `!` to see the matching bangs, and Tab to complete one. Built in: `!g`, `!ddg`,
`!b`, `!brave`, `!sp`, `!kagi`, `!gi` (images), `!cal` (new Google Calendar event, the rest is its title), `!maps`, `!gt` (Translate), `!yt`, `!tw`, `!w`, `!wt`, `!r`,
`!gh`, `!so`, `!mdn`, `!npm`, `!pypi`, `!a`, `!imdb`, `!steam`, `!jisho`, `!deepl`. Add your own under Settings →
Search, with `%s` where the search goes. With DuckDuckGo as the engine, bangs this page doesn't know go to
DuckDuckGo, which knows thousands.

The page sends nothing as you type: there are no suggestions, so your searches only reach the site you search.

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

Pictures come from the feed when it has them. When it doesn't (NHK, Hacker News), the server reads each new story's
article page once for its preview image (`og:image`). Google News links are redirects with nothing to read, so
those stories show the source's first letter instead. The **All** tab mixes every tab's stories, newest first.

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
3. Paste the Client ID and the secret under **Settings → Secrets** (the gear on the new tab). They're saved in
   `.env` as `TWITCH_CLIENT_ID` and `TWITCH_CLIENT_SECRET` and used right away.

Live status is checked every 2 minutes. The **Live** card shows only who's live, as profile pictures in a thin
ring: Twitch purple for Twitch, YouTube red for YouTube. Hover one for the stream (game, viewers, uptime, title) and
click to open it. When nobody is live on either site the card says so, with links to your Twitch follows and YouTube
subscriptions. Names that aren't Twitch channels are listed in the card. On a narrow page (2 columns or fewer)
there's no Live card: whoever is live comes after the bookmarks instead.

## YouTube

There are two channel lists, under **Settings → YouTube** or `youtube` in `config.json`: `channels` for new
uploads and `liveChannels` to check for live streams. A channel can be in both. Handles (`@name`), channel IDs
(`UC…`) and pasted channel links all work:

```json
"youtube": {
  "channels": ["@SomeChannel", "UCxxxxxxxxxxxxxxxxxxxxxx"],
  "liveChannels": ["@SomeStreamer"],
  "recentHours": 48,
  "shorts": false
}
```

When a `liveChannels` channel is live it joins Twitch's on the **Live** card, with a red ring. The **YouTube** tab
of the News card has their **upcoming** streams in the next week, then **new uploads** from `channels` in the last
`recentHours` (48 by default). Shorts are left out unless `shorts` is true. It checks every 5 minutes.

New uploads work with no setup, from each channel's free RSS feed. Telling live and upcoming streams apart needs a
free YouTube Data API key:

1. In [Google Cloud Console](https://console.cloud.google.com/), make a project (any name) and turn on
   **YouTube Data API v3** under *APIs & Services → Library*.
2. Under *APIs & Services → Credentials*, choose *Create credentials → API key*. Restricting the key to
   YouTube Data API v3 is a good idea.
3. Paste it under **Settings → Secrets**. It's saved in `.env` as `YOUTUBE_API_KEY`.

The free quota is 10,000 units a day; this card uses about 1 unit every 5 minutes, because it never calls
YouTube's expensive search. Handles are looked up once and remembered for a week.

## Calendar

A strip under the clock shows seven days: the three before today, today in the middle, and the three after.
Today is three times as wide as the other days. All-day events are on its left. On its right is a timetable of the
day that you can scroll, opening an hour before now, with a line at the current time. Events that overlap sit side by
side, and events that are over fade. On a half-screen window the all-day events go above the timetable. Other days
list their events briefly, and the days before today are dimmed.

It reads your calendars' secret iCal addresses, so there's nothing to sign in to:

1. In Google Calendar, open **Settings**, pick your calendar under *Settings for my calendars*, and go to
   **Integrate calendar**.
2. Copy **Secret address in iCal format**, paste it under **Settings → Calendar → Your calendars** and click
   **Add**. Add more calendars the same way, one at a time; each gets its own colour. The × next to a calendar
   removes it.

Anyone with that address can read the calendar, so it's kept in `.env` like the other secrets, never in
`config.json`. Repeating events are expanded and times are shown in your time zone (`timezone` in `config.json`). It
checks every 10 minutes.

US public holidays are added by default, from Google's public holiday calendar. Turn them off with **Settings →
Calendar → Show US holidays** (`calendar.holidays` in `config.json`). They're public, so they stay on the strip while
you stream.

While you stream, each calendar is **Hidden** (the default), **Busy only** or **Shown**, chosen under **Settings →
Calendar → While you stream**. A "Streams" calendar can stay fully on screen, while a personal one shows only "Busy"
blocks at the right times, so viewers see you're booked but not what for. Hidden calendars' events, busy calendars'
titles and places, and the names of every calendar that isn't shown never leave the server. Today's box says how many
calendars are hidden.

## Anki

The Anki card shows the cards due today in Anki's colors (blue new, red learning, green review) and how many
you've reviewed today; click the totals to open AnkiWeb. It reads them from Anki desktop through the
[AnkiConnect](https://ankiweb.net/shared/info/2055492159) add-on, so Anki has to be running:

1. In Anki, *Tools → Add-ons → Get Add-ons…* and enter code `2055492159`. Restart Anki.
2. That's it. The server talks to AnkiConnect at `http://127.0.0.1:8765` itself, so the extension doesn't need
   to be allowed in AnkiConnect's settings.

Counts are read every 2 minutes. Every 20 minutes (`pollMinutes`) it first syncs Anki with AnkiWeb, so reviews
from your phone count. It never syncs while a review card is open in Anki, since that would pull you out of the
review. A failed sync shows as a warning on the card. No AnkiWeb password is stored here; Anki handles the sign-in.

**Reviewing on the card:** click **Review**. Decks go in the order in `config.json` → `anki.reviewOrder` (for example
`["Kaishi 1.5k", "kanjistudy", "mined"]`; empty means the card's order): each one until it's done, then the
next, without stopping. Edit it under **Settings → Advanced**. The card drives Anki desktop's own reviewer, so Anki
picks the cards and records your answers exactly as if you'd reviewed in Anki. Cards keep their note type's styling,
scaled down to fit, with images from your media folder. Click the card, then use **Space** to show the answer and
**1**–**4** (Again, Hard, Good, Easy) to answer; Space on the answer side means Good. The **×** stops reviewing and
returns Anki to its deck list, so syncing can carry on. Showing the answer shows it in Anki too, so Anki plays the readings as in a normal review (if
the deck plays audio automatically); the **▶** next to the deck name, or **R**, plays them again. Scripts in card
templates don't run, and
reviewing is off while privacy mode is on. If you answer in Anki itself meanwhile, the card notices and catches up
instead of answering the wrong card.

Under **Settings → Anki** you can turn syncing off, change how often it syncs, and pick which decks count. "All
decks" counts the top-level decks, which already include their subdecks. If Anki is closed, the card keeps showing
the last counts.

## Streaming privacy mode (OBS)

While you're live, the page hides personal information. Tasks and calendars not marked safe on stream are hidden, the weather
drops the city name, and only bookmark groups marked `"safeOnStream": true` stay visible. The server
leaves that data out of its responses, so it never reaches the page.

To connect OBS (once):

1. In OBS, open **Tools → WebSocket Server Settings** and tick **Enable WebSocket server**. The default port is 4455.
2. Click **Show Connect Info** and copy the server password.
3. Put it in `.env` as `OBS_WEBSOCKET_PASSWORD=...`, then restart the server.

Hover the shield button at the bottom right of the page to see OBS's connection status. Privacy mode turns
on as soon as a stream starts. Under `privacy` in `config.json` you can also make recording or the
virtual camera turn it on, and change each widget's level (`public`, `redact` or `hide`).

- **Manual override:** click the shield, or press Alt+Shift+P once the page has focus. The cycle is
  forced on → back to automatic → forced off. Starting a new stream cancels a forced off.
- **Failing safe:** if OBS disconnects mid-stream or the server restarts, privacy mode stays on until OBS
  confirms the stream has stopped. If OBS crashed during a stream, use the shield to turn it off.

### A separate Firefox profile for streaming

If you stream from one Firefox profile and browse in another, give each its own mode under
**Settings → This Firefox profile**. Each profile keeps its own choice:

- **Streaming profile:** always private, live or not, so there's nothing to forget. The Tasks card isn't on
  the page at all. The rest of Settings stays
  locked in this profile. Change settings from your other profile.
- **Off-stream profile:** never private, even while you're live, so your tasks and calendar stay visible on the
  screen that isn't captured.
- **Automatic** (the default): follows OBS and the shield, as described above.

It's one extension for both profiles. Each page tells the server its mode with every request, and the server
decides what to send. In a streaming or off-stream profile, the shield only shows the profile's state. Clicking it
would change privacy for your other profiles. Switching a profile's mode clears its offline copy of the page.

## Other devices on your network

Off unless `config.json` has `"lan": {"enabled": true}`; restart the server after changing it. The server then
listens on every network this PC is on (`"bind"`, default `0.0.0.0`), and Windows Firewall needs to let
`pythonw.exe` in (the "My New Tab (LAN)" rule).

Each device gets its own token:

```
.venv\Scripts\python -m server.clients add tablet --widget weather --widget calendar
.venv\Scripts\python -m server.clients list
.venv\Scripts\python -m server.clients remove tablet
```

The device sends it as `Authorization: Bearer <token>` (or `?token=`, which ends up in the server log). It can
only read, only the widgets it was given (none listed means all), and privacy mode follows its own `--profile`: `everyday` (the default) never hides anything, `auto` follows OBS, `stream` always hides.
`GET /api/client` returns everything it may see in one call. Clients are kept in `data/clients.json`
(git-ignored). Add `--origin http://IP:PORT` for a web page on another device that calls the server from script.

**Known gap, accepted:** the server treats a request as coming from this PC when its `Host` header is
`127.0.0.1:7777` or `localhost:7777`, and any device can write that header. So while LAN access is on, anything on
your network can skip the token and use the full local API: read tasks, calendar and bookmarks, change settings,
overwrite (not read) secrets, and switch privacy mode. Secret values are never returned. The fix, if it's ever
needed, is to check the connection's real address (`request.client.host` is 127.0.0.1 or ::1) as well.

## Start the server at login

```powershell
.\scripts\install-autostart.ps1
```

This registers a hidden Task Scheduler task for your user, so the server runs without a terminal window.
Logs go to `data\server.log`. To remove it, run `.\scripts\install-autostart.ps1 -Uninstall`.

It also registers a small helper with Firefox, so when the server is off the new tab (and the settings page)
show a **Start server** button next to the "Offline" badge. The button asks the helper to run the scheduled task,
then the page reconnects by itself. Firefox only lets the My New Tab extension use the helper, and the helper can
only start the server. The button only appears in the installed extension, not on the `npx vite` dev page.

To stop the server, end the task: `Stop-ScheduledTask -TaskName 'MyNewTab Server'`. During development,
stop the task before running `.venv\Scripts\python -m server` in a terminal, since both use port 7777.

## Install the extension in your everyday Firefox

Release Firefox only keeps signed extensions. Signing is free and private ("unlisted"):

1. Create AMO API credentials at https://addons.mozilla.org/developers/addon/api/key/ (needs a Firefox account).
2. Paste the JWT issuer and JWT secret under **Settings → Secrets → Firefox signing**. They're saved in `.env` as
   `WEB_EXT_API_KEY` and `WEB_EXT_API_SECRET`.
3. Build and sign:
   ```powershell
   npm run release
   ```
   This bumps the patch version in `extension/manifest.json` (Mozilla signs each version once), builds the page
   and signs it. If signing fails, fix the problem and run `.\scripts\release.ps1 -NoBump`.
4. Open the `.xpi` file that appears in `web-ext-artifacts/` with Firefox (drag it onto a window) and confirm.
5. When you open a new tab, Firefox asks whether to keep the extension's new-tab page. Choose **Keep changes**.

To update later, run `npm run release` again and open the new `.xpi`. Firefox keeps your saved data.

## Adding a widget

1. `server/widgets/<name>.py`: a `Widget` subclass with `id`, `ttl`, `model` and `async fetch()`.
   Copy `bookmarks.py` as a template, and register the new widget in `server/widgets/__init__.py`.
   Set `privacy` to `"public"`, `"redact"` (and write `redact()`) or `"hide"` (the default) for streaming.
2. `npm run gen:types`.
3. `web/src/widgets/<Name>.svelte`: renders `entry.data`, typed as `Widgets['<name>']`. Then add it to `App.svelte`:
   its id in `ids` (and `TITLES`, plus `SPANS` if it should start wider), and a branch in the `card` snippet.
