"""Файловый кэш валютных курсов."""

import json
import os
import tempfile
import time
from pathlib import Path


CACHE_FILE = Path(__file__).with_name("currency_rate.json")
CACHE_LIFETIME = 24 * 60 * 60


def load_rates(base: str):
    """Вернуть актуальные данные кэша или None."""
    try:
        with CACHE_FILE.open(encoding="utf-8") as file:
            data = json.load(file)
    except (OSError, UnicodeError, ValueError):
        return None
    if not isinstance(data, dict) or data.get("base_code") != base:
        return None
    timestamp = data.get("fetched_at")
    if not isinstance(timestamp, (int, float)) or isinstance(timestamp, bool):
        return None
    age = time.time() - timestamp
    if not 0 <= age < CACHE_LIFETIME:
        return None
    return data.get("rates")


def save_rates(base: str, rates: dict):
    """Атомарно сохранить базу, курсы и время получения."""
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=CACHE_FILE.parent,
                                         prefix="currency_rate.", suffix=".tmp", delete=False) as file:
            temporary = Path(file.name)
            json.dump({"base_code": base, "rates": rates, "fetched_at": time.time()}, file)
        os.replace(temporary, CACHE_FILE)
    except (OSError, TypeError, ValueError) as exc:
        if temporary is not None:
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                pass
        raise RuntimeError("Не удалось сохранить кэш курсов валют.") from exc
