from unittest.mock import patch

import cli
from api_client import ApiError


PLACES = [{"name": "London", "state": "England", "country": "GB", "lat": 51.5, "lon": -0.1},
          {"name": "London", "country": "CA", "lat": 43.0, "lon": -81.2}]


def test_choose_second_city_without_regeocoding(capsys):
    report = {"city": "London", "temperature": 10, "feels_like": 8,
              "description": "ясно", "humidity": 60, "pressure": 1010, "wind_speed": 3}
    with patch("builtins.input", side_effect=["1", "London", "2", "6"]), \
         patch.object(cli, "find_cities", return_value=PLACES) as find, \
         patch.object(cli, "get_current_weather", return_value=report) as get:
        cli.main()
    find.assert_called_once_with("London")
    get.assert_called_once_with(selected_city=PLACES[1])
    output = capsys.readouterr().out
    assert "England" in output and "Канада" in output and "43.0000" in output
    assert "Рекомендации" in output


def test_cancel_and_invalid_selection(capsys):
    with patch("builtins.input", side_effect=["1", "London", "0", "1", "London", "9", "6"]), \
         patch.object(cli, "find_cities", return_value=PLACES), \
         patch.object(cli, "get_current_weather") as get:
        cli.main()
    get.assert_not_called()
    output = capsys.readouterr().out
    assert "Операция отменена" in output and "Укажите номер" in output


def test_daily_and_hourly_forecast_tables(capsys):
    result = {"city": "London", "daily": [{"date": "2025-01-01", "complete": False,
        "temperature_min": 1, "temperature_max": 6, "description": "дождь",
        "precipitation_probability_max": 75, "rain_total": 2}],
        "next_24_hours": [{"local_time": "2025-01-01T12:00:00+00:00", "temperature": 5,
        "description": "дождь", "precipitation_probability": 75,
        "feels_like": 3, "humidity": 80, "pressure": 1000, "wind_speed": 4}]}
    with patch("builtins.input", side_effect=["3", "2", "0", "0", "4", "2", "0", "0", "6"]), \
         patch.object(cli.forecast, "get_forecast", return_value=result) as get:
        cli.main()
    assert get.call_count == 2
    output = capsys.readouterr().out
    assert "Неполный день" in output and "ПРОГНОЗ НА 24 ЧАСА" in output
    assert "75" in output and "дождь" in output


def test_comparison_and_api_error_return_to_menu(capsys):
    result = {"cities": PLACES, "weather": [
        {"temperature": 5, "feels_like": 3, "description": "ясно", "humidity": 50,
         "pressure": 1010, "wind_speed": 2},
        {"temperature": 2, "feels_like": 0, "description": "дождь", "humidity": 70,
         "pressure": 1000, "wind_speed": 4}],
        "temperature_difference": 3, "warmer_city_index": 0}
    with patch("builtins.input", side_effect=["5", "London", "1", "London", "2", "6"]), \
         patch.object(cli, "find_cities", return_value=PLACES), \
         patch.object(cli.comparison, "compare_weather", return_value=result) as compare:
        cli.main()
    compare.assert_called_once_with(PLACES[0], PLACES[1])
    assert "Теплее" in capsys.readouterr().out
    with patch("builtins.input", side_effect=["3", "2", "0", "0", "6"]), \
         patch.object(cli.forecast, "get_forecast", side_effect=ApiError("Ошибка OpenWeather HTTP 401")):
        cli.main()
    assert "Ошибка OpenWeather HTTP 401" in capsys.readouterr().out
