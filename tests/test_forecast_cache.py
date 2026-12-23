from datetime import datetime, timezone
from unittest.mock import patch
import json

import pytest

import cli
import forecast
import storage
from api_client import ApiError


CITY = {"name": "London", "country": "GB", "lat": 51.5, "lon": -0.1}
INTERVALS = [{"timestamp": 1100, "date": "1970-01-01",
              "local_time": "1970-01-01T00:18:20+00:00", "temperature": 5,
              "feels_like": 3, "description": "ясно", "humidity": 60,
              "pressure": 1010, "wind_speed": 2},
             {"timestamp": 11000, "date": "1970-01-01",
              "local_time": "1970-01-01T03:03:20+00:00", "temperature": 6,
              "feels_like": 4, "description": "ясно", "humidity": 60,
              "pressure": 1010, "wind_speed": 2}]


def test_save_load_expiry_identity_and_independence(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "FORECAST_CACHE_FILE", tmp_path / "forecast_cache.json")
    monkeypatch.setattr(storage, "CACHE_FILE", tmp_path / "weather_cache.json")
    assert storage.load_forecast(51.5, -0.1) is None
    with patch.object(storage.time, "time", return_value=1000):
        storage.save_forecast("London", "GB", 51.5, -0.1, 0, INTERVALS)
    text = storage.FORECAST_CACHE_FILE.read_text()
    assert "appid" not in text and "OPENWEATHER_API_KEY" not in text
    assert not storage.CACHE_FILE.exists()
    weather_data = {"city": "London", "temperature": 1, "feels_like": 0,
                    "description": "ясно", "humidity": 50, "pressure": 1000,
                    "wind_speed": 2}
    with patch.object(storage.time, "time", return_value=1000):
        storage.save_weather("London", 51.5, -0.1, weather_data)
    assert storage.CACHE_FILE.exists()
    with patch.object(storage.time, "time", return_value=1100):
        cached = storage.load_forecast(51.5, -0.1, city="London", country="GB")
        assert cached[0]["intervals"] == INTERVALS and cached[1] == 1000
        assert storage.load_forecast(43, -81.2, city="London", country="CA") is None
        assert storage.load_forecast(51.5, -0.1, city="London", country="CA") is None
        assert storage.load_forecast(51.5, -0.1, city="Paris", country="GB") is None
    with patch.object(storage.time, "time", return_value=11799):
        assert storage.load_forecast(51.5, -0.1) is not None
    with patch.object(storage.time, "time", return_value=11800):
        assert storage.load_forecast(51.5, -0.1) is None
    storage.FORECAST_CACHE_FILE.write_text("broken")
    assert storage.load_forecast(51.5, -0.1) is None


def test_cache_filters_past_intervals():
    data = {"city": "London", "timezone_offset": 0, "intervals": INTERVALS}
    result = forecast.from_cached(data, datetime.fromtimestamp(2000, timezone.utc))
    assert [item["timestamp"] for item in result["intervals"]] == [11000]
    assert [item["timestamp"] for item in result["next_24_hours"]] == [11000]
    assert result["daily"][0]["interval_count"] == 1


def test_cli_uses_cache_for_both_views_and_refusal(capsys):
    saved = ({"city": "London", "timezone_offset": 0, "intervals": INTERVALS}, 1000)
    result = {"city": "London", "daily": [], "next_24_hours": []}
    with patch("builtins.input", side_effect=["3", "1", "London", "д", "4", "1", "London", "н", "6"]), \
         patch.object(cli, "find_cities", return_value=[CITY]), \
         patch.object(cli.forecast, "get_forecast", side_effect=ApiError("Ошибка OpenWeather HTTP 429")), \
         patch.object(cli.storage, "load_forecast", return_value=saved) as load, \
         patch.object(cli.forecast, "from_cached", return_value=result):
        cli.main()
    assert load.call_count == 2
    output = capsys.readouterr().out
    assert "Источник: прогнозный кэш" in output and "возраст:" in output
    assert "Ошибка OpenWeather HTTP 429" in output


