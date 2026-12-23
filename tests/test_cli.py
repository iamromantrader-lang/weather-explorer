from unittest.mock import patch
import os

import pytest
from colorama import Fore

import cli
from api_client import ApiError
from weather import WeatherError

WEATHER = {"city": "London", "temperature": 12, "feels_like": 10,
           "description": "ясно", "humidity": 60, "pressure": 1012,
           "wind_speed": 3.5}


def run_menu(inputs, result=WEATHER, error=None):
    with patch("builtins.input", side_effect=inputs), \
         patch.object(cli, "get_current_weather", side_effect=error, return_value=result) as get_weather, \
         patch.object(cli, "find_cities", return_value=[{"name": "London", "country": "GB", "lat": 51.5, "lon": -0.1}]):
        cli.main()
    return get_weather


def test_city_and_result(capsys):
    get_weather = run_menu(["1", "London", "6"])
    get_weather.assert_called_once_with(selected_city={"name": "London", "country": "GB", "lat": 51.5, "lon": -0.1})
    output = capsys.readouterr().out
    for text in ("WEATHER EXPLORER v1.1.1", "Текущая погода по городу",
                 "Текущая погода по координатам", "Город: ", "London", "+12,0 °C", "+10,0 °C",
                 "ясно", "60%", "1012 гПа", "3,5 м/с"):
        assert text in output
    if not os.environ.get("NO_COLOR"):
        assert Fore.GREEN in output and Fore.CYAN in output
    assert output.count("WEATHER EXPLORER v1.1.1") == 2


def test_coordinates_include_zero():
    get_weather = run_menu(["2", "0", "0", "6"])
    get_weather.assert_called_once_with(latitude="0", longitude="0")


@pytest.mark.parametrize("inputs, message", [
    (["9", "6"], "Неизвестный пункт"),
    (["1", " ", "6"], "Укажите название"),
    (["2", "", "0", "6"], "Укажите широту"),
])
def test_warnings_return_to_menu(inputs, message, capsys):
    get_weather = run_menu(inputs)
    get_weather.assert_not_called()
    output = capsys.readouterr().out
    assert message in output
    if not os.environ.get("NO_COLOR"):
        assert Fore.YELLOW in output
    assert output.count("WEATHER EXPLORER v1.1.1") == 2


@pytest.mark.parametrize("error", [WeatherError("Некорректная широта"),
                                   ApiError("Ошибка OpenWeather HTTP 401")])
def test_errors_return_to_menu(error, capsys):
    run_menu(["2", "999", "0", "6"], error=error)
    output = capsys.readouterr().out
    assert str(error) in output
    if not os.environ.get("NO_COLOR"):
        assert Fore.RED in output
    assert output.count("WEATHER EXPLORER v1.1.1") == 2


def test_missing_key_returns_to_menu(capsys):
    run_menu(["1", "London", "6"], error=ApiError("Не задан OPENWEATHER_API_KEY"))
    assert "OPENWEATHER_API_KEY" in capsys.readouterr().out


def test_eof_exits_cleanly(capsys):
    run_menu([EOFError()])
    assert "Выход." in capsys.readouterr().out


def test_offers_matching_cache_after_network_failure(capsys):
    with patch("builtins.input", side_effect=["1", "London", "д", "6"]), \
         patch.object(cli, "get_current_weather", side_effect=ApiError("Сетевая ошибка", network_error=True)), \
         patch.object(cli.storage, "load_weather", return_value=(WEATHER, 1000)) as load, \
         patch.object(cli, "find_cities", return_value=[{"name": "London", "country": "GB", "lat": 51.5, "lon": -0.1}]):
        cli.main()
    load.assert_called_once_with(lat=51.5, lon=-0.1)
    output = capsys.readouterr().out
    assert "Сохранённые данные" in output and "Город: " in output and "London" in output


def test_no_cache_shows_network_error(capsys):
    with patch("builtins.input", side_effect=["2", "0", "0", "6"]), \
         patch.object(cli, "get_current_weather", side_effect=ApiError("Сетевая ошибка", network_error=True)), \
         patch.object(cli.storage, "load_weather", return_value=None):
        cli.main()
    assert "Сетевая ошибка" in capsys.readouterr().out


def test_invalid_cached_weather_returns_to_menu(capsys):
    damaged = {**WEATHER, "sunrise": "invalid"}
    with patch("builtins.input", side_effect=["2", "0", "0", "д", "6"]), \
         patch.object(cli, "get_current_weather",
                      side_effect=ApiError("Сетевая ошибка", network_error=True)), \
         patch.object(cli.storage, "load_weather", return_value=(damaged, 1000)):
        cli.main()
    output = capsys.readouterr().out
    assert "Сохранённые данные повреждены." in output
    assert "Сетевая ошибка" in output
    assert "Выход." in output


def test_city_cache_uses_requested_name_after_locality_mismatch(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli.storage, "CACHE_FILE", tmp_path / "weather_cache.json")
    weather = {**WEATHER, "city": "Saint Petersburg"}
    cli.storage.save_weather("Saint Petersburg", 59.938732, 30.316229, weather)
    with patch("builtins.input", side_effect=["1", "Saint Petersburg", "д", "6"]), \
         patch.object(cli, "get_current_weather", side_effect=ApiError("Сетевая ошибка", network_error=True)), \
         patch.object(cli, "find_cities", return_value=[{"name": "Saint Petersburg", "country": "RU", "lat": 59.938732, "lon": 30.316229}]):
        cli.main()
    output = capsys.readouterr().out
    assert "Сохранённые данные" in output
    assert "Город: " in output and "Saint Petersburg" in output
    assert cli.storage.load_weather(city="Новая Голландия") is None
    assert cli.storage.load_weather(lat=59.938732, lon=30.316229) is not None
