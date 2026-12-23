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


def test_v1_cache_and_extended_cache(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "CACHE_FILE", tmp_path / "weather_cache.json")
    with patch.object(storage.time, "time", return_value=1000):
        storage.save_weather("London", 0, 0, WEATHER)
    with patch.object(storage.time, "time", return_value=1100):
        assert storage.load_weather(city="London")[0] == WEATHER
        extended = {**WEATHER, "country_code": "GB", "wind_gust": 5,
                    "pressure_mm_hg": 757.56, "weather_time": "1970-01-01T01:00:00+01:00"}
        storage.save_weather("London", 0, 0, extended)
        assert storage.load_weather(city="London")[0] == extended


def test_weather_cache_matches_only_known_city_names(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "CACHE_FILE", tmp_path / "weather_cache.json")
    report = {**WEATHER, "city": "Moscow", "city_ru": "Москва"}
    with patch.object(storage.time, "time", return_value=1000):
        storage.save_weather("Moscow", 55.75, 37.61, report)
    with patch.object(storage.time, "time", return_value=1100):
        assert storage.load_weather(city="  мОсква  ")[0] == report
        assert storage.load_weather(city="MOSCOW")[0] == report
        assert storage.load_weather(city="Париж") is None
        assert storage.load_weather(lat=55.75, lon=37.61)[0] == report
    with patch.object(storage.time, "time", return_value=11800):
        assert storage.load_weather(city="Москва") is None


def test_old_weather_cache_does_not_guess_russian_name(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "CACHE_FILE", tmp_path / "weather_cache.json")
    storage.CACHE_FILE.write_text(
        '{"city":"Moscow","lat":55.75,"lon":37.61,"fetched_at":1000,'
        '"weather":{"city":"Moscow","temperature":1,"feels_like":1,'
        '"description":"ясно","humidity":50,"pressure":1000,"wind_speed":2}}',
        encoding="utf-8")
    with patch.object(storage.time, "time", return_value=1100):
        assert storage.load_weather(city="Moscow") is not None
        assert storage.load_weather(city="Москва") is None
