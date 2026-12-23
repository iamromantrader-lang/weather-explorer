from unittest.mock import patch

import pytest

import api_client
import weather


@pytest.fixture(autouse=True)
def isolated_weather_cache(tmp_path, monkeypatch):
    monkeypatch.setattr(weather.storage, "CACHE_FILE", tmp_path / "weather_cache.json")

GOOD = {"name": "London", "weather": [{"description": "ясно"}],
        "main": {"temp": 12, "feels_like": 10, "humidity": 60, "pressure": 1012},
        "wind": {"speed": 3.5}}


def test_coordinates_request():
    with patch.object(weather.api_client, "get_api_key", return_value="test"), \
         patch.object(weather.api_client, "get", return_value=[{"lat": 0, "lon": -180, "name": "London", "country": "GB"}]) as send:
        assert weather.get_coordinates(" London ") == (0, -180)
    assert send.call_args.kwargs["params"] == {"q": "London", "limit": 5, "appid": "test"}
    assert send.call_args.args[0].endswith("/geo/1.0/direct")


def test_weather_request_at_boundaries():
    with patch.object(weather.api_client, "get_api_key", return_value="test"), \
         patch.object(weather.api_client, "get", return_value=GOOD) as send:
        result = weather.get_weather_by_coordinates(-90, 180)
    assert result == {"city": "London", "temperature": 12, "feels_like": 10,
                      "description": "ясно", "humidity": 60, "pressure": 1012,
                      "wind_speed": 3.5, "pressure_mm_hg": 1012 * 0.7500617}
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
    place = [{"name": "Санкт-Петербург", "country": "RU", "lat": 59.938732, "lon": 30.316229}]
    local_weather = {**GOOD, "name": "Новая Голландия"}
    with patch.object(weather.api_client, "get_api_key", return_value="test"), \
         patch.object(weather.api_client, "get", side_effect=[place, local_weather]), \
         patch.object(weather.storage, "save_weather") as save:
        result = weather.get_current_weather(city="Saint Petersburg")
    assert result["city"] == "Санкт-Петербург"
    save.assert_called_once_with("Saint Petersburg", 59.938732, 30.316229, result)


def test_selected_city_preserves_russian_name_in_cache():
    place = {"name": "Moscow", "local_names": {"ru": "Москва"},
             "country": "RU", "lat": 55.75, "lon": 37.61}
    with patch.object(weather, "get_weather_by_coordinates", return_value={"city": "District"}), \
         patch.object(weather.storage, "save_weather") as save:
        result = weather.get_current_weather(selected_city=place)
    assert result["city"] == "Moscow" and result["city_ru"] == "Москва"
    save.assert_called_once_with("Moscow", 55.75, 37.61, result,
                                 country="RU", state=None)


def test_russian_query_does_not_translate_unrelated_selected_city():
    place = {"name": "Berkarar obasy", "requested_name": "Москва",
             "country": "TM", "lat": 37.4187, "lon": 60.4270}
    with patch.object(weather, "get_weather_by_coordinates", return_value={"city": "District"}), \
         patch.object(weather.storage, "save_weather") as save:
        result = weather.get_current_weather(selected_city=place)
    assert result["city"] == "Berkarar obasy"
    assert "city_ru" not in result
    save.assert_called_once_with("Москва", 37.4187, 60.427, result,
                                 country="TM", state=None)


def test_selected_city_preserves_country_without_russian_name():
    place = {"name": "London", "country": "GB", "lat": 51.5, "lon": -0.1}
    with patch.object(weather, "get_weather_by_coordinates", return_value={"city": "District"}), \
         patch.object(weather.storage, "save_weather") as save:
        result = weather.get_current_weather(selected_city=place)
    assert "city_ru" not in result
    save.assert_called_once_with("London", 51.5, -0.1, result,
                                 country="GB", state=None)


def test_direct_coordinates_keep_weather_locality():
    with patch.object(weather.api_client, "get_api_key", return_value="test"), \
         patch.object(weather.api_client, "get", return_value={**GOOD, "name": "Новая Голландия"}), \
         patch.object(weather.storage, "save_weather") as save:
        result = weather.get_current_weather(latitude=59.938732, longitude=30.316229)
    assert result["city"] == "Новая Голландия"
    save.assert_called_once_with(None, 59.938732, 30.316229, result)


def test_extended_current_weather():
    data = {**GOOD, "sys": {"country": "RU", "sunrise": 0, "sunset": 3600},
            "wind": {"speed": 3.5, "deg": 225, "gust": 7.2},
            "visibility": 7500, "clouds": {"all": 80}, "timezone": 10800, "dt": 7200}
    with patch.object(weather.api_client, "get_api_key", return_value="test"), \
         patch.object(weather.api_client, "get", return_value=data):
        result = weather.get_weather_by_coordinates(0, 0)
    assert result["country_code"] == "RU"
    assert (result["wind_direction_degrees"], result["wind_direction"], result["wind_gust"]) == (225, "ЮЗ", 7.2)
    assert result["visibility_km"] == 7.5
    assert result["cloudiness"] == 80
    assert result["pressure_mm_hg"] == pytest.approx(759.0624404)
    assert result["pressure"] == 1012
    assert result["sunrise"] == "1970-01-01T03:00:00+03:00"
    assert result["sunset"] == "1970-01-01T04:00:00+03:00"
    assert result["weather_time"] == "1970-01-01T05:00:00+03:00"


def test_missing_optional_weather_fields():
    with patch.object(weather.api_client, "get_api_key", return_value="test"), \
         patch.object(weather.api_client, "get", return_value=GOOD):
        result = weather.get_weather_by_coordinates(0, 0)
    assert set(result) == {"city", "temperature", "feels_like", "description", "humidity",
                           "pressure", "wind_speed", "pressure_mm_hg"}


@pytest.mark.parametrize("degrees, expected", [(0, "С"), (22.49, "С"), (22.5, "СВ"),
    (67.5, "В"), (112.5, "ЮВ"), (157.5, "Ю"), (202.5, "ЮЗ"),
    (247.5, "З"), (292.5, "СЗ"), (337.5, "С"), (360, "С")])
def test_wind_direction_boundaries(degrees, expected):
    assert weather._wind_direction(degrees) == expected


@pytest.mark.parametrize("offset, expected", [(19800, "05:30:00+05:30"),
    (-12600, "20:30:00-03:30"), (20700, "05:45:00+05:45")])
def test_city_timezone_offsets(offset, expected):
    data = {**GOOD, "timezone": offset, "dt": 0}
    with patch.object(weather.api_client, "get_api_key", return_value="test"), \
         patch.object(weather.api_client, "get", return_value=data):
        result = weather.get_weather_by_coordinates(0, 0)
    assert result["timezone_offset"] == offset
    assert result["weather_time"].endswith(expected)
