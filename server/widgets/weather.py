"""Weather from Open-Meteo (free, no API key): now, the next 12 hours, and 7 days."""

from __future__ import annotations

import datetime as dt
from zoneinfo import ZoneInfo

from pydantic import BaseModel

from .base import Widget, WidgetContext

API = "https://api.open-meteo.com/v1/forecast"

# WMO weather codes → (description, icon key). Icon keys match web/src/components/WeatherIcon.svelte.
WMO: dict[int, tuple[str, str]] = {
    0: ("Clear", "clear"),
    1: ("Mostly clear", "clear"),
    2: ("Partly cloudy", "partly"),
    3: ("Overcast", "cloudy"),
    45: ("Fog", "fog"),
    48: ("Freezing fog", "fog"),
    51: ("Light drizzle", "drizzle"),
    53: ("Drizzle", "drizzle"),
    55: ("Heavy drizzle", "drizzle"),
    56: ("Freezing drizzle", "sleet"),
    57: ("Freezing drizzle", "sleet"),
    61: ("Light rain", "rain"),
    63: ("Rain", "rain"),
    65: ("Heavy rain", "rain"),
    66: ("Freezing rain", "sleet"),
    67: ("Freezing rain", "sleet"),
    71: ("Light snow", "snow"),
    73: ("Snow", "snow"),
    75: ("Heavy snow", "snow"),
    77: ("Snow grains", "snow"),
    80: ("Light showers", "rain"),
    81: ("Showers", "rain"),
    82: ("Heavy showers", "rain"),
    85: ("Snow showers", "snow"),
    86: ("Heavy snow showers", "snow"),
    95: ("Thunderstorm", "thunder"),
    96: ("Thunderstorm, hail", "thunder"),
    99: ("Thunderstorm, hail", "thunder"),
}


def describe(code: int) -> tuple[str, str]:
    return WMO.get(code, ("Unknown", "cloudy"))


class Units(BaseModel):
    temperature: str  # "°F"
    wind: str  # "mph"
    precipitation: str  # "in"


class Current(BaseModel):
    time: dt.datetime  # timezone-aware, in the location's zone
    temperature: float
    feelsLike: float
    humidity: int
    windSpeed: float
    precipitation: float
    description: str
    icon: str
    isDay: bool


class Hour(BaseModel):
    time: dt.datetime
    temperature: float
    precipitationChance: int
    icon: str
    isDay: bool


class Day(BaseModel):
    date: dt.date
    high: float
    low: float
    precipitationChance: int
    description: str
    icon: str
    sunrise: dt.datetime
    sunset: dt.datetime


class WeatherData(BaseModel):
    location: str
    units: Units
    current: Current
    hourly: list[Hour]
    daily: list[Day]


def _unit_labels(cfg) -> Units:
    return Units(
        temperature="°F" if cfg.units.temperature == "fahrenheit" else "°C",
        wind={"mph": "mph", "kmh": "km/h", "ms": "m/s", "kn": "kn"}.get(cfg.units.wind, cfg.units.wind),
        precipitation="in" if cfg.units.precipitation == "inch" else "mm",
    )


def parse(raw: dict, location: str, units: Units, tz: ZoneInfo) -> WeatherData:
    # Open-Meteo sends local times with no offset ("2026-12-08T08:15"); attach the location's zone.
    def local(s: str) -> dt.datetime:
        return dt.datetime.fromisoformat(s).replace(tzinfo=tz)

    c = raw["current"]
    desc, icon = describe(c["weather_code"])
    current = Current(
        time=local(c["time"]),
        temperature=c["temperature_2m"],
        feelsLike=c["apparent_temperature"],
        humidity=c["relative_humidity_2m"],
        windSpeed=c["wind_speed_10m"],
        precipitation=c["precipitation"],
        description=desc,
        icon=icon,
        isDay=bool(c["is_day"]),
    )
    h = raw["hourly"]
    hourly = [
        Hour(
            time=local(t),
            temperature=h["temperature_2m"][i],
            precipitationChance=h["precipitation_probability"][i] or 0,
            icon=describe(h["weather_code"][i])[1],
            isDay=bool(h["is_day"][i]),
        )
        for i, t in enumerate(h["time"])
    ]
    d = raw["daily"]
    daily = [
        Day(
            date=dt.date.fromisoformat(t),
            high=d["temperature_2m_max"][i],
            low=d["temperature_2m_min"][i],
            precipitationChance=d["precipitation_probability_max"][i] or 0,
            description=describe(d["weather_code"][i])[0],
            icon=describe(d["weather_code"][i])[1],
            sunrise=local(d["sunrise"][i]),
            sunset=local(d["sunset"][i]),
        )
        for i, t in enumerate(d["time"])
    ]
    return WeatherData(location=location, units=units, current=current, hourly=hourly, daily=daily)


class WeatherWidget(Widget):
    id = "weather"
    ttl = 15 * 60
    model = WeatherData
    privacy = "redact"  # forecast is fine on stream; the city name gives away where you live

    def redact(self, data: WeatherData) -> WeatherData:
        return data.model_copy(update={"location": ""})

    async def fetch(self, ctx: WidgetContext) -> WeatherData:
        cfg = ctx.config.weather
        params = {
            "latitude": cfg.latitude,
            "longitude": cfg.longitude,
            "timezone": cfg.timezone,
            "temperature_unit": cfg.units.temperature,
            "wind_speed_unit": cfg.units.wind,
            "precipitation_unit": cfg.units.precipitation,
            "current": "temperature_2m,apparent_temperature,relative_humidity_2m,weather_code,"
                       "wind_speed_10m,precipitation,is_day",
            "hourly": "temperature_2m,precipitation_probability,weather_code,is_day",
            "forecast_hours": 12,
            "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,"
                     "sunrise,sunset",
            "forecast_days": 7,
        }
        r = await ctx.http.get(API, params=params)
        r.raise_for_status()
        return parse(r.json(), cfg.name, _unit_labels(cfg), ZoneInfo(cfg.timezone))
