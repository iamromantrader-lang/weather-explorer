"""GET-клиент для OpenWeather без раскрытия параметров запроса в ошибках."""

import os

import requests
from dotenv import load_dotenv


class ApiError(RuntimeError):
    """Ошибка запроса к OpenWeather."""


def get_api_key():
    """Загрузить ключ из окружения или локального .env."""
    load_dotenv()
    key = os.getenv("OPENWEATHER_API_KEY", "").strip()
    if not key:
        raise ApiError("Не задан OPENWEATHER_API_KEY")
    return key


def get(url, params=None, timeout=10):
    """Получить JSON по GET. URL должен быть без параметров и ключа."""
    if not url.startswith("https://api.openweathermap.org/") or "?" in url:
        raise ApiError("Некорректный адрес OpenWeather")
    try:
        response = requests.get(url, params=params, timeout=timeout)
        response.raise_for_status()
        return response.json()
    except requests.Timeout as exc:
        raise ApiError("Превышено время ожидания OpenWeather") from None
    except requests.HTTPError as exc:
        status = exc.response.status_code if exc.response is not None else response.status_code
        raise ApiError(f"Ошибка OpenWeather HTTP {status}") from None
    except requests.exceptions.JSONDecodeError:
        raise ApiError("Некорректный JSON в ответе OpenWeather") from None
    except requests.RequestException:
        raise ApiError("Сетевая ошибка при обращении к OpenWeather") from None
