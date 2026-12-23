from decimal import Decimal
from unittest.mock import patch

import cli
import main


def test_rates_default_base_and_return_to_menu(capsys):
    with patch("builtins.input", side_effect=["1", "", "3"]), patch.object(cli, "get_currency_rates", return_value={"RUB": 90, "EUR": 0.9, "GBP": 0.8}) as get:
        main.main()
    output = capsys.readouterr().out
    get.assert_called_once_with("USD")
    assert all(f"{code}:" in output for code in ("RUB", "EUR", "GBP"))
    assert output.count("CURRENCY EXPLORER v1.0") == 2
    assert "Выход." in output


def test_conversion_and_return_to_menu(capsys):
    with patch("builtins.input", side_effect=["2", " usd ", " rub ", "2", "3"]), patch.object(cli, "convert_currency", return_value=Decimal("180.1234")) as convert:
        main.main()
    convert.assert_called_once_with("2", " usd ", " rub ")
    output = capsys.readouterr().out
    assert "USD → RUB: 180.1234" in output
    assert output.count("CURRENCY EXPLORER v1.0") == 2


def test_wrong_choice_and_api_errors_do_not_exit(capsys):
    with patch("builtins.input", side_effect=["9", "1", "USD", "2", "USD", "RUB", "oops", "3"]), \
         patch.object(cli, "get_currency_rates", side_effect=RuntimeError("Ошибка HTTP 503")), \
         patch.object(cli, "convert_currency", side_effect=ValueError("Укажите корректную сумму")):
        main.main()
    output = capsys.readouterr().out
    assert "Неизвестный пункт меню" in output
    assert "Ошибка HTTP 503" in output
    assert "Укажите корректную сумму" in output
    assert output.count("CURRENCY EXPLORER v1.0") == 4


def test_eof_exits_cleanly(capsys):
    with patch("builtins.input", side_effect=EOFError):
        main.main()
    assert "Выход." in capsys.readouterr().out
