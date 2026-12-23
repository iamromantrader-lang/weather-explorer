"""Файловый кэш последней успешной погоды."""

import json
import math
import os
import tempfile
import time
from pathlib import Path


CACHE_FILE = Path(__file__).with_name("weather_cache.json")
FORECAST_CACHE_FILE = Path(__file__).with_name("forecast_cache.json")
CACHE_LIFETIME = 3 * 60 * 60


def _name(value):
    return " ".join(value.split()).casefold() if isinstance(value, str) else ""


def _matches_name(data, city, keys):
    name = _name(city)
    return bool(name) and any(name == _name(data.get(key)) for key in keys)


def _coordinates_ok(data):
    lat, lon = data.get("lat"), data.get("lon")
    return (not isinstance(lat, bool) and isinstance(lat, (int, float))
            and math.isfinite(lat) and -90 <= lat <= 90
            and not isinstance(lon, bool) and isinstance(lon, (int, float))
            and math.isfinite(lon) and -180 <= lon <= 180)


def _load(path):
    try:
        with path.open(encoding="utf-8") as file:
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
    return data


def _save(path, data):
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                         prefix=f"{path.stem}.", suffix=".tmp", delete=False) as file:
            temporary = Path(file.name)
            json.dump({**data, "fetched_at": time.time()}, file)
        os.replace(temporary, path)
    except (OSError, TypeError, ValueError) as exc:
        if temporary is not None:
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                pass
        raise RuntimeError("Не удалось сохранить кэш погоды.") from exc


def load_weather(city=None, lat=None, lon=None, include_location=False):
    """Вернуть подходящие данные и время получения либо None."""
    data = _load(CACHE_FILE)
    if data is None:
        return None
    if lat is not None or lon is not None:
        if lat is None or lon is None or data.get("lat") != lat or data.get("lon") != lon:
            return None
    elif city is not None:
        if (not _coordinates_ok(data)
                or not _matches_name(data, city, ("city", "canonical_city", "city_ru"))):
            return None
    elif data.get("lat") != lat or data.get("lon") != lon:
        return None
    weather = data.get("weather")
    required = {"city", "temperature", "feels_like", "description", "humidity", "pressure", "wind_speed"}
    optional = {"country_code", "city_ru", "wind_direction_degrees", "wind_direction", "wind_gust",
                "visibility_km", "cloudiness", "pressure_mm_hg", "sunrise", "sunset",
                "timezone_offset", "weather_time"}
    if not isinstance(weather, dict) or not required <= set(weather) or not set(weather) <= required | optional:
        return None
    if include_location:
        if (not _coordinates_ok(data)
                or any(value is not None and (not isinstance(value, str) or not value.strip())
                       for value in (data.get("city"), data.get("canonical_city"),
                                     data.get("city_ru"), data.get("country"), data.get("state")))
                or (weather.get("city_ru") is not None
                    and (not isinstance(weather["city_ru"], str)
                         or not weather["city_ru"].strip()))):
            return None
        location = {key: data.get(key) for key in
                    ("city", "canonical_city", "city_ru", "country", "state", "lat", "lon")}
        return weather, data["fetched_at"], location
    return weather, data["fetched_at"]


def save_weather(city, lat, lon, weather, country=None, state=None):
    """Атомарно сохранить последнюю успешную погоду без ключа API."""
    _save(CACHE_FILE, {"city": city,
                       "canonical_city": weather.get("city") if city is not None else None,
                       "city_ru": weather.get("city_ru") if city is not None else None,
                       "country": country, "state": state, "lat": lat, "lon": lon,
                       "weather": weather})


def save_forecast(city, country, lat, lon, timezone_offset, intervals,
                  requested_city=None, city_ru=None, state=None):
    """Сохранить нормализованные интервалы отдельно от текущей погоды."""
    _save(FORECAST_CACHE_FILE, {"city": city, "requested_city": requested_city,
        "city_ru": city_ru, "country": country, "state": state, "lat": lat, "lon": lon,
        "timezone_offset": timezone_offset, "intervals": intervals})


def load_forecast(lat=None, lon=None, city=None, country=None):
    """Вернуть совпадающий свежий прогноз и время его получения либо None."""
    data = _load(FORECAST_CACHE_FILE)
    if data is None:
        return None
    if lat is not None or lon is not None:
        if lat is None or lon is None or data.get("lat") != lat or data.get("lon") != lon:
            return None
    elif city is None or not _coordinates_ok(data):
        return None
    if city is not None and not _matches_name(data, city, ("city", "requested_city", "city_ru")):
        return None
    if country is not None and data.get("country") != country:
        return None
    if any(value is not None and (not isinstance(value, str) or not value.strip())
           for value in (data.get("country"), data.get("state"), data.get("city_ru"))):
        return None
    if (not isinstance(data.get("city"), str) or not data["city"]
            or isinstance(data.get("timezone_offset"), bool)
            or not isinstance(data.get("timezone_offset"), int)
            or not -43200 <= data["timezone_offset"] <= 50400
            or not isinstance(data.get("intervals"), list) or not data["intervals"]):
        return None
    required = {"timestamp", "date", "local_time", "temperature", "feels_like",
                "description", "humidity", "pressure", "wind_speed"}
    if any(not isinstance(item, dict) or not required <= set(item)
           or isinstance(item["timestamp"], bool) or not isinstance(item["timestamp"], int)
           or item["timestamp"] < 0
           or not all(isinstance(item[key], str) and item[key]
                      for key in ("date", "local_time", "description"))
           or any(isinstance(item[key], bool) or not isinstance(item[key], (int, float))
                  or not math.isfinite(item[key]) for key in
                  ("temperature", "feels_like", "humidity", "pressure", "wind_speed"))
           for item in data["intervals"]):
        return None
    return data, data["fetched_at"]
