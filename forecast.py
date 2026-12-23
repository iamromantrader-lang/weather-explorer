"""Трёхчасовой и суточный прогноз OpenWeather."""

from collections import Counter
from datetime import datetime, timedelta, timezone
import math

import api_client
import storage
import weather


class ForecastError(ValueError):
    """Некорректный ответ Forecast API."""


def _number(value, minimum=None, maximum=None):
    if (isinstance(value, bool) or not isinstance(value, (int, float))
            or not math.isfinite(value) or (minimum is not None and value < minimum)
            or (maximum is not None and value > maximum)):
        raise ValueError
    return value


def _optional(data, key, minimum=None, maximum=None):
    if key not in data or data[key] is None:
        return None
    return _number(data[key], minimum, maximum)


def _interval(entry, zone):
    timestamp = entry["dt"]
    if isinstance(timestamp, bool) or not isinstance(timestamp, int) or timestamp < 0:
        raise ValueError
    local = datetime.fromtimestamp(timestamp, zone)
    main = entry["main"]
    wind = entry["wind"]
    description = entry["weather"][0]["description"]
    if not isinstance(description, str) or not description.strip():
        raise ValueError
    result = {"timestamp": timestamp, "date": local.date().isoformat(),
              "local_time": local.isoformat(), "temperature": _number(main["temp"]),
              "feels_like": _number(main["feels_like"]), "description": description.strip(),
              "humidity": _number(main["humidity"], 0, 100),
              "pressure": _number(main["pressure"], 0),
              "wind_speed": _number(wind["speed"], 0)}
    pop = _optional(entry, "pop", 0, 1)
    if pop is not None:
        result["precipitation_probability"] = pop * 100
    for kind in ("rain", "snow"):
        if kind in entry and entry[kind] is not None:
            amount = _optional(entry[kind], "3h", 0)
            if amount is not None:
                result[f"{kind}_3h"] = amount
    direction = _optional(wind, "deg", 0, 360)
    if direction is not None:
        result["wind_direction_degrees"] = direction
        result["wind_direction"] = weather._wind_direction(direction)
    gust = _optional(wind, "gust", 0)
    if gust is not None:
        result["wind_gust"] = gust
    return result


def _daily(intervals):
    groups = {}
    for item in intervals:
        groups.setdefault(item["date"], []).append(item)
    days = []
    for date, items in list(groups.items())[:5]:
        descriptions = Counter(item["description"] for item in items)
        day = {"date": date, "interval_count": len(items),
               "complete": len(items) == 8 and
                           all(b["timestamp"] - a["timestamp"] == 10800
                               for a, b in zip(items, items[1:])),
               "temperature_min": min(item["temperature"] for item in items),
               "temperature_max": max(item["temperature"] for item in items),
               "description": descriptions.most_common(1)[0][0]}
        for source, target in (("precipitation_probability", "precipitation_probability_max"),
                               ("rain_3h", "rain_total"), ("snow_3h", "snow_total")):
            values = [item[source] for item in items if source in item]
            if values:
                day[target] = max(values) if source == "precipitation_probability" else sum(values)
        days.append(day)
    return days


def from_cached(data, now=None):
    """Сформировать прогноз из сохранённых интервалов на текущий момент."""
    current = datetime.now(timezone.utc) if now is None else now.astimezone(timezone.utc)
    start = current.timestamp()
    future = [item for item in data["intervals"] if item["timestamp"] > start]
    return {"city": data.get("city_ru") or data["city"],
            "timezone_offset": data["timezone_offset"],
            "intervals": future,
            "next_24_hours": [item for item in future if item["timestamp"] <= start + 86400],
            "daily": _daily(future)}


def get_forecast_by_coordinates(latitude, longitude, now=None):
    """Получить интервалы, ближайшие 24 часа и пять местных календарных дней."""
    lat = weather._coordinate(latitude, "широта", 90)
    lon = weather._coordinate(longitude, "долгота", 180)
    data = api_client.get(
        f"{weather.BASE_URL}/data/2.5/forecast",
        params={"lat": lat, "lon": lon, "units": "metric", "lang": "ru",
                "appid": api_client.get_api_key()},
    )
    try:
        city = data["city"]
        name = city["name"]
        if not isinstance(name, str) or not name.strip():
            raise ValueError
        offset = city["timezone"]
        if isinstance(offset, bool) or not isinstance(offset, int) or not -43200 <= offset <= 50400:
            raise ValueError
        zone = timezone(timedelta(seconds=offset))
        entries = data["list"]
        if not isinstance(entries, list) or not entries:
            raise ValueError
        intervals = sorted((_interval(entry, zone) for entry in entries),
                           key=lambda item: item["timestamp"])
        if len({item["timestamp"] for item in intervals}) != len(intervals):
            raise ValueError
        if now is None:
            current = datetime.now(timezone.utc)
        elif isinstance(now, datetime) and now.tzinfo is not None and now.utcoffset() is not None:
            current = now.astimezone(timezone.utc)
        else:
            raise ValueError
        start = current.timestamp()
        result = {"city": name.strip(), "timezone_offset": offset,
                  "intervals": intervals,
                  "next_24_hours": [item for item in intervals
                                    if start < item["timestamp"] <= start + 86400],
                  "daily": _daily(intervals)}
        try:
            storage.save_forecast(name.strip(), city.get("country"), lat, lon, offset, intervals)
        except RuntimeError:
            pass
        return result
    except (TypeError, KeyError, IndexError, ValueError, OverflowError, OSError):
        raise ForecastError("Некорректные данные прогноза") from None


def get_forecast(city=None, latitude=None, longitude=None, now=None, selected_city=None):
    """Получить прогноз по городу или полной паре координат."""
    if selected_city is not None:
        if city is not None or latitude is not None or longitude is not None:
            raise weather.WeatherError("Укажите город или координаты")
        place = weather.validate_city(selected_city)
        latitude, longitude, canonical_name = place["lat"], place["lon"], place["name"]
    elif city is not None:
        if latitude is not None or longitude is not None:
            raise weather.WeatherError("Укажите город или координаты")
        latitude, longitude, canonical_name = weather._geocode(city)
    elif latitude is None or longitude is None:
        raise weather.WeatherError("Укажите город или полную пару координат")
    result = get_forecast_by_coordinates(latitude, longitude, now=now)
    if city is not None or selected_city is not None:
        result = {**result, "city": canonical_name}
        if "intervals" in result:
            russian_name = (place.get("local_names", {}).get("ru")
                            if selected_city is not None else None)
            requested_name = (selected_city.get("requested_name")
                              if selected_city is not None else city.strip())
            try:
                storage.save_forecast(canonical_name,
                                      place["country"] if selected_city is not None else None,
                                      latitude, longitude, result["timezone_offset"],
                                      result["intervals"], requested_city=requested_name,
                                      city_ru=russian_name,
                                      state=place.get("state") if selected_city is not None else None)
            except RuntimeError:
                pass
    return result
