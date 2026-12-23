"""Проверки пользовательского форматирования без обращений к API."""

import pytest

import display


@pytest.mark.parametrize("value, expected", [
    (5.123, "+5,1"), (-2.5, "−2,5"), (0, "0,0"),
    (14.000000000000002, "+14,0")])
def test_temperature(value, expected):
    assert display.number(value, signed=True) == expected


def test_precipitation_amount():
    assert display.amount(1.27) == "1,27"
    assert display.amount(0.3) == "0,3"
    assert display.amount(0) == "0"
    assert display.number(0.02, signed=True) == "0,0"
    assert display.number(-0.02, signed=True) == "0,0"


@pytest.mark.parametrize("seconds, expected", [
    (10800, "UTC+3"), (-18000, "UTC−5"), (0, "UTC+0"),
    (19800, "UTC+5:30")])
def test_timezone(seconds, expected):
    assert display.timezone_label(seconds) == expected


def test_all_wind_directions():
    assert list(display.WIND.values()) == [
        "северное", "северо-восточное", "восточное", "юго-восточное",
        "южное", "юго-западное", "западное", "северо-западное"]


def test_local_names_and_fallback():
    city = {"name": "Saint Petersburg", "country": "RU",
            "local_names": {"ru": "Санкт-Петербург"}}
    assert display.city_name(city) == "Санкт-Петербург"
    assert display.city_name({"name": "London"}) == "London"
    assert display.country_name("RU") == "Россия"
    assert display.country_name("TM") == "Туркменистан"
    assert display.country_name("PL") == "Польша"
    assert display.country_name("ZZ") == "ZZ"


def test_current_weather_format(capsys):
    weather = {"city": "Saint Petersburg", "country_code": "RU",
               "temperature": 5.1, "feels_like": -2.5, "description": "дождь",
               "humidity": 95, "pressure": 1013, "wind_speed": 5,
               "wind_direction": "Ю", "wind_direction_degrees": 160,
               "pressure_mm_hg": 759.8125021000001, "cloudiness": 75,
               "sunrise": "2026-12-23T10:00:00+03:00",
               "sunset": "2026-12-23T15:54:00+03:00",
               "timezone_offset": 10800,
               "weather_time": "2026-12-23T18:32:00+03:00"}
    display.show_weather(weather, {"name": "Saint Petersburg",
                                  "local_names": {"ru": "Санкт-Петербург"}})
    output = capsys.readouterr().out
    for text in ("Санкт-Петербург", "Россия", "+5,1 °C", "−2,5 °C",
                 "759,81 мм рт. ст.", "южное (160°)", "Восход:", "10:00",
                 "UTC+3", "23.12.2026, 18:32", "Рекомендации:"):
        assert text in output
    assert "759.8125021000001" not in output
    assert "2026-12-23T" not in output


def test_daily_and_hourly_missing_values_and_midnight(capsys):
    result = {"city": "Москва", "timezone_offset": 10800,
              "daily": [{"date": "2026-12-23", "complete": False,
                         "temperature_min": -2.5, "temperature_max": 5.1,
                         "description": "облачно"}],
              "next_24_hours": [
                  {"local_time": "2026-12-23T21:00:00+03:00",
                   "temperature": 5.1, "description": "облачно"},
                  {"local_time": "2026-12-24T00:00:00+03:00",
                   "temperature": -2.5, "description": "снег",
                   "snow_3h": 1.27}]}
    display.show_forecast(result, daily=True)
    daily = capsys.readouterr().out
    assert "23.12.2026 среда" in daily
    assert "Неполный день" in daily
    assert "нет" in daily
    assert "Дождь" in daily and "Снег" in daily
    display.show_forecast(result, daily=False)
    hourly = capsys.readouterr().out
    assert "23.12.2026 | 21:00" in hourly
    assert "24.12.2026 | 00:00" in hourly
    assert "Количество снега" in hourly
    assert "Количество дождя" not in hourly
    assert "2026-12-23T" not in hourly


def test_daily_columns_align_for_all_weekdays(capsys):
    days = [{"date": f"2026-12-{day}", "complete": True,
             "temperature_min": 1, "temperature_max": 2,
             "description": "ясно"} for day in range(21, 28)]
    display.show_forecast({"city": "Москва", "daily": days}, daily=True)
    rows = [line for line in capsys.readouterr().out.splitlines() if " | " in line]
    assert len(rows) == 8
    assert len({tuple(index for index, character in enumerate(row) if character == "|")
                for row in rows}) == 1
    assert all(weekday in rows[index + 1] for index, weekday in enumerate(display.WEEKDAYS))


def test_hourly_wind_direction_and_speed_share_one_line(capsys):
    items = [
        {"local_time": "2026-12-23T21:00:00+03:00", "temperature": 5,
         "description": "ясно", "wind_direction": "Ю",
         "wind_direction_degrees": 171, "wind_speed": 4.8, "wind_gust": 8.7},
        {"local_time": "2026-12-24T00:00:00+03:00", "temperature": 6,
         "description": "ясно", "wind_speed": 4.7}]
    display.show_forecast({"city": "Москва", "timezone_offset": 10800,
                           "next_24_hours": items}, daily=False)
    output = capsys.readouterr().out
    assert "южный (171°), " in output and "4,8 м/с" in output
    assert "Порывы ветра:" in output and "8,7 м/с" in output
    assert "Направление ветра:" not in output
    assert output.count("Порывы ветра:") == 1


def test_hourly_direction_without_speed_is_preserved(capsys):
    item = {"local_time": "2026-12-23T21:00:00+03:00", "temperature": 5,
            "description": "ясно", "wind_direction_degrees": 171}
    display.show_forecast({"city": "Москва", "next_24_hours": [item]}, daily=False)
    assert "Направление ветра: " in capsys.readouterr().out


def test_comparison_equal_and_small_difference(capsys):
    cities = [{"name": "A", "country": "ZZ"}, {"name": "B", "country": "RU"}]
    result = {"cities": cities,
              "weather": [{"temperature": 5.01}, {"temperature": 5.0}],
              "temperature_difference": 0.01, "warmer_city_index": 0}
    display.show_comparison(result)
    output = capsys.readouterr().out
    assert "Теплее: A менее чем на 0,1 °C." in output
    rows = [line for line in output.splitlines() if " | " in line]
    assert len({tuple(index for index, character in enumerate(row) if character == "|")
                for row in rows}) == 1
    result["warmer_city_index"] = None
    result["temperature_difference"] = 0
    display.show_comparison(result)
    assert "Температура одинакова." in capsys.readouterr().out
