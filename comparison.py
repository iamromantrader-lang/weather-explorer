"""Сравнение текущей погоды двух выбранных городов."""

import api_client
import weather


class ComparisonError(RuntimeError):
    """Не удалось получить погоду для сравнения."""


def compare_weather(first_city, second_city):
    """Вернуть показатели двух городов и разницу температур."""
    places = [weather.validate_city(first_city), weather.validate_city(second_city)]
    reports = []
    for place in places:
        try:
            reports.append(weather.get_current_weather(selected_city=place))
        except (api_client.ApiError, weather.WeatherError) as exc:
            error = ComparisonError(
                f"Не удалось получить погоду для {place['name']} ({place['country']}): {exc}")
            error.place = place
            raise error from exc
    keys = ("temperature", "feels_like", "description", "humidity", "pressure",
            "wind_speed", "visibility_km")
    first = {key: reports[0][key] for key in keys if key in reports[0]}
    second = {key: reports[1][key] for key in keys if key in reports[1]}
    difference = reports[0]["temperature"] - reports[1]["temperature"]
    warmer = 0 if difference > 0 else 1 if difference < 0 else None
    return {"cities": places, "weather": [first, second],
            "temperature_difference": abs(difference), "warmer_city_index": warmer}
