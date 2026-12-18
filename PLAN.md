# My New Tab: Project Plan

A self-hosted, locally served Firefox new-tab page: a dashboard of widgets for tasks and reminders,
clock and weather, bookmarks, news, live Twitch and YouTube channels, Anki reviews, and more.

---

## 0. Decisions made

| Topic | Decision |
|---|---|
| Browser | **Firefox only** |
| Backend | **Python 3.14** (already installed) with FastAPI. Chosen because Python is the language you know. See §3 for the trade-offs. |
| Frontend | **Svelte 5 + TypeScript + Vite.** Svelte compiles to a tiny bundle with no framework running in the page, so it loads fast. The built page ships *inside* the Firefox extension, so it opens instantly from disk (see §2). Node tooling is fine. |
| Fallback | When the server is down, the dashboard **keeps working** with the clock, bookmarks and last saved data, plus an "offline" badge (see §2.1). |
| Weather | **Seattle** (47.6062, -122.3321, America/Los_Angeles), **°F**, mph, inches |
| News | Rock Paper Shotgun, PC Gamer, Automaton (English), Slate. All four RSS feeds checked and working. More to be added later. |
| Tasks | **A basic local task list**, plus **two-way sync with an outside app**. Which app is still undecided (see §4.3). |
| Anki | **Show the number of cards due for review**, via the **AnkiConnect** add-on. Anki desktop is usually running (see §4.8). |
| YouTube | **Hand-picked channel list** in config. No OAuth, no Takeout import. |
| Twitch | **Hand-picked channel list** in config. No user login needed. |
| Look | **Dark theme** by default. Visual details to be decided later. |
| Streaming privacy | **Connect to OBS over its WebSocket.** While you're streaming, the page switches to a *privacy mode* that hides personal information such as tasks and calendar (see §2.2). |

---

## 1. Goals

- **Fast:** the page shows something in under 200 ms. Cached data appears at once and fresh data loads in after.
- **Private:** everything runs on `localhost`. API keys and tokens stay on the server and never reach the browser.
- **Config-driven:** add a feed, bookmark or channel by editing one file or using the in-page settings, not by changing code.
- **Modular widgets:** each widget is a self-contained module, so adding a new one ("and more") is cheap.
- **Low maintenance:** starts at login and needs no cloud account, Docker or database server.

## 2. Architecture

```
┌───────────────────────────────┐      ┌───────────────────────────────────────────┐
│ Firefox                       │      │ Local server (Python, 127.0.0.1:7777)     │
│                               │      │                                           │
│  Extension (signed, unlisted) │      │  /api/bootstrap → all cached data at once │
│  chrome_url_overrides.newtab  │─────▶│  /api/weather  → Open-Meteo     ┐         │
│  → bundled Svelte page        │ JSON │  /api/news     → RSS feeds      │ cache   │
│    (loads from disk, ~0 ms)   │◀─────│  /api/twitch   → Twitch Helix   │ layer   │
│  Last data kept in            │      │  /api/youtube  → YT RSS + API   │ (TTL)   │
│  browser.storage for instant  │      │  /api/anki     → AnkiConnect    │         │
│  first paint                  │      │  /api/tasks    ↔ sync adapter   ┘         │
│  Server down → offline mode   │      │  SQLite (sqlite3) + config.json           │
│  with saved data              │ SSE  │                                           │
│  Privacy mode ◀───────────────│◀─────│  /api/events ◀── OBS WebSocket client ────┼──▶ OBS Studio
│  (instant switch)             │      │                  (stream state)           │    127.0.0.1:4455
└───────────────────────────────┘      └───────────────────────────────────────────┘
```

**Why a local server rather than a pure static page?**
- The browser can't fetch RSS feeds or most APIs directly because of CORS. The server proxies them.
- Twitch, YouTube and task-app tokens are secrets, which shouldn't live in browser JS.
- The server caches responses, which keeps API quota use low and makes new tabs load instantly.
- Tasks persist in a real database, not in fragile `localStorage`.

