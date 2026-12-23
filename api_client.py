"""Простые GET и POST запросы с понятными сообщениями об ошибках."""

import requests


def get(url, params=None, timeout=10):
    """Получить JSON по HTTP GET."""
    return _request(requests.get, url, params=params, timeout=timeout)


def post(url, data=None, timeout=10):
    """Отправить JSON по HTTP POST и получить JSON ответа."""
    return _request(requests.post, url, json=data, timeout=timeout)


def _request(send, url, **kwargs):
    try:
        response = send(url, **kwargs)
        response.raise_for_status()
        result = response.json()
    except (requests.exceptions.InvalidURL, requests.exceptions.MissingSchema,
            requests.exceptions.InvalidSchema) as exc:
        raise RuntimeError(f"Некорректный адрес URL: {url}") from exc
    except requests.Timeout as exc:
        raise RuntimeError(f"Превышено время ожидания ответа: {url}") from exc
    except requests.ConnectionError as exc:
        raise RuntimeError(f"Ошибка соединения с сервером: {url}") from exc
    except requests.HTTPError as exc:
        status = exc.response.status_code if exc.response is not None else response.status_code
        raise RuntimeError(f"Ошибка HTTP {status}: {url}") from exc
    except requests.exceptions.JSONDecodeError as exc:
        if response.text == "":
            raise RuntimeError(f"Пустой ответ сервера: {url}") from exc
        raise RuntimeError(f"Некорректный JSON в ответе: {url}") from exc
    except requests.RequestException as exc:
        raise RuntimeError(f"Ошибка запроса: {url}: {exc}") from exc

    if result is None or result == "" or result == [] or result == {}:
        raise RuntimeError(f"Пустой JSON в ответе: {url}")
    return result
