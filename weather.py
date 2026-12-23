"""Получение текущей погоды через OpenWeather."""

import math

import api_client
import storage

BASE_URL = "https://api.openweathermap.org"


class WeatherError(ValueError):
    """Некорректный ввод или ответ погодного API."""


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
    if not isinstance(city, str) or not city.strip():
        raise WeatherError("Укажите название города")
    data = api_client.get(
        f"{BASE_URL}/geo/1.0/direct",
        params={"q": city.strip(), "limit": 1, "appid": api_client.get_api_key()},
    )
    if not isinstance(data, list):
        raise WeatherError("Некорректные данные геокодирования")
    if not data:
        raise WeatherError("Город не найден")
    try:
        place = data[0]
        latitude = _coordinate(place["lat"], "широта", 90)
        longitude = _coordinate(place["lon"], "долгота", 180)
        name = place["name"]
        if not isinstance(name, str) or not name.strip():
            raise WeatherError("Некорректное название города")
        return latitude, longitude, name.strip()
    except (TypeError, KeyError, IndexError, WeatherError):
        raise WeatherError("Некорректные данные геокодирования") from None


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
        return weather
    except (TypeError, KeyError, IndexError, ValueError, OverflowError):
        raise WeatherError("Некорректные данные погоды") from None


def get_current_weather(city=None, latitude=None, longitude=None):
    """Получить погоду по городу или полной паре координат."""
    if city is not None:
        if latitude is not None or longitude is not None:
            raise WeatherError("Укажите город или координаты")
        latitude, longitude, canonical_name = _geocode(city)
    elif latitude is None or longitude is None:
        raise WeatherError("Укажите город или полную пару координат")
    weather = get_weather_by_coordinates(latitude, longitude)
    if city is not None:
        weather["city"] = canonical_name
    try:
        storage.save_weather(city.strip() if city is not None else None,
                             float(latitude), float(longitude), weather)
    except RuntimeError:
        pass  # Недоступный кэш не скрывает успешный ответ API.
    return weather
