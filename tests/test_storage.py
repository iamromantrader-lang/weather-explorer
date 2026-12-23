from unittest.mock import patch

import storage

WEATHER = {"city": "London", "temperature": 10, "feels_like": 9,
           "description": "ясно", "humidity": 50, "pressure": 1010,
           "wind_speed": 2}


def test_save_and_load_matching_city_and_coordinates(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "CACHE_FILE", tmp_path / "weather_cache.json")
    with patch.object(storage.time, "time", return_value=1000):
        storage.save_weather("London", 0, 0, WEATHER)
    assert "appid" not in storage.CACHE_FILE.read_text()
    with patch.object(storage.time, "time", return_value=1100):
        assert storage.load_weather(city="london") == (WEATHER, 1000)
        assert storage.load_weather(lat=0, lon=0) == (WEATHER, 1000)
        assert storage.load_weather(city="Paris") is None
        assert storage.load_weather(lat=1, lon=0) is None
    with patch.object(storage.time, "time", return_value=1000 + 10800):
        assert storage.load_weather(city="London") is None


def test_missing_or_corrupt_cache(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "CACHE_FILE", tmp_path / "weather_cache.json")
    assert storage.load_weather(city="London") is None
    storage.CACHE_FILE.write_text("broken")
    assert storage.load_weather(city="London") is None
