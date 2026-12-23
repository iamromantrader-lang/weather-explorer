from unittest.mock import patch

import pytest

import api_client
import weather

GOOD = {"name": "London", "weather": [{"description": "ясно"}],
        "main": {"temp": 12, "feels_like": 10, "humidity": 60, "pressure": 1012},
        "wind": {"speed": 3.5}}


def test_coordinates_request():
    with patch.object(weather.api_client, "get_api_key", return_value="test"), \
         patch.object(weather.api_client, "get", return_value=[{"lat": 0, "lon": -180, "name": "London"}]) as send:
        assert weather.get_coordinates(" London ") == (0, -180)
    assert send.call_args.kwargs["params"] == {"q": "London", "limit": 1, "appid": "test"}
    assert send.call_args.args[0].endswith("/geo/1.0/direct")


def test_weather_request_at_boundaries():
    with patch.object(weather.api_client, "get_api_key", return_value="test"), \
         patch.object(weather.api_client, "get", return_value=GOOD) as send:
        result = weather.get_weather_by_coordinates(-90, 180)
    assert result == {"city": "London", "temperature": 12, "feels_like": 10,
                      "description": "ясно", "humidity": 60, "pressure": 1012,
                      "wind_speed": 3.5}
    assert send.call_args.kwargs["params"] == {"lat": -90, "lon": 180,
          "units": "metric", "lang": "ru", "appid": "test"}
    assert send.call_args.args[0].endswith("/data/2.5/weather")


def test_current_weather_by_city():
    with patch.object(weather, "_geocode", return_value=(0, 0, "London")) as geo, \
         patch.object(weather, "get_weather_by_coordinates", return_value={"city": "District"}) as current, \
         patch.object(weather.storage, "save_weather") as save:
        assert weather.get_current_weather(city="London") == {"city": "London"}
    geo.assert_called_once_with("London")
    save.assert_called_once_with("London", 0.0, 0.0, {"city": "London"})
    current.assert_called_once_with(0, 0)


def test_current_weather_by_zero_coordinates():
    with patch.object(weather, "get_weather_by_coordinates", return_value=GOOD) as current:
        assert weather.get_current_weather(latitude=0, longitude=0) == GOOD
    current.assert_called_once_with(0, 0)


@pytest.mark.parametrize("city", ["", "  ", None, 123])
def test_empty_or_invalid_city(city):
    with pytest.raises(weather.WeatherError, match="город"):
        weather.get_coordinates(city)


def test_city_not_found():
    with patch.object(weather.api_client, "get_api_key", return_value="test"), \
         patch.object(weather.api_client, "get", return_value=[]):
        with pytest.raises(weather.WeatherError, match="не найден"):
            weather.get_coordinates("Unknown")


@pytest.mark.parametrize("value", [-91, 91, float("nan"), float("inf"), True, "bad", None])
def test_invalid_latitude(value):
    with pytest.raises(weather.WeatherError, match="широта"):
        weather.get_weather_by_coordinates(value, 0)


@pytest.mark.parametrize("value", [-181, 181, float("nan"), False])
def test_invalid_longitude(value):
    with pytest.raises(weather.WeatherError, match="долгота"):
        weather.get_weather_by_coordinates(0, value)


@pytest.mark.parametrize("kwargs", [{}, {"latitude": 0}, {"longitude": 0},
                                    {"city": "London", "latitude": 0, "longitude": 0}])
def test_incomplete_or_conflicting_input(kwargs):
    with pytest.raises(weather.WeatherError):
        weather.get_current_weather(**kwargs)


@pytest.mark.parametrize("data", [{}, [{"lat": 1}], [{"lat": 91, "lon": 0}]])
def test_bad_geocoding_data(data):
    with patch.object(weather.api_client, "get_api_key", return_value="test"), \
         patch.object(weather.api_client, "get", return_value=data):
        with pytest.raises(weather.WeatherError, match="геокодирования"):
            weather.get_coordinates("London")


@pytest.mark.parametrize("data", [{}, {**GOOD, "weather": []},
                                  {**GOOD, "main": {"temp": "12"}}])
def test_bad_weather_data(data):
    with patch.object(weather.api_client, "get_api_key", return_value="test"), \
         patch.object(weather.api_client, "get", return_value=data):
        with pytest.raises(weather.WeatherError, match="данные погоды"):
            weather.get_weather_by_coordinates(0, 0)


def test_missing_api_key():
    with patch.object(weather.api_client, "get_api_key", side_effect=api_client.ApiError("Не задан OPENWEATHER_API_KEY")), \
         patch.object(weather.api_client, "get") as send:
        with pytest.raises(api_client.ApiError, match="OPENWEATHER_API_KEY"):
            weather.get_current_weather(latitude=0, longitude=0)
    send.assert_not_called()


def test_geocoding_name_overrides_weather_locality():
    place = [{"name": "Санкт-Петербург", "lat": 59.938732, "lon": 30.316229}]
    local_weather = {**GOOD, "name": "Новая Голландия"}
    with patch.object(weather.api_client, "get_api_key", return_value="test"), \
         patch.object(weather.api_client, "get", side_effect=[place, local_weather]), \
         patch.object(weather.storage, "save_weather") as save:
        result = weather.get_current_weather(city="Saint Petersburg")
    assert result["city"] == "Санкт-Петербург"
    save.assert_called_once_with("Saint Petersburg", 59.938732, 30.316229, result)


def test_direct_coordinates_keep_weather_locality():
    with patch.object(weather.api_client, "get_api_key", return_value="test"), \
         patch.object(weather.api_client, "get", return_value={**GOOD, "name": "Новая Голландия"}), \
         patch.object(weather.storage, "save_weather") as save:
        result = weather.get_current_weather(latitude=59.938732, longitude=30.316229)
    assert result["city"] == "Новая Голландия"
    save.assert_called_once_with(None, 59.938732, 30.316229, result)
