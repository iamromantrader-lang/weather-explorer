"""GET-клиент для OpenWeather без раскрытия параметров запроса в ошибках."""

import os
import time

import requests
from dotenv import load_dotenv


class ApiError(RuntimeError):
    """Ошибка запроса к OpenWeather."""

    def __init__(self, message, network_error=False):
        super().__init__(message)
        self.network_error = network_error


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
    for attempt in range(4):
        try:
            response = requests.get(url, params=params, timeout=timeout)
            response.raise_for_status()
            return response.json()
        except requests.HTTPError as exc:
            status = exc.response.status_code if exc.response is not None else response.status_code
            if status == 429 and attempt < 3:
                time.sleep(2 ** attempt)
                continue
            raise ApiError(f"Ошибка OpenWeather HTTP {status}") from None
        except (requests.Timeout, requests.ConnectionError) as exc:
            if attempt < 3:
                time.sleep(2 ** attempt)
                continue
            message = ("Превышено время ожидания OpenWeather" if isinstance(exc, requests.Timeout)
                       else "Сетевая ошибка при обращении к OpenWeather")
            raise ApiError(message, network_error=True) from None
        except requests.exceptions.JSONDecodeError:
            raise ApiError("Некорректный JSON в ответе OpenWeather") from None
        except requests.RequestException:
            raise ApiError("Ошибка запроса к OpenWeather") from None
