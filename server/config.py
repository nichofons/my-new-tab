"""Loads config.json (or config.example.json as a fallback) and secrets from .env."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Literal, Optional, Union
from zoneinfo import ZoneInfo

from dotenv import load_dotenv, set_key
from pydantic import BaseModel, ConfigDict, Field, field_validator

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
# NEWTAB_CONFIG_DIR puts config.json and .env somewhere else, e.g. a scratch folder for trying things out.
_CONFIG_DIR = Path(os.environ["NEWTAB_CONFIG_DIR"]) if os.environ.get("NEWTAB_CONFIG_DIR") else ROOT
OWN_CONFIG = _CONFIG_DIR / "config.json"  # yours, git-ignored; written by the settings page
EXAMPLE_CONFIG = ROOT / "config.example.json"
ENV_FILE = _CONFIG_DIR / ".env"  # secrets, git-ignored
ENV_EXAMPLE = ROOT / ".env.example"

HOST = "127.0.0.1"
PORT = int(os.environ.get("NEWTAB_PORT", "7777"))


class _Section(BaseModel):
    # Sections for later phases may carry keys not modelled yet; keep them instead of failing.
    model_config = ConfigDict(extra="allow")


def _check_zone(v: str) -> str:
    try:
        ZoneInfo(v)
    except Exception:
        raise ValueError(f"unknown time zone {v!r} (use a name like America/Los_Angeles)") from None
    return v


class WeatherUnits(_Section):
    temperature: str = "fahrenheit"
    wind: str = "mph"
    precipitation: str = "inch"


class WeatherConfig(_Section):
    name: str = "Seattle"
    latitude: float = Field(default=47.6062, ge=-90, le=90)
    longitude: float = Field(default=-122.3321, ge=-180, le=180)
    timezone: str = "America/Los_Angeles"
    units: WeatherUnits = Field(default_factory=WeatherUnits)

    _zone = field_validator("timezone")(_check_zone)


class Bookmark(BaseModel):
    name: str
    url: str


class BookmarkGroup(BaseModel):
    group: str
    safeOnStream: bool = False  # still shown in privacy mode
    items: list[Bookmark] = []


class NewsFeed(BaseModel):
    name: str
    url: str


class NewsTab(BaseModel):
    name: str
    feeds: list[NewsFeed] = []


class NewsConfig(_Section):
    tabs: list[NewsTab] = []
    maxPerTab: int = Field(default=60, ge=1, le=500)
    maxAgeDays: int = Field(default=14, ge=1)  # older stories are dropped


class TwitchConfig(_Section):
    # Login names, as in twitch.tv/<login>. Full channel URLs and a leading @ are accepted too.
    channels: list[str] = []


class YouTubeConfig(_Section):
    # Channel handles ("@SomeChannel"), channel IDs ("UC…") or channel URLs.
    channels: list[str] = []  # new uploads, in the News card's YouTube tab
    liveChannels: list[str] = []  # checked for live streams (Live card) and upcoming ones (YouTube tab)
    recentHours: int = Field(default=48, ge=1, le=24 * 14)  # how far back "New uploads" goes
    shorts: bool = False  # include Shorts in new uploads


class AnkiConfig(_Section):
    source: Literal["ankiconnect"] = "ankiconnect"
    url: str = "http://127.0.0.1:8765"  # where the AnkiConnect add-on listens
    syncBeforeRead: bool = True  # sync Anki with AnkiWeb first, so reviews done on your phone count
    pollMinutes: int = Field(default=20, ge=5, le=24 * 60)  # how often to sync with AnkiWeb
    decks: Union[Literal["all"], list[str]] = "all"  # "all" top-level decks, or a list of deck names
    # The order to review decks in on the new tab: each one until it's done, then the next. Empty: the card's order.
    reviewOrder: list[str] = []

    @field_validator("url")
    @classmethod
    def _http_url(cls, v: str) -> str:
        v = v.strip().rstrip("/")
        if not re.match(r"^https?://[^/\s]+$", v):
            raise ValueError("should look like http://127.0.0.1:8765")
        return v


SearchEngine = Literal["google", "duckduckgo", "bing", "brave", "startpage", "kagi", "ecosia"]


class CalendarConfig(_Section):
    # Calendars still shown while you stream, by name (as Google Calendar names them). The rest are hidden.
    safeOnStream: list[str] = []
    # Calendars shown as "Busy" while you stream: their events keep their times, but not their titles or places.
    busyOnStream: list[str] = []
    # US public holidays from Google's public holiday calendar, added to yours. Public, so shown on stream too.
    holidays: bool = True


class SearchConfig(_Section):
    engine: SearchEngine = "google"  # where a plain search goes
    # Your own !bangs, added to the built-in ones (and overriding them): "jp": "https://jisho.org/search/%s".
    # %s is replaced by the search; a URL without %s just opens.
    bangs: dict[str, str] = {}

    @field_validator("bangs")
    @classmethod
    def _check_bangs(cls, v: dict[str, str]) -> dict[str, str]:
        out: dict[str, str] = {}
        for key, url in v.items():
            name = key.strip().lstrip("!").lower()
            if not re.fullmatch(r"[a-z0-9_.-]{1,20}", name):
                raise ValueError(f"bang {key!r}: use letters, digits, - _ or . (up to 20)")
            url = url.strip()
            if not re.match(r"^https?://[^/\s]+", url):
                raise ValueError(f"bang !{name}: the URL should start with http:// or https://")
            out[name] = url
        return out


PrivacyLevel = Literal["public", "redact", "hide"]
ObsTrigger = Literal["streaming", "recording", "virtualcam"]


class ObsConfig(BaseModel):
    enabled: bool = True
    host: str = "127.0.0.1"
    port: int = 4455
    # Which OBS outputs turn privacy mode on.
    triggers: list[ObsTrigger] = ["streaming"]


class PrivacyConfig(BaseModel):
    obs: ObsConfig = Field(default_factory=ObsConfig)
    showIndicator: bool = True
    # How hidden widgets look in privacy mode: a neutral placeholder card, or removed from the page.
    hiddenWidgets: Literal["placeholder", "remove"] = "placeholder"
    # Per-widget override of the widget's own default level.
    widgets: dict[str, PrivacyLevel] = {}


class LanConfig(BaseModel):
    # Let other devices on your network read widget data, each with its own token (see server/clients.py).
    enabled: bool = False
    # The address to listen on when enabled: 0.0.0.0 is every network this PC is on.
    bind: str = "0.0.0.0"


class Config(_Section):
    theme: str = "dark"
    # Your time zone: decides what "today" and "tomorrow" mean for tasks.
    timezone: str = "America/Los_Angeles"
    weather: WeatherConfig = Field(default_factory=WeatherConfig)
    search: SearchConfig = Field(default_factory=SearchConfig)
    bookmarks: list[BookmarkGroup] = []
    news: NewsConfig = Field(default_factory=NewsConfig)
    twitch: TwitchConfig = Field(default_factory=TwitchConfig)
    youtube: YouTubeConfig = Field(default_factory=YouTubeConfig)
    calendar: CalendarConfig = Field(default_factory=CalendarConfig)
    tasks: _Section = Field(default_factory=_Section)
    anki: AnkiConfig = Field(default_factory=AnkiConfig)
    privacy: PrivacyConfig = Field(default_factory=PrivacyConfig)
    lan: LanConfig = Field(default_factory=LanConfig)

    _zone = field_validator("timezone")(_check_zone)


def config_path() -> Path:
    """config.json is your own (git-ignored) copy; the example is used until you create it."""
    return OWN_CONFIG if OWN_CONFIG.exists() else EXAMPLE_CONFIG


def save_config(cfg: Config) -> None:
    """Write config.json (creating it if you were still on the example), replacing it in one step."""
    tmp = OWN_CONFIG.with_suffix(".json.tmp")
    text = json.dumps(cfg.model_dump(mode="json"), indent=2, ensure_ascii=False)
    tmp.write_text(text + "\n", encoding="utf-8")
    tmp.replace(OWN_CONFIG)


class Secret(BaseModel):
    key: str
    label: str
    group: str
    help: str
    url: Optional[str] = None


#: The secrets the settings page can set. Values live only in .env and the server's environment.
SECRETS: list[Secret] = [
    Secret(key="TWITCH_CLIENT_ID", label="Client ID", group="Twitch",
           help="From your app at dev.twitch.tv. Redirect URL: http://localhost:7777/api/twitch/callback",
           url="https://dev.twitch.tv/console/apps"),
    Secret(key="TWITCH_CLIENT_SECRET", label="Client secret", group="Twitch",
           help="Made with \"New Secret\" on the same app page.", url="https://dev.twitch.tv/console/apps"),
    Secret(key="OBS_WEBSOCKET_PASSWORD", label="WebSocket password", group="OBS",
           help="OBS → Tools → WebSocket Server Settings → Show Connect Info."),
    Secret(key="YOUTUBE_API_KEY", label="API key", group="YouTube",
           help="YouTube Data API v3 key from Google Cloud Console. Without it, only new uploads show (no live or upcoming).",
           url="https://console.cloud.google.com/apis/credentials"),
    Secret(key="CALENDAR_ICS_URLS", label="Secret iCal address", group="Calendar",
           help="Added and removed one at a time under Settings → Calendar.",
           url="https://calendar.google.com/calendar/r/settings"),
    Secret(key="ANKICONNECT_API_KEY", label="AnkiConnect key", group="Anki",
           help="Only if you set an apiKey in AnkiConnect's config (Tools → Add-ons → AnkiConnect → Config). "
                "Usually left empty."),
    Secret(key="WEB_EXT_API_KEY", label="JWT issuer", group="Firefox signing",
           help="For signing the extension so release Firefox keeps it (npm run release). Made on Mozilla's add-ons site.",
           url="https://addons.mozilla.org/developers/addon/api/key/"),
    Secret(key="WEB_EXT_API_SECRET", label="JWT secret", group="Firefox signing",
           help="Shown once, next to the JWT issuer, when you make the key.",
           url="https://addons.mozilla.org/developers/addon/api/key/"),
    Secret(key="TODOIST_API_TOKEN", label="API token", group="Todoist",
           help="Todoist → Settings → Integrations → Developer (used once task sync is built).",
           url="https://app.todoist.com/app/settings/integrations/developer"),
]
SECRET_KEYS = {s.key for s in SECRETS}
_SECRET_VALUE = re.compile(r"^[!-~]*$")  # printable ASCII, no spaces or line breaks


def secret_is_set(key: str) -> bool:
    return bool(os.environ.get(key, "").strip())


def check_secret(key: str, value: str) -> None:
    """Raise ValueError if `value` can't be stored for `key` (it must fit on one .env line, unquoted)."""
    if key not in SECRET_KEYS:
        raise ValueError(f"Unknown secret: {key}")
    if len(value) > 500 or not _SECRET_VALUE.match(value):
        raise ValueError(f"{key}: use printable characters only, without spaces or line breaks")


def set_secret(key: str, value: str) -> None:
    """Store one secret in .env (made from .env.example the first time) and in this process. "" clears it."""
    check_secret(key, value)
    if not ENV_FILE.exists():
        template = ENV_EXAMPLE.read_text(encoding="utf-8") if ENV_EXAMPLE.exists() else ""
        ENV_FILE.write_text(template, encoding="utf-8")
    set_key(ENV_FILE, key, value, quote_mode="never")
    os.environ[key] = value


def obs_password() -> str:
    """The OBS WebSocket password, from .env (never from config.json, which may be shared)."""
    return os.environ.get("OBS_WEBSOCKET_PASSWORD", "")


def twitch_credentials() -> tuple[str, str] | None:
    """The Twitch app's client ID and secret from .env, or None if either is missing."""
    cid = os.environ.get("TWITCH_CLIENT_ID", "").strip()
    secret = os.environ.get("TWITCH_CLIENT_SECRET", "").strip()
    return (cid, secret) if cid and secret else None


def load_config() -> Config:
    load_dotenv(ENV_FILE)
    with config_path().open(encoding="utf-8") as f:
        return Config.model_validate(json.load(f))
