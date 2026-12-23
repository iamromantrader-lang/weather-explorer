import pytest

import recommendations


@pytest.mark.parametrize("temperature, phrase", [(-1, "Тёплая куртка"),
    (0, "Куртка"), (9.9, "Куртка"), (10, "Лёгкая куртка"),
    (19.9, "Лёгкая куртка"), (20, "Лёгкая одежда")])
def test_temperature_thresholds(temperature, phrase):
    assert phrase in recommendations.recommend({"temperature": temperature})[0]


def test_feels_like_and_precipitation_and_wind():
    advice = recommendations.recommend({"temperature": 22, "feels_like": -2,
        "description": "дождь и снег", "wind_speed": 10})
    assert len(advice) == 4
    assert "Тёплая куртка" in advice[0]


def test_missing_values_are_not_invented():
    assert recommendations.recommend({}) == []
    assert len(recommendations.recommend({"temperature": 15, "feels_like": None})) == 1
