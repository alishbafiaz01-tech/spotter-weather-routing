"""Weather from Open-Meteo (free, no key). Hourly wind, rain and snow."""
from datetime import timezone, datetime

import requests
from django.core.cache import cache

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
CHUNK_SIZE = 40          # places per request
CACHE_SECONDS = 15 * 60  # forecasts do not change minute to minute
MM_PER_INCH = 25.4
CM_PER_INCH = 2.54


class WeatherError(Exception):
    """Weather lookup failed (shown to the user as a message)."""


def _round(value):
    # ~1 km grid. Nearby checkpoints share one forecast, which saves API calls.
    return round(float(value), 2)


def _cache_key(lat, lon):
    return f"wx:{lat}:{lon}"


def _parse_series(hourly):
    """Turn Open-Meteo's hourly block into plain lists in mph and inches per hour."""
    times = hourly["time"]
    start = datetime.fromisoformat(times[0]).replace(tzinfo=timezone.utc)

    def clean(name):
        return [(v if v is not None else 0.0) for v in hourly.get(name, [0.0] * len(times))]

    wind = clean("wind_speed_10m")
    rain = clean("rain")
    showers = clean("showers")
    snow = clean("snowfall")
    return {
        "start": start,
        "wind": [float(w) for w in wind],
        "rain_in": [(r + s) / MM_PER_INCH for r, s in zip(rain, showers)],   # mm -> inches
        "snow_in": [s / CM_PER_INCH for s in snow],                          # cm -> inches
    }


def _fetch_chunk(coords):
    params = {
        "latitude": ",".join(str(c[0]) for c in coords),
        "longitude": ",".join(str(c[1]) for c in coords),
        "hourly": "wind_speed_10m,rain,showers,snowfall",
        "wind_speed_unit": "mph",
        "timezone": "UTC",
        "forecast_days": 7,
    }
    try:
        resp = requests.get(FORECAST_URL, params=params, timeout=30)
    except requests.RequestException as exc:
        raise WeatherError("Could not reach the weather service") from exc
    if resp.status_code != 200:
        raise WeatherError(f"Weather service error (HTTP {resp.status_code})")
    data = resp.json()
    if isinstance(data, dict):
        data = [data]
    if len(data) != len(coords):
        raise WeatherError("Weather service returned an unexpected answer")
    return [_parse_series(item["hourly"]) for item in data]


def get_series(points):
    """points: list of (lat, lon). Returns a list of hourly series in the same order."""
    keys = [(_round(lat), _round(lon)) for lat, lon in points]
    found = {}
    missing = []
    for k in dict.fromkeys(keys):  # unique, keep order
        cached = cache.get(_cache_key(*k))
        if cached is not None:
            found[k] = cached
        else:
            missing.append(k)

    for i in range(0, len(missing), CHUNK_SIZE):
        chunk = missing[i : i + CHUNK_SIZE]
        for k, series in zip(chunk, _fetch_chunk(chunk)):
            found[k] = series
            cache.set(_cache_key(*k), series, CACHE_SECONDS)

    return [found[k] for k in keys]


def at(series, when):
    """Weather at a moment in time (nearest hour).

    Returns wind_mph, rain_in_hr, snow_in_hr and whether we had to use the
    nearest available hour because the time is outside the forecast.
    """
    hours = round((when - series["start"]).total_seconds() / 3600)
    last = len(series["wind"]) - 1
    clamped = hours < 0 or hours > last
    idx = min(max(hours, 0), last)
    return {
        "wind_mph": round(series["wind"][idx], 1),
        "rain_in_hr": round(series["rain_in"][idx], 3),
        "snow_in_hr": round(series["snow_in"][idx], 3),
        "forecast_clamped": clamped,
    }
