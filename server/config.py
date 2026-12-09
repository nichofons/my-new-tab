"""Loads config.json (or config.example.json as a fallback) and secrets from .env."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from pydantic import BaseModel, ConfigDict, Field

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"

HOST = "127.0.0.1"
PORT = int(os.environ.get("NEWTAB_PORT", "7777"))


class _Section(BaseModel):
    # Sections for later phases may carry keys not modelled yet; keep them instead of failing.
    model_config = ConfigDict(extra="allow")


class WeatherUnits(_Section):
    temperature: str = "fahrenheit"
    wind: str = "mph"
    precipitation: str = "inch"


class WeatherConfig(_Section):
    name: str = "Seattle"
    latitude: float = 47.6062
    longitude: float = -122.3321
    timezone: str = "America/Los_Angeles"
    units: WeatherUnits = Field(default_factory=WeatherUnits)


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


class Config(_Section):
    theme: str = "dark"
    # Your time zone: decides what "today" and "tomorrow" mean for tasks.
    timezone: str = "America/Los_Angeles"
    weather: WeatherConfig = Field(default_factory=WeatherConfig)
    bookmarks: list[BookmarkGroup] = []
    news: NewsConfig = Field(default_factory=NewsConfig)
    twitch: TwitchConfig = Field(default_factory=TwitchConfig)
    youtube: _Section = Field(default_factory=_Section)
    tasks: _Section = Field(default_factory=_Section)
    anki: _Section = Field(default_factory=_Section)
    privacy: PrivacyConfig = Field(default_factory=PrivacyConfig)


def config_path() -> Path:
    """config.json is your own (git-ignored) copy; the example is used until you create it."""
    own = ROOT / "config.json"
    return own if own.exists() else ROOT / "config.example.json"


def obs_password() -> str:
    """The OBS WebSocket password, from .env (never from config.json, which may be shared)."""
    return os.environ.get("OBS_WEBSOCKET_PASSWORD", "")


def twitch_credentials() -> tuple[str, str] | None:
    """The Twitch app's client ID and secret from .env, or None if either is missing."""
    cid = os.environ.get("TWITCH_CLIENT_ID", "").strip()
    secret = os.environ.get("TWITCH_CLIENT_SECRET", "").strip()
    return (cid, secret) if cid and secret else None


def load_config() -> Config:
    load_dotenv(ROOT / ".env")
    with config_path().open(encoding="utf-8") as f:
        return Config.model_validate(json.load(f))