**Why the extension (Firefox)?** Firefox removed the setting for pointing the new tab at a URL
(`browser.newtab.url`) years ago. The supported way is an extension that uses `chrome_url_overrides.newtab`.
The extension carries the **whole frontend inside it**, rather than redirecting to localhost. This means:
- The page loads from disk instantly, and the address bar stays empty and focused, ready to type.
- It shows the last data it saved (in `browser.storage.local`) right away, then asks the server for fresh data.
- The extension needs `host_permissions` for `http://127.0.0.1:7777/*` only.

**Installing in release Firefox:** release Firefox only keeps signed extensions installed. Unsigned ones
disappear on restart. The plan is to sign it **free, as unlisted** through Mozilla's add-ons site (AMO), using
Mozilla's `web-ext sign` tool. Unlisted means it isn't public, and signing is automatic, usually within minutes.
This needs a free Firefox Account and an AMO API key, both set up once by you. During development,
`web-ext run` opens a temporary Firefox profile and reloads on every change, alongside Vite's watch build.
Node (already installed) is used only for the frontend tooling: Vite, Svelte, TypeScript and `web-ext`.

### 2.1 Fallback when the server is down

The dashboard itself is the fallback, because the page loads from the extension rather than from the server:
- The clock, date and bookmarks need no server, so they always work.
- Every other widget shows its **last saved data** from `browser.storage.local`, marked with how old it is.
- An "offline" badge shows, and the page retries the server every few seconds, then fills in fresh data when it answers.
- Adding tasks while offline is queued and sent once the server is back.

