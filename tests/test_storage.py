import json
import time
from unittest.mock import patch

import pytest

import currency
import storage


RATES = {"USD": 1, "RUB": 90, "EUR": 0.9, "GBP": 0.8}


@pytest.fixture(autouse=True)
def isolated_cache(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "CACHE_FILE", tmp_path / "currency_rate.json")


def payload(base="USD", rates=None):
    return {"result": "success", "base_code": base, "rates": rates or RATES}


def test_save_creates_json_and_read_restores_data():
    storage.save_rates("USD", RATES)
    data = json.loads(storage.CACHE_FILE.read_text())
    assert data["base_code"] == "USD"
    assert data["rates"] == RATES
    assert abs(time.time() - data["fetched_at"]) < 5
    assert storage.load_rates("USD") == RATES


def test_fresh_cache_skips_http():
    storage.save_rates("USD", RATES)
    with patch.object(currency.api_client, "get") as get:
        assert currency.get_currency_rates("USD") == RATES
    get.assert_not_called()


@pytest.mark.parametrize("cached", [None, "broken", {"base_code": "USD", "rates": RATES, "fetched_at": 0},
                                      {"base_code": "EUR", "rates": RATES, "fetched_at": time.time()},
                                      {"base_code": "USD", "rates": [], "fetched_at": time.time()},
                                      {"base_code": "USD", "rates": {**RATES, "GBP": -1}, "fetched_at": time.time()}])
def test_invalid_or_missing_cache_fetches_fresh(cached):
    if cached is not None:
        storage.CACHE_FILE.write_text(cached if isinstance(cached, str) else json.dumps(cached))
    with patch.object(currency.api_client, "get", return_value=payload()) as get:
        assert currency.get_currency_rates("USD") == RATES
    get.assert_called_once()
    assert storage.load_rates("USD") == RATES


def test_exactly_24_hours_is_expired(monkeypatch):
    storage.save_rates("USD", RATES)
    fetched = json.loads(storage.CACHE_FILE.read_text())["fetched_at"]
    monkeypatch.setattr(storage.time, "time", lambda: fetched + storage.CACHE_LIFETIME)
    assert storage.load_rates("USD") is None


def test_other_base_fetches_and_replaces_cache():
    storage.save_rates("USD", RATES)
    eur_rates = {"USD": 1.1, "RUB": 100, "EUR": 1, "GBP": 0.88}
    with patch.object(currency.api_client, "get", return_value=payload("EUR", eur_rates)) as get:
        assert currency.get_currency_rates("EUR") == eur_rates
    get.assert_called_once_with("https://open.er-api.com/v6/latest/EUR")
    assert storage.load_rates("EUR") == eur_rates


def test_read_error_fetches_fresh():
    with patch.object(type(storage.CACHE_FILE), "open", side_effect=OSError("denied")):
        with patch.object(currency.api_client, "get", return_value=payload()):
            assert currency.get_currency_rates("USD") == RATES


def test_write_error_is_reported_and_old_cache_preserved():
    storage.save_rates("USD", RATES)
    before = storage.CACHE_FILE.read_bytes()
    with patch.object(storage.os, "replace", side_effect=OSError("denied")):
        with patch.object(currency.api_client, "get", return_value=payload("EUR", {**RATES, "EUR": 1})):
            with pytest.raises(RuntimeError, match="сохранить кэш"):
                currency.get_currency_rates("EUR")
    assert storage.CACHE_FILE.read_bytes() == before
    assert list(storage.CACHE_FILE.parent.glob("currency_rate.*.tmp")) == []


def test_api_failure_preserves_valid_cache():
    storage.save_rates("USD", RATES)
    before = storage.CACHE_FILE.read_bytes()
    with patch.object(currency.api_client, "get", side_effect=RuntimeError("нет сети")):
        with pytest.raises(RuntimeError, match="нет сети"):
            currency.get_currency_rates("EUR")
    assert storage.CACHE_FILE.read_bytes() == before
