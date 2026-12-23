from unittest.mock import patch

import pytest

import api_client
import comparison
import forecast
import storage
import weather


PLACES = [{"name": "London", "state": "England", "country": "GB", "lat": 51.5, "lon": -0.1},
          {"name": "London", "country": "CA", "lat": 43.0, "lon": -81.2}]


@pytest.mark.parametrize("found", [PLACES[:1], PLACES])
def test_find_cities_and_country_query(found):
    with patch.object(weather.api_client, "get_api_key", return_value="test"), \
         patch.object(weather.api_client, "get", return_value=found) as send:
        assert weather.find_cities(" London,GB ") == found
    assert send.call_args.kwargs["params"] == {"q": "London,GB", "limit": 5, "appid": "test"}
    assert weather.select_city(found) == found[0]
    assert weather.select_city(found, len(found)) == found[-1]


def test_missing_region_and_missing_results():
    assert "state" not in weather.validate_city(PLACES[1])
    with patch.object(weather.api_client, "get_api_key", return_value="test"), \
         patch.object(weather.api_client, "get", return_value=[]):
        with pytest.raises(weather.WeatherError, match="не найден"):
            weather.find_cities("Missing")


@pytest.mark.parametrize("number", [0, 3, True, "1"])
def test_invalid_selection(number):
    with pytest.raises(weather.WeatherError, match="выбор"):
        weather.select_city(PLACES, number)


def test_selected_city_skips_geocoding_for_weather_and_forecast():
    with patch.object(weather, "_geocode") as geo, \
         patch.object(weather, "get_weather_by_coordinates", return_value={"city": "District"}) as current, \
         patch.object(weather.storage, "save_weather") as save:
        assert weather.get_current_weather(selected_city=PLACES[1])["city"] == "London"
    geo.assert_not_called()
    current.assert_called_once_with(43.0, -81.2)
    save.assert_called_once_with("London", 43.0, -81.2, {"city": "London"},
                                 country="CA", state=None)
    with patch.object(forecast.weather, "_geocode") as geo, \
         patch.object(forecast, "get_forecast_by_coordinates", return_value={"city": "District"}) as get:
        assert forecast.get_forecast(selected_city=PLACES[1])["city"] == "London"
    geo.assert_not_called()
    get.assert_called_once_with(43.0, -81.2, now=None)


def test_same_name_cache_uses_coordinates(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "CACHE_FILE", tmp_path / "weather_cache.json")
    report = {"city": "London", "temperature": 1, "feels_like": 0,
              "description": "ясно", "humidity": 50, "pressure": 1000, "wind_speed": 2}
    with patch.object(storage.time, "time", return_value=1000):
        storage.save_weather("London", 51.5, -0.1, report)
    with patch.object(storage.time, "time", return_value=1100):
        assert storage.load_weather(lat=51.5, lon=-0.1)[0] == report
        assert storage.load_weather(lat=43.0, lon=-81.2) is None
        assert storage.load_weather(city="London", lat=43.0, lon=-81.2) is None


@pytest.mark.parametrize("temps, difference, warmer", [((3, -2), 5, 0),
    ((-5, -2), 3, 1), ((-2, -2), 0, None)])
def test_compare_weather(temps, difference, warmer):
    reports = [{"temperature": temps[0], "feels_like": 1, "description": "ясно",
                "humidity": 60, "pressure": 1010, "wind_speed": 3, "visibility_km": 7},
               {"temperature": temps[1], "feels_like": -3, "description": "дождь",
                "humidity": 70, "pressure": 1000, "wind_speed": 4}]
    with patch.object(comparison.weather, "get_current_weather", side_effect=reports) as get:
        result = comparison.compare_weather(*PLACES)
    assert get.call_count == 2
    assert result["temperature_difference"] == difference
    assert result["warmer_city_index"] == warmer
    assert result["weather"][0]["visibility_km"] == 7
    assert "visibility_km" not in result["weather"][1]


def test_second_city_api_error_does_not_return_comparison():
    with patch.object(comparison.weather, "get_current_weather",
                      side_effect=[{"temperature": 3}, api_client.ApiError("Ошибка OpenWeather HTTP 401")]):
        with pytest.raises(comparison.ComparisonError, match="London \\(CA\\)"):
            comparison.compare_weather(*PLACES)