(Handing the tab back to Firefox's built-in new tab isn't possible. Firefox blocks extensions from opening
`about:newtab`; see [Mozilla bug 1420405](https://bugzilla.mozilla.org/show_bug.cgi?id=1420405).)

### 2.2 Streaming privacy mode (OBS)

When you go live, any new tab that's on stream must not show personal information.

**How the server knows you're streaming**
- OBS Studio (version 28 and later) has a **built-in WebSocket server** (protocol v5, default `127.0.0.1:4455`,
  password-protected). Turn it on once in OBS under *Tools → WebSocket Server Settings*.
- The Python server keeps a connection open to it (`server/obs.py`, a small v5 client on the `websockets` library). On connect it asks
  for the current state (`GetStreamStatus`, `GetRecordStatus`), then listens for change events
  (`StreamStateChanged`, `RecordStateChanged`). It reconnects automatically when OBS is restarted.
- **Triggers** are configurable: streaming (default), and optionally recording or the virtual camera.
  Privacy mode turns on as the stream *starts*, not after it's fully live, so the first frames are already safe.
- **Manual override:** a toggle on the page and a keyboard shortcut to force privacy mode on or off. This is
  for screen-sharing in a call, for example, or for streaming from something other than OBS.

**How the page switches instantly**
- The page keeps a lightweight **Server-Sent Events** connection (`/api/events`) to the server, and the server
  pushes `privacy: on/off` the moment OBS reports a change. Every open new tab switches within a fraction of a
  second, with no reload and no waiting for the next poll.
- The current privacy state is also part of `/api/bootstrap`, so a freshly opened tab starts in the right mode
  before anything renders.

**What changes in privacy mode**
- Each widget declares a **privacy level** in its contract (§5):
  - `public`: shown as normal. Examples: clock, news, Twitch and YouTube lists.
  - `redact`: shown, but personal details are removed. Examples: weather without the city name; Anki totals
    without deck names.
  - `hide`: replaced by a neutral placeholder card, or dropped from the layout. Examples: tasks and reminders,
    the calendar, notes, and bookmarks (unless a group is marked safe).
- What counts as personal can be overridden per widget, and per bookmark group, in `config.json`.
- **The data never leaves the server.** In privacy mode the server leaves hidden and redacted fields out of its
  responses, rather than sending them and relying on the page to hide them. Nothing sensitive is then in the page,
  its developer tools, or the offline snapshot.
- A small, subtle "privacy mode" indicator shows, which can itself be hidden for a clean on-stream look.

**Failing safe**
- If the page can't reach the server, it uses the privacy state it last saw. If the last state was "streaming",
  the offline snapshot stays redacted until the server confirms otherwise.
- If the OBS connection drops *while streaming*, privacy mode stays on until OBS reconnects and reports the stream
  has stopped. A dropped connection never counts as "not streaming".
- When privacy mode turns on, the page also clears any unredacted offline snapshot, so a later offline tab can't show it.

## 3. Tech stack

### 3.1 Python backend: trade-offs

Swapping to Python has **no meaningful downside** for this project:
- **Speed:** both are far faster than the network calls they wait on. The page speed comes from caching and the
  extension, not the server language.
- **Memory:** Python uses slightly more RAM, roughly 50–80 MB against 40–60 MB for Node. That doesn't matter on a desktop.
- **Two languages:** the project mixes Python (server) and TypeScript (page) instead of being all-TypeScript.
  The cost is that the shapes of the API's data are defined twice. FastAPI publishes an OpenAPI schema, and
  `openapi-typescript` generates the frontend's TypeScript types from it, so the two sides stay in step automatically.
- **Upsides of Python:** it's the language you know, so you can maintain and extend the project yourself.
  `feedparser` is the most robust RSS library in any language, and Python has good libraries for the task apps.
  Anki itself is written in Python.

### 3.2 Stack

| Layer | Choice | Notes |
|---|---|---|
| Runtime | Python 3.14 (installed), standard `venv` + `pip` | Dependencies in `pyproject.toml`; uv can be adopted later if wanted |
| Web server | **FastAPI** + Uvicorn | Async, automatic API docs at `/docs`, which helps with debugging |
| HTTP client | `httpx` (async) | Fetches all sources in parallel with timeouts |
| Scheduling | `asyncio` background tasks (or APScheduler) | Polls Twitch, YouTube, news, Anki and task sync |
| Storage | `sqlite3` (standard library) | Tasks, cache, layout and tokens |
| Config | `config.json` validated by **pydantic** + `.env` for secrets | `.env` is git-ignored |
| RSS | `feedparser` | Also handles YouTube channel feeds |
| Natural-language dates | our own parser (`server/quickadd.py`) | For quick-adding tasks, e.g. "dentist fri 3pm". `dateparser` was tried and dropped: it misread too many everyday phrases |
| Notifications (optional) | `win11toast` | Windows toast notifications for due tasks |
| Frontend | **Svelte 5 + TypeScript**, built with **Vite** into `extension/dist/` | Small compiled bundle with no framework runtime in the page |
| API types | `openapi-typescript` | Generates TypeScript types from FastAPI's schema |
| Layout | CSS Grid, optional `gridstack.js` for drag/resize | Layout saved to the server |
| Extension tooling | `web-ext` (Mozilla) | `run` for development with live reload, `sign` for the signed unlisted build |
| Autostart | Windows Task Scheduler runs the server hidden at logon | One-time PowerShell setup script |
| Tests | `pytest` + `respx` (server), Vitest (frontend) | Fixture-based mocks of each API |

## 4. Widgets and data sources

### 4.1 Clock, date and greeting
- Entirely client-side. 12/24-hour toggle and optional secondary time zones.
- Optional: sunrise and sunset times (free from Open-Meteo).

### 4.2 Weather
- **Open-Meteo** API: free with no API key. Current conditions, hourly and 7-day forecast.
- Location: **Seattle** (47.6062, -122.3321), set in `config.json`. Units: `temperature_unit=fahrenheit`,
  `wind_speed_unit=mph`, `precipitation_unit=inch`, `timezone=America/Los_Angeles`.
- Show the chance of rain prominently, since it's Seattle.
- Cache for 15 minutes. Icons from a weather icon set such as Meteocons.

### 4.3 Tasks and reminders
One widget with two kinds of lists:
- **Local list:** simple tasks that live only in SQLite and never sync. It's quick to use for small things
  ("take out recycling") and works even with no sync app set up.
- **Synced lists:** tasks from the outside app, with two-way sync.

Details:
- Fields: title, notes, due date and time (optional), recurrence, done, priority, and list (`local` or a synced list).
- Quick-add box with natural-language dates ("dentist fri 3pm !1", "vitamins every day"), read by our own parser
  in `server/quickadd.py`. New tasks go to the local
  list unless you pick a synced list, for example with a `#todoist` tag or a dropdown.
- Views: overdue (highlighted), today, upcoming, no due date. Check off, snooze or edit inline.
- Offline: adding, ticking and deleting are queued in browser storage and sent when the server is back.
  Editing and snoozing need the server.
- **Sync:** SQLite keeps a copy of synced tasks, so the page is fast and works offline. A sync adapter pushes local
  changes and pulls remote ones every few minutes. Conflicts are settled by "last edit wins", using each item's updated time.
- Adapter interface: `list_changes(since)`, `create`, `update`, `complete`, `delete`. Each synced task records its remote ID.
- Optional: Windows toast notifications when a task is due.

**Choosing a sync app.** Pick the one whose phone app you'd actually use:

| App | API | Due *times*? | Recurrence | Auth | Notes |
|---|---|---|---|---|---|
| **Todoist** | REST and Sync API, excellent; official Python SDK | ✅ | ✅ natural language | Personal API token (simple) | Easiest to build. Free plan is fine. |
| **Microsoft To Do** | Microsoft Graph `todo` API | ✅ | ✅ | OAuth (Azure app registration) | Free. Built into Windows and Outlook. |
| **TickTick** | Open API (somewhat limited) | ✅ | ✅ | OAuth | Popular. The API is less mature. |
| **Google Tasks** | Tasks API | ❌ date only | ❌ not through the API | OAuth (Google Cloud) | Weakest fit for timed reminders. |
| **CalDAV (VTODO)** | Standard protocol (`caldav` Python library) | ✅ | ✅ | Username + app password | Works with Nextcloud, Fastmail, Synology and others. |
| Apple Reminders | No public API | — | — | — | Not practical from Windows. |

Recommendation: **Todoist** if you have no existing preference (simplest and most reliable), or
**Microsoft To Do** if you already live in Outlook or Windows. Build order: the local list first (Phase 2),
then the chosen sync adapter (Phase 2b). More than one adapter can be added later.

### 4.4 Bookmarks
- Groups of tiles (icon + name), with favicons fetched and cached by the server.
- Source A: manual list in `config.json` or the settings UI.
- Source B (optional): show a chosen **Firefox bookmarks folder** live, using the extension's `browser.bookmarks`
  API (needs the `bookmarks` permission). Edits you make in Firefox then show up on the page automatically.
- Keyboard: `/` focuses search, and number keys open tiles.

### 4.5 News
- Starting feeds (all checked on 2026-12-08):
  - Rock Paper Shotgun: `https://www.rockpapershotgun.com/feed`
  - PC Gamer: `https://www.pcgamer.com/rss/`
  - Automaton (English): `https://automaton-media.com/en/feed/`
  - Slate: `https://slate.com/feeds/all.rss`
- Suggested tabs: **Games** (RPS, PC Gamer, Automaton) and **General** (Slate). Adding a source means one line in config.
- Feeds parsed on the server with `feedparser`, merged, de-duplicated and sorted by date.
- Possible extra adapters later: Hacker News, Reddit.
- Each item shows a headline, source, relative time and thumbnail if available. "Read" state is stored
  on the server (SQLite) and forgotten after 90 days.
- Thumbnails go through the server (`/api/news/image/<id>`): the extension page may only load images
  from it, and the news sites don't see each new tab. Known CDNs are asked for a 480 px copy.
- A feed that fails keeps showing its last good stories; the card names the feeds that couldn't be reached.
- Cache for 10–15 minutes per feed, fetched in parallel with per-feed timeouts so one slow feed doesn't block the rest.

### 4.6 Twitch: live status for a hand-picked list
- Channels are listed by login name in `config.json`.
- A hand-picked list means **no user login is needed**. Register a free app at dev.twitch.tv, and the server gets an
  *app access token* (client credentials) on its own.
- `GET /helix/streams?user_login=a&user_login=b…` (up to 100 per call) returns whichever are live.
  Show the thumbnail, title, game, viewer count and uptime. Offline channels are shown dimmed or collapsed.
- Poll every 2 minutes on the server. Clicking a channel opens twitch.tv/<name>.

### 4.7 YouTube: live and recent from a hand-picked list
- Channels are listed in `config.json` by handle (`@name`). The server turns each handle into a channel ID once,
  using `channels.list?forHandle=` (1 quota unit), and caches the result.
- **Quota-cheap strategy:** never use `search.list`, which costs 100 units per call.
  1. Fetch each channel's free RSS feed (`youtube.com/feeds/videos.xml?channel_id=…`) for its latest videos.
  2. Batch the new video IDs into `videos.list` (1 unit per 50 IDs) to read `liveBroadcastContent` and
     `liveStreamingDetails`, which separate **live now**, **upcoming** and regular uploads.
- Sections: "Live now", "Upcoming", "New uploads (last 48 h)". Requires an API key from Google Cloud Console (free tier).
- Built: without a key it still shows new uploads (handles resolved from the channel page, no live detection).
  Channel IDs and URLs work as well as handles. Shorts are hidden unless `youtube.shorts` is on.

### 4.8 Anki: cards due
Shows the total due today (new, learning and review, in Anki's own colors) with a per-deck breakdown.
Clicking it opens AnkiWeb or the Anki app.

**Source: the AnkiConnect add-on** in Anki desktop, which is usually running on this PC. AnkiWeb itself has no
public API.
- AnkiConnect exposes a local API at `127.0.0.1:8765`. The server calls `sync`, so reviews done on your phone
  are included, then reads the per-deck due counts (`deckNamesAndIds` and `getDeckStats`).
- Polls every 15–30 minutes to be gentle on AnkiWeb, plus a manual refresh button.
- No AnkiWeb password is stored by this project. Anki desktop handles the sign-in.
- If Anki is closed, the widget shows the last known count with an "as of" time.
- One-time setup: install AnkiConnect from Anki's add-on menu. If Anki's request filter needs it, allow the extension's origin.
- Built: counts every 2 minutes, AnkiWeb sync every `pollMinutes`, skipped while a review card is open (it
  would interrupt you). "Sync now" button; clicking a deck opens it in Anki. Optional `ANKICONNECT_API_KEY`.
- (Dropped option: syncing with AnkiWeb directly through the `anki` Python library. Recent reports say scripted
  logins are blocked and sync is buggy.)

### 4.9 "And more": backlog ideas
- ✅ Search bar: pick an engine, with `!bang` shortcuts (built: header, between the clock and the weather).
- ✅ Calendar: read-only from secret iCal addresses (Google or Outlook), as a strip of seven days under the header (three either side of today) with
  today three times as wide (built on `feature/week-calendar`).
- Quick notes / scratchpad: autosaved markdown.
- Daily background image (Bing image of the day, Unsplash, or a local folder), with a blur and dim overlay.
- Stocks or crypto watchlist (read-only quotes).
- GitHub notifications and PR reviews.
- Spotify "now playing" with playback controls.
- System stats for this PC (CPU, RAM, disk) via `psutil`.
- Package tracking, sports scores, quote of the day.

## 5. Widget contract (how "more" stays cheap)

Every widget has a Python half and a Svelte half:

```
server/widgets/<name>.py          → class Widget: id, ttl, async def fetch(config, ctx) -> Model
                                    (a pydantic model; the returned data is cached by the core)
                                    + a pydantic model for its config section and defaults
                                    + privacy: "public" | "redact" | "hide"   (see §2.2)
                                    + def redact(data) -> Model                (for "redact" widgets)
web/src/widgets/<Name>.svelte     → renders the data; receives { data, config, refresh }
                                    (TypeScript types generated from the pydantic models)
```

The core handles caching, serving stale data while refreshing, errors (each widget fails on its own), polling,
and layout placement. Adding a widget means adding these files and one entry in `config.json`.

## 6. Proposed folder layout

```
my-new-tab/
  server/            Python package: app.py (FastAPI), cache.py, db.py, scheduler.py, config.py
    privacy.py       privacy state, OBS WebSocket client, SSE event stream
    widgets/         one .py file per widget
    sync/            task-sync adapters (todoist.py, mstodo.py, …)
  web/               Svelte + TypeScript source (Vite project)
    src/widgets/     one .svelte component per widget
    src/lib/         API client, generated types, offline storage
  extension/         Firefox manifest.json; Vite builds web/ into extension/dist/
  scripts/           install-autostart.ps1, sign-extension.ps1
  tests/
  pyproject.toml     Python dependencies
  package.json       Node dependencies (Vite, Svelte, TypeScript, web-ext)
  config.example.json
  .env.example
  PLAN.md
```

## 7. Phased roadmap

| Phase | Deliverable | Est. effort |
|---|---|---|
| **0. Skeleton** ✅ | git init, FastAPI server, Svelte + TS page built into the Firefox extension, offline mode, `web-ext run` working, autostart script | ½–1 day |
| **1. Core widgets** ✅ | Clock/date, Seattle weather in °F, bookmarks from config, dark theme | 1 day |
| **1b. Privacy mode + OBS** ✅ | Privacy levels in the widget contract, server-side redaction, SSE push, OBS WebSocket client, manual toggle, fail-safe rules. Built before the personal widgets (tasks, calendar), so each one is written with it from the start. | 1 day |
| **2. Tasks (local)** ✅ | SQLite schema, task API, local list, quick-add with natural-language dates, overdue/today/upcoming views, offline queue, locked while streaming | 1 day |
| **2b. Task sync** | Sync adapter for the chosen app (Todoist or MS To Do recommended) | 1 day |
| **3. News** ✅ | RPS, PC Gamer, Automaton and Slate feeds, cache layer, category tabs, read state | 1 day |
| **4. Twitch** ✅ | App token, live status for the hand-picked channel list | ½ day |
| **5. YouTube** ✅ | Handle → ID lookup, RSS + `videos.list` live detection, live/upcoming/new sections | 1 day |
| **6. Anki** ✅ | AnkiConnect setup, due-count widget with per-deck breakdown | ½ day |
| **7. Polish** ✅ | Drag/resize layout, ~~settings UI (edit config in-page)~~ (done early: settings page with secrets), keyboard shortcuts, signed release build | 1–2 days |
| **8. Extras** | Pick from the §4.9 backlog | ongoing |

Each phase ends usable: after Phase 1 it's already a working new tab.

## 8. Non-functional details

- **Performance:** the server sends the last cached data for every widget in one `/api/bootstrap` call on page load.
  Widgets render immediately, then refresh in the background. Target bundle size is under 100 KB.
- **Security:** bind to `127.0.0.1` only. Secrets only in `.env` and SQLite. Strict CSP on the extension page.
  Proxied images are restricted to known hosts. The server only accepts requests from the extension's origin.
  The OBS WebSocket password lives in `.env`.
- **Privacy:** while streaming, personal data is left out by the server itself, not just hidden by the page (§2.2).
- **Resilience:** per-source timeouts and backoff. A widget shows "last updated X min ago" when its source is failing.
  If the whole server is down, the page switches to offline mode with saved data (§2.1).
- **Backups:** the SQLite file and `config.json` are the only state. An optional script copies them to OneDrive.

## 9. Accounts and keys needed

| Service | What | Cost |
|---|---|---|
| Open-Meteo | none | free |
| Twitch | App client ID + secret (dev.twitch.tv). No user login. | free |
| YouTube | Data API v3 key (Google Cloud Console) | free (10k units/day; this design uses ~100–300) |
| RSS feeds | none | free |
| Anki | The AnkiConnect add-on in Anki desktop (already running and signed in to AnkiWeb) | free |
| Firefox signing | Firefox Account + AMO API key (for `web-ext sign`, unlisted) | free |
| Task sync | Depends on the app: a Todoist API token, or a Microsoft/Azure app registration | free |
| OBS | WebSocket server turned on in OBS (*Tools → WebSocket Server Settings*), and its password | free |

## 10. Still open (none of these block Phase 0 or 1)

1. **Task sync app:** Todoist, Microsoft To Do, or another (see the table in §4.3). Needed by Phase 2b.
2. **Desktop notifications** for due tasks: yes or no?
3. **Twitch and YouTube channel lists:** needed by Phases 4 and 5.
4. **Bookmarks:** the sites you want as tiles. Needed by Phase 1, but placeholders are fine.
5. **Visual details** of the dark theme: wallpaper or a solid color, accent color, how dense. Can be refined at any point.
6. **Privacy mode details:** what else counts as personal beyond tasks and calendar (bookmarks? weather city?
   Anki deck names?), whether recording should also trigger it, and whether hidden widgets show a placeholder
   or disappear. Sensible defaults are in §2.2. Needed by Phase 1b.
