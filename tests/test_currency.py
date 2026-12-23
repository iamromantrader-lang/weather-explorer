from unittest.mock import patch

import pytest

import currency
import storage


RATES = {"USD": 1, "RUB": 92.4, "EUR": 0.92, "GBP": 0.78, "JPY": 150.2}


@pytest.fixture(autouse=True)
def isolated_cache(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "CACHE_FILE", tmp_path / "currency_rate.json")


def response(**overrides):
    return {"result": "success", "base_code": "USD", "rates": RATES.copy(), **overrides}


def test_normalizes_base_and_returns_full_rates_mapping():
    payload = response()
    with patch.object(currency.api_client, "get", return_value=payload) as get:
        assert currency.get_currency_rates(" usd ") == RATES
    get.assert_called_once_with("https://open.er-api.com/v6/latest/USD")


@pytest.mark.parametrize("base", ["", " ", "US", "USDD", "U/D", "123", "€UR", None, 42])
def test_rejects_bad_base_without_request(base):
    with patch.object(currency.api_client, "get") as get:
        with pytest.raises(ValueError, match="код валюты"):
            currency.get_currency_rates(base)
    get.assert_not_called()


@pytest.mark.parametrize("payload", [
    [],
    {"result": "error", "base_code": "USD", "rates": RATES},
    response(base_code="EUR"),
    response(base_code=None),
    response(rates=None),
    response(rates={}),
    response(rates={"USD": 1, "EUR": 0.9, "GBP": 0.8}),
    response(rates={"RUB": 92, "EUR": 0.9, "GBP": 0.8}),
    response(rates={**RATES, "USD": 0.99}),
])
def test_rejects_bad_response_envelope(payload):
    with patch.object(currency.api_client, "get", return_value=payload):
        with pytest.raises(ValueError, match="API"):
            currency.get_currency_rates("USD")


@pytest.mark.parametrize("bad_rate", [None, "0.9", True, 0, -1, float("nan"), float("inf"), -10**1000])
def test_rejects_invalid_rate_values(bad_rate):
    with patch.object(currency.api_client, "get", return_value=response(rates={**RATES, "JPY": bad_rate})):
        with pytest.raises(ValueError, match="курс"):
            currency.get_currency_rates("USD")


@pytest.mark.parametrize("code", ["eu", "EURO", "€UR", 1])
def test_rejects_invalid_rate_codes(code):
    with patch.object(currency.api_client, "get", return_value=response(rates={**RATES, code: 1})):
        with pytest.raises(ValueError, match="курс"):
            currency.get_currency_rates("USD")


def test_propagates_http_errors():
    with patch.object(currency.api_client, "get", side_effect=RuntimeError("Ошибка HTTP 503")):
        with pytest.raises(RuntimeError, match="HTTP 503"):
            currency.get_currency_rates("USD")


def test_accepts_large_positive_integer_rate_without_overflow():
    rates = {**RATES, "JPY": 10**1000}
    with patch.object(currency.api_client, "get", return_value=response(rates=rates)):
        assert currency.get_currency_rates("USD") == rates
