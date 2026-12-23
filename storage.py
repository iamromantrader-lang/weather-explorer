"""Файловый кэш последней успешной погоды."""

import json
import os
import tempfile
import time
from pathlib import Path


CACHE_FILE = Path(__file__).with_name("weather_cache.json")
CACHE_LIFETIME = 3 * 60 * 60


def load_weather(city=None, lat=None, lon=None):
    """Вернуть подходящие данные и время получения либо None."""
    try:
        with CACHE_FILE.open(encoding="utf-8") as file:
            data = json.load(file)
    except (OSError, UnicodeError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    timestamp = data.get("fetched_at")
    if isinstance(timestamp, bool) or not isinstance(timestamp, (int, float)):
        return None
    age = time.time() - timestamp
    if not 0 <= age < CACHE_LIFETIME:
        return None
    if lat is not None or lon is not None:
        if lat is None or lon is None or data.get("lat") != lat or data.get("lon") != lon:
            return None
    elif city is not None:
        if not isinstance(data.get("city"), str) or data["city"].casefold() != city.strip().casefold():
            return None
    elif data.get("lat") != lat or data.get("lon") != lon:
        return None
    weather = data.get("weather")
    required = {"city", "temperature", "feels_like", "description", "humidity", "pressure", "wind_speed"}
    optional = {"country_code", "wind_direction_degrees", "wind_direction", "wind_gust",
                "visibility_km", "cloudiness", "pressure_mm_hg", "sunrise", "sunset",
                "timezone_offset", "weather_time"}
    if not isinstance(weather, dict) or not required <= set(weather) or not set(weather) <= required | optional:
        return None
    return weather, timestamp


def save_weather(city, lat, lon, weather):
    """Атомарно сохранить последнюю успешную погоду без ключа API."""
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=CACHE_FILE.parent,
                                         prefix="weather_cache.", suffix=".tmp", delete=False) as file:
            temporary = Path(file.name)
            json.dump({"city": city, "lat": lat, "lon": lon,
                       "weather": weather, "fetched_at": time.time()}, file)
        os.replace(temporary, CACHE_FILE)
    except (OSError, TypeError, ValueError) as exc:
        if temporary is not None:
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                pass
        raise RuntimeError("Не удалось сохранить кэш погоды.") from exc
