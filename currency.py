"""Курсы валют из ExchangeRate-API."""

import math
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

import api_client
import storage


BASE_URL = "https://open.er-api.com/v6/latest"
DISPLAY_CURRENCIES = ("RUB", "EUR", "GBP")


def get_currency_rates(base: str) -> dict[str, int | float]:
    """Вернуть все курсы для базовой валюты, включая RUB, EUR и GBP.

    Ключи результата — трехбуквенные коды валют, значения — положительные
    конечные числа. Один экземпляр базовой валюты равен указанному курсу.
    """
    if not isinstance(base, str):
        raise ValueError("Укажите трехбуквенный код валюты.")
    base = base.strip().upper()
    if len(base) != 3 or not base.isascii() or not base.isalpha():
        raise ValueError("Укажите трехбуквенный код валюты.")

    cached = storage.load_rates(base)
    if cached is not None:
        try:
            _validate_rates(cached, base)
        except ValueError:
            pass
        else:
            return cached

    data = api_client.get(f"{BASE_URL}/{base}")
    if not isinstance(data, dict) or data.get("result") != "success" or data.get("base_code") != base:
        raise ValueError("Ошибка данных API: курсы валют недоступны.")
    rates = data.get("rates")
    _validate_rates(rates, base)
    storage.save_rates(base, rates)
    return rates


def _validate_rates(rates, base):
    if not isinstance(rates, dict) or not rates or any(code not in rates for code in (*DISPLAY_CURRENCIES, base)):
        raise ValueError("Ошибка данных API: отсутствуют курсы валют.")
    for code, rate in rates.items():
        if (not isinstance(code, str) or len(code) != 3 or not code.isascii() or not code.isalpha()
                or code != code.upper() or isinstance(rate, bool) or not isinstance(rate, (int, float))
                or (isinstance(rate, float) and not math.isfinite(rate)) or rate <= 0):
            raise ValueError("Ошибка данных API: некорректный курс валюты.")
    if rates[base] != 1:
        raise ValueError("Ошибка данных API: некорректный курс базовой валюты.")


def convert_currency(amount, from_currency, to_currency) -> Decimal:
    """Конвертировать сумму по курсу исходной валюты с точностью 0,0001."""
    if isinstance(amount, bool) or not isinstance(amount, (str, int, float, Decimal)):
        raise ValueError("Укажите корректную сумму.")
    try:
        value = Decimal(str(amount).strip())
    except InvalidOperation as exc:
        raise ValueError("Укажите корректную сумму.") from exc
    if not value.is_finite() or value < 0:
        raise ValueError("Сумма должна быть неотрицательным конечным числом.")

    codes = []
    for code in (from_currency, to_currency):
        if not isinstance(code, str):
            raise ValueError("Укажите трехбуквенный код валюты.")
        code = code.strip().upper()
        if len(code) != 3 or not code.isascii() or not code.isalpha():
            raise ValueError("Укажите трехбуквенный код валюты.")
        codes.append(code)
    source, target = codes
    rates = get_currency_rates(source)
    if source not in rates:
        raise ValueError(f"Валюта {source} не найдена.")
    if target not in rates:
        raise ValueError(f"Валюта {target} не найдена.")
    try:
        return (value * Decimal(str(rates[target]))).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
    except InvalidOperation as exc:
        raise ValueError("Сумма слишком велика для конвертации.") from exc
