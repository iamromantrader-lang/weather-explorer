"""Проверки прогноза без сетевых обращений."""

from datetime import datetime, timezone
from unittest.mock import patch

import pytest

import api_client
import forecast
import weather


@pytest.fixture(autouse=True)
def isolated_forecast_cache(tmp_path, monkeypatch):
    monkeypatch.setattr(forecast.storage, "FORECAST_CACHE_FILE", tmp_path / "forecast_cache.json")


def entry(timestamp, temp=5, description="ясно", pop=0.25, **extra):
    result = {"dt": timestamp, "main": {"temp": temp, "feels_like": temp - 2,
              "humidity": 60, "pressure": 1010}, "weather": [{"description": description}],
              "wind": {"speed": 4, "deg": 45, "gust": 7}, "pop": pop}
    result.update(extra)
    return result


def response(entries, offset=0, name="District"):
    return {"city": {"name": name, "timezone": offset}, "list": entries}


def fetch(data, now=datetime(2025, 1, 1, tzinfo=timezone.utc)):
    with patch.object(forecast.api_client, "get_api_key", return_value="test"), \
         patch.object(forecast.api_client, "get", return_value=data) as send:
        result = forecast.get_forecast_by_coordinates(0, 0, now=now)
    return result, send


def test_success_and_request_parameters():
    result, send = fetch(response([entry(1735729200, rain={"3h": 1.5}, snow={"3h": 0.3})], 10800))
    assert send.call_args.args[0].endswith("/data/2.5/forecast")
    assert send.call_args.kwargs["params"] == {"lat": 0, "lon": 0,
        "units": "metric", "lang": "ru", "appid": "test"}
    item = result["intervals"][0]
    assert item["date"] == "2025-01-01"
    assert item["local_time"].endswith("+03:00")
    assert (item["temperature"], item["feels_like"], item["description"]) == (5, 3, "ясно")
    assert (item["humidity"], item["pressure"], item["wind_speed"]) == (60, 1010, 4)
    assert (item["wind_direction_degrees"], item["wind_direction"], item["wind_gust"]) == (45, "СВ", 7)
    assert (item["precipitation_probability"], item["rain_3h"], item["snow_3h"]) == (25, 1.5, 0.3)


def test_city_and_coordinate_lookup():
    with patch.object(forecast.weather, "_geocode", return_value=(1, 2, "City")) as geo, \
         patch.object(forecast, "get_forecast_by_coordinates", return_value={"city": "District"}) as get:
        assert forecast.get_forecast(city=" City ")["city"] == "City"
        geo.assert_called_once_with(" City ")
        get.assert_called_once_with(1, 2, now=None)
        assert forecast.get_forecast(latitude=0, longitude=0) == {"city": "District"}
        get.assert_called_with(0, 0, now=None)


def test_forty_intervals_and_next_24_hours():
    start = 1735700400
    result, _ = fetch(response([entry(start + 10800 * i) for i in range(40)]),
                      datetime.fromtimestamp(start, timezone.utc))
    assert len(result["intervals"]) == 40
    assert len(result["next_24_hours"]) == 8
    assert result["next_24_hours"][0]["timestamp"] == start + 10800
    assert result["next_24_hours"][-1]["timestamp"] == start + 86400
    assert len(result["daily"]) == 5
    assert result["daily"][0]["complete"] is False
    assert result["daily"][1]["complete"] is True


@pytest.mark.parametrize("offset, first_date", [(0, "2025-01-01"),
    (19800, "2025-01-02"), (-12600, "2025-01-01")])
def test_midnight_and_timezones(offset, first_date):
    timestamp = int(datetime(2025, 1, 1, 21, tzinfo=timezone.utc).timestamp())
    result, _ = fetch(response([entry(timestamp), entry(timestamp + 10800)], offset))
    assert result["intervals"][0]["date"] == first_date
    assert result["intervals"][0]["local_time"].endswith(
        {0: "+00:00", 19800: "+05:30", -12600: "-03:30"}[offset])
    assert result["daily"][0]["complete"] is False


def test_daily_aggregation_and_missing_optional_values():
    start = 1735689600
    entries = [entry(start + 10800 * i, temp=i, description="дождь" if i < 5 else "ясно",
                     pop=i / 10, **({"rain": {"3h": 1}} if i < 2 else {})) for i in range(8)]
    entries[2].pop("pop")
    entries[3]["wind"] = {"speed": 4}
    result, _ = fetch(response(entries))
    day = result["daily"][0]
    assert day["complete"] is True
    assert day["temperature_min"] == 0 and day["temperature_max"] == 7
    assert day["description"] == "дождь"
    assert day["precipitation_probability_max"] == pytest.approx(70)
    assert day["rain_total"] == 2
    assert "snow_total" not in day
    assert "precipitation_probability" not in result["intervals"][2]
    assert "wind_gust" not in result["intervals"][3]


@pytest.mark.parametrize("data", [{}, {"city": {"name": "A", "timezone": 0}, "list": []},
    response([{}]), response([entry(0, pop=1.5)]), response([entry(0), entry(0)])])
def test_invalid_response(data):
    with pytest.raises(forecast.ForecastError, match="прогноза"):
        fetch(data)


@pytest.mark.parametrize("kwargs", [{}, {"latitude": 0}, {"city": "A", "longitude": 0}])
def test_invalid_lookup(kwargs):
    with pytest.raises(weather.WeatherError):
        forecast.get_forecast(**kwargs)


@pytest.mark.parametrize("error", [api_client.ApiError("Сетевая ошибка", network_error=True),
                                      api_client.ApiError("Ошибка OpenWeather HTTP 401")])
def test_client_errors_pass_through(error):
    with patch.object(forecast.api_client, "get_api_key", return_value="test"), \
         patch.object(forecast.api_client, "get", side_effect=error):
        with pytest.raises(api_client.ApiError) as caught:
            forecast.get_forecast_by_coordinates(0, 0)
    assert caught.value is error
