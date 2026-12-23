from decimal import Decimal
from unittest.mock import patch

import pytest

import currency
import storage


RATES = {"USD": 1, "RUB": 90.123456, "EUR": 0.9, "GBP": 0.8}


@pytest.fixture(autouse=True)
def isolated_cache(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "CACHE_FILE", tmp_path / "currency_rate.json")


@pytest.mark.parametrize("amount,source,target,target_rate,expected", [
    ("2", "USD", "RUB", 90.123456, "180.2469"),
    ("10", "EUR", "GBP", 0.888888, "8.8889"),
    ("2", "RUB", "USD", 0.011111, "0.0222"),
    ("1.25", "USD", "USD", 1, "1.2500"),
    ("0", "USD", "EUR", 0.9, "0.0000"),
    ("0.1", "USD", "EUR", 0.9, "0.0900"),
])
def test_conversion_with_fixed_rates(amount, source, target, target_rate, expected):
    rates = {**RATES, source: 1, target: target_rate}
    with patch.object(currency, "get_currency_rates", return_value=rates):
        assert currency.convert_currency(amount, f" {source.lower()} ", f" {target.lower()} ") == Decimal(expected)


@pytest.mark.parametrize("amount", ["", "  ", "abc", "-1", "NaN", "Infinity", "-Infinity", None, True])
def test_invalid_amount(amount):
    with patch.object(currency, "get_currency_rates") as get:
        with pytest.raises(ValueError, match="сумму|Сумма"):
            currency.convert_currency(amount, "USD", "EUR")
    get.assert_not_called()


@pytest.mark.parametrize("source,target", [("XX", "USD"), ("USD", "XYZ"), ("", "USD"), ("USD", None)])
def test_invalid_currency(source, target):
    with patch.object(currency, "get_currency_rates", return_value=RATES):
        with pytest.raises(ValueError, match="валюты|Валюта"):
            currency.convert_currency("1", source, target)


def test_fresh_cache_skips_http():
    storage.save_rates("USD", RATES)
    with patch.object(currency.api_client, "get") as get:
        assert currency.convert_currency("2", "USD", "EUR") == Decimal("1.8000")
    get.assert_not_called()


def test_api_failure_is_propagated():
    with patch.object(currency.api_client, "get", side_effect=RuntimeError("Ошибка соединения")):
        with pytest.raises(RuntimeError, match="соединения"):
            currency.convert_currency("1", "USD", "EUR")