def test_cli_network_error_without_cache(capsys):
    with patch("builtins.input", side_effect=["4", "2", "0", "0", "6"]), \
         patch.object(cli.forecast, "get_forecast", side_effect=ApiError("Сетевая ошибка", network_error=True)), \
         patch.object(cli.storage, "load_forecast", return_value=None):
        cli.main()
    assert "Сетевая ошибка" in capsys.readouterr().out


def test_successful_forecast_saves_normalized_intervals():
    raw = {"city": {"name": "London", "country": "GB", "timezone": 0},
           "list": [{"dt": 11000, "main": {"temp": 5, "feels_like": 3,
                    "humidity": 60, "pressure": 1010},
                    "weather": [{"description": "ясно"}], "wind": {"speed": 2}}]}
    with patch.object(forecast.api_client, "get_api_key", return_value="secret"), \
         patch.object(forecast.api_client, "get", return_value=raw), \
         patch.object(forecast.storage, "save_forecast") as save:
        forecast.get_forecast_by_coordinates(51.5, -0.1,
            now=datetime.fromtimestamp(1000, timezone.utc))
    args = save.call_args.args
    assert args[:5] == ("London", "GB", 51.5, -0.1, 0)
    assert args[5][0]["temperature"] == 5
    assert "secret" not in str(args)


def test_forecast_cache_name_aliases_and_old_format(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "FORECAST_CACHE_FILE", tmp_path / "forecast_cache.json")
    with patch.object(storage.time, "time", return_value=1000):
        storage.save_forecast("Saint Petersburg", "RU", 59.938732, 30.316229,
                              10800, INTERVALS, requested_city="Питер",
                              city_ru="Санкт-Петербург")
    with patch.object(storage.time, "time", return_value=1100):
        for name in ("Saint Petersburg", "  САНКТ-ПЕТЕРБУРГ  ", "питер"):
            data, _ = storage.load_forecast(city=name)
            assert data["city_ru"] == "Санкт-Петербург"
        assert storage.load_forecast(city="Москва") is None
        assert storage.load_forecast(55.75, 37.61) is None
        assert storage.load_forecast(city="Питер", country="US") is None
    with patch.object(storage.time, "time", return_value=11800):
        assert storage.load_forecast(city="Питер") is None
    with patch.object(storage.time, "time", return_value=1000):
        storage.save_forecast("Saint Petersburg", "RU", 59.938732, 30.316229,
                              10800, INTERVALS)
    with patch.object(storage.time, "time", return_value=1100):
        assert storage.load_forecast(city="Saint Petersburg") is not None
        assert storage.load_forecast(city="Санкт-Петербург") is None


def test_cli_offline_city_name_restores_russian_forecast(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(storage, "FORECAST_CACHE_FILE", tmp_path / "forecast_cache.json")
    storage.save_forecast("Saint Petersburg", "RU", 59.938732, 30.316229,
                          10800, INTERVALS, city_ru="Санкт-Петербург")
    with patch("builtins.input", side_effect=["3", "1", " санкт-петербург ", "д", "6"]), \
         patch.object(cli, "find_cities", side_effect=ApiError("Сетевая ошибка", network_error=True)), \
         patch.object(cli.forecast, "get_forecast") as get, \
         patch.object(cli.display, "show_forecast") as show:
        cli.main()
    get.assert_not_called()
    assert show.call_args.args[0]["city"] == "Санкт-Петербург"
    assert "Источник: прогнозный кэш" in capsys.readouterr().out


@pytest.mark.parametrize("field", ["country", "state"])
def test_corrupt_forecast_location_metadata_returns_to_menu(tmp_path, monkeypatch, capsys, field):
    monkeypatch.setattr(storage, "FORECAST_CACHE_FILE", tmp_path / "forecast_cache.json")
    storage.save_forecast("Moscow", "RU", 55.75, 37.61, 10800, INTERVALS)
    data = json.loads(storage.FORECAST_CACHE_FILE.read_text(encoding="utf-8"))
    data[field] = []
    storage.FORECAST_CACHE_FILE.write_text(json.dumps(data), encoding="utf-8")
    with patch("builtins.input", side_effect=["3", "1", "Moscow", "6"]), \
         patch.object(cli, "find_cities", side_effect=ApiError("Сетевая ошибка", network_error=True)):
        cli.main()
    output = capsys.readouterr().out
    assert "Сетевая ошибка" in output and "Выход." in output
