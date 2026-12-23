"""Получение текущей погоды через OpenWeather."""

import math
from datetime import datetime, timedelta, timezone

import api_client
import storage

BASE_URL = "https://api.openweathermap.org"


class WeatherError(ValueError):
    """Некорректный ввод или ответ погодного API."""


def _optional_number(data, key, minimum=None, maximum=None):
    value = data.get(key)
    if value is None:
        return None
    if (isinstance(value, bool) or not isinstance(value, (int, float))
            or not math.isfinite(value) or (minimum is not None and value < minimum)
            or (maximum is not None and value > maximum)):
        raise ValueError
    return value


def _local_time(timestamp, offset):
    if (isinstance(timestamp, bool) or not isinstance(timestamp, int)
            or timestamp < 0):
        raise ValueError
    return datetime.fromtimestamp(timestamp, timezone(timedelta(seconds=offset))).isoformat()


def _wind_direction(degrees):
    return ("С", "СВ", "В", "ЮВ", "Ю", "ЮЗ", "З", "СЗ")[int((degrees + 22.5) // 45) % 8]


def _coordinate(value, name, limit):
    if isinstance(value, bool):
        raise WeatherError(f"Некорректная {name}")
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise WeatherError(f"Некорректная {name}") from None
    if not math.isfinite(number) or not -limit <= number <= limit:
        raise WeatherError(f"Некорректная {name}")
    return number


def _geocode(city):
    """Вернуть координаты и каноническое название первого найденного города."""
    place = find_cities(city)[0]
    return place["lat"], place["lon"], place["name"]


def find_cities(city):
    """Найти до пяти городов; регион в результате может отсутствовать."""
    if not isinstance(city, str) or not city.strip():
        raise WeatherError("Укажите название города")
    data = api_client.get(
        f"{BASE_URL}/geo/1.0/direct",
        params={"q": city.strip(), "limit": 5, "appid": api_client.get_api_key()},
    )
    if not isinstance(data, list):
        raise WeatherError("Некорректные данные геокодирования")
    if not data:
        raise WeatherError("Город не найден")
    try:
        return [validate_city(place) for place in data]
    except (TypeError, KeyError, IndexError, WeatherError, ValueError):
        raise WeatherError("Некорректные данные геокодирования") from None


def validate_city(place):
    """Проверить найденный или выбранный город без сетевого запроса."""
    try:
        latitude = _coordinate(place["lat"], "широта", 90)
        longitude = _coordinate(place["lon"], "долгота", 180)
        name = place["name"]
        country = place["country"]
        state = place.get("state")
        if (not isinstance(name, str) or not name.strip()
                or not isinstance(country, str) or not country.strip()
                or (state is not None and (not isinstance(state, str) or not state.strip()))):
            raise ValueError
        result = {"name": name.strip(), "country": country.strip(),
                  "lat": latitude, "lon": longitude}
        if state is not None:
            result["state"] = state.strip()
        local_names = place.get("local_names")
        if isinstance(local_names, dict) and isinstance(local_names.get("ru"), str) and local_names["ru"].strip():
            result["local_names"] = {"ru": local_names["ru"].strip()}
        return result
    except (TypeError, KeyError, ValueError, WeatherError):
        raise WeatherError("Некорректные данные геокодирования") from None


def select_city(candidates, number=1):
    """Выбрать город по номеру (с единицы) из результатов поиска."""
    if (not isinstance(candidates, list) or not candidates
            or isinstance(number, bool) or not isinstance(number, int)
            or not 1 <= number <= len(candidates)):
        raise WeatherError("Некорректный выбор города")
    return validate_city(candidates[number - 1])


def get_coordinates(city):
    """Вернуть пару (широта, долгота) для первого найденного города."""
    latitude, longitude, _ = _geocode(city)
    return latitude, longitude


def get_weather_by_coordinates(latitude, longitude):
    """Вернуть основные показатели текущей погоды для координат."""
    lat = _coordinate(latitude, "широта", 90)
    lon = _coordinate(longitude, "долгота", 180)
    data = api_client.get(
        f"{BASE_URL}/data/2.5/weather",
        params={"lat": lat, "lon": lon, "units": "metric", "lang": "ru",
                "appid": api_client.get_api_key()},
    )
    try:
        name = data["name"]
        description = data["weather"][0]["description"]
        main = data["main"]
        wind = data["wind"]
        values = (main["temp"], main["feels_like"], main["humidity"],
                  main["pressure"], wind["speed"])
        if (not isinstance(name, str) or not name.strip()
                or not isinstance(description, str) or not description.strip()
                or any(isinstance(v, bool) or not isinstance(v, (int, float))
                       or not math.isfinite(v) for v in values)):
            raise ValueError
        weather = {"city": name, "temperature": values[0],
                "feels_like": values[1], "description": description,
                "humidity": values[2], "pressure": values[3],
                "wind_speed": values[4]}
        country = data.get("sys", {}).get("country")
        if country is not None:
            if not isinstance(country, str) or not country.strip():
                raise ValueError
            weather["country_code"] = country
        direction = _optional_number(wind, "deg", 0, 360)
        if direction is not None:
            weather["wind_direction_degrees"] = direction
            weather["wind_direction"] = _wind_direction(direction)
        gust = _optional_number(wind, "gust", 0)
        if gust is not None:
            weather["wind_gust"] = gust
        visibility = _optional_number(data, "visibility", 0)
        if visibility is not None:
            weather["visibility_km"] = visibility / 1000
        clouds = _optional_number(data.get("clouds", {}), "all", 0, 100)
        if clouds is not None:
            weather["cloudiness"] = clouds
        weather["pressure_mm_hg"] = main["pressure"] * 0.7500617
        offset = _optional_number(data, "timezone", -43200, 50400)
        if offset is not None:
            if not isinstance(offset, int):
                raise ValueError
            weather["timezone_offset"] = offset
            for source, target in ((data.get("sys", {}), "sunrise"),
                                   (data.get("sys", {}), "sunset"),
                                   (data, "dt")):
                if target in source:
                    weather[{"sunrise": "sunrise", "sunset": "sunset",
                             "dt": "weather_time"}[target]] = _local_time(source[target], offset)
        return weather
    except (TypeError, KeyError, IndexError, ValueError, OverflowError):
        raise WeatherError("Некорректные данные погоды") from None


def get_current_weather(city=None, latitude=None, longitude=None, selected_city=None):
    """Получить погоду по городу или полной паре координат."""
    if selected_city is not None:
        if city is not None or latitude is not None or longitude is not None:
            raise WeatherError("Укажите город или координаты")
        place = validate_city(selected_city)
        latitude, longitude, canonical_name = place["lat"], place["lon"], place["name"]
    elif city is not None:
        if latitude is not None or longitude is not None:
            raise WeatherError("Укажите город или координаты")
        latitude, longitude, canonical_name = _geocode(city)
    elif latitude is None or longitude is None:
        raise WeatherError("Укажите город или полную пару координат")
    weather = get_weather_by_coordinates(latitude, longitude)
    if city is not None or selected_city is not None:
        weather["city"] = canonical_name
        russian_name = (place.get("local_names", {}).get("ru")
                        if selected_city is not None else None)
        if russian_name:
            weather["city_ru"] = russian_name
    try:
        saved_name = (city.strip() if city is not None else
                      selected_city.get("requested_name", canonical_name)
                      if selected_city is not None else None)
        identity = ({"country": place["country"], "state": place.get("state")}
                    if selected_city is not None else {})
        storage.save_weather(saved_name, float(latitude), float(longitude), weather,
                             **identity)
    except RuntimeError:
        pass  # Недоступный кэш не скрывает успешный ответ API.
    return weather
