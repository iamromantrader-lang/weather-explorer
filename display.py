"""Форматирование консольных отчётов о погоде."""

from datetime import datetime
from colorama import Fore, Style

LINE = "═" * 38
SEPARATOR = "─" * 38
COUNTRIES = {"RU": "Россия", "GB": "Великобритания", "US": "США", "CA": "Канада",
             "DE": "Германия", "FR": "Франция", "ES": "Испания", "IT": "Италия",
             "CN": "Китай", "JP": "Япония", "IN": "Индия", "BR": "Бразилия",
             "TM": "Туркменистан", "PL": "Польша"}
WIND = dict(zip(("С", "СВ", "В", "ЮВ", "Ю", "ЮЗ", "З", "СЗ"),
                ("северное", "северо-восточное", "восточное", "юго-восточное",
                 "южное", "юго-западное", "западное", "северо-западное")))
WEEKDAYS = ("понедельник", "вторник", "среда", "четверг", "пятница", "суббота", "воскресенье")


def number(value, digits=1, signed=False):
    text = f"{abs(value):.{digits}f}".replace(".", ",")
    sign = "+" if signed and round(value, digits) > 0 else "−" if round(value, digits) < 0 else ""
    return sign + text


def amount(value):
    return number(value, 2).rstrip("0").rstrip(",") or "0"


def date(value):
    return datetime.fromisoformat(value).strftime("%d.%m.%Y")


def time(value):
    return datetime.fromisoformat(value).strftime("%H:%M")


def timezone_label(seconds):
    sign = "+" if seconds >= 0 else "−"
    hours, minutes = divmod(abs(seconds) // 60, 60)
    return f"UTC{sign}{hours}" + (f":{minutes:02d}" if minutes else "")


def city_name(place):
    names = place.get("local_names") or {}
    return names.get("ru") or place["name"]


def country_name(code):
    return COUNTRIES.get(code, code)


def heading(title):
    print(f"{Fore.CYAN}{LINE}\n{title.center(38)}\n{LINE}{Style.RESET_ALL}\n")


def field(label, value):
    print(f"{label}: {Fore.GREEN}{value}{Style.RESET_ALL}")


def show_weather(data, place=None):
    heading("ТЕКУЩАЯ ПОГОДА")
    field("Город" if place is not None else "Местоположение",
          city_name(place) if place else data.get("city_ru") or data["city"])
    country = data.get("country_code") or (place.get("country") if place else None)
    if country:
        field("Страна", country_name(country))
    print()
    field("Температура", f"{number(data['temperature'], signed=True)} °C")
    field("Ощущается как", f"{number(data['feels_like'], signed=True)} °C")
    field("Погода", data["description"])
    field("Влажность", f"{number(data['humidity'], 0)}%")
    if "cloudiness" in data:
        field("Облачность", f"{number(data['cloudiness'], 0)}%")
    print()
    field("Атмосферное давление", f"{number(data['pressure'], 0)} гПа")
    if "pressure_mm_hg" in data:
        field("Давление", f"{number(data['pressure_mm_hg'], 2)} мм рт. ст.")
    print()
    field("Скорость ветра", f"{number(data['wind_speed'])} м/с")
    if "wind_direction" in data:
        direction = WIND.get(data["wind_direction"], data["wind_direction"])
        degrees = data.get("wind_direction_degrees")
        field("Направление ветра", direction +
              (f" ({number(degrees, 0)}°)" if degrees is not None else ""))
    elif "wind_direction_degrees" in data:
        field("Направление ветра", f"{number(data['wind_direction_degrees'], 0)}°")
    for key, label, unit, digits in (
        ("wind_gust", "Порывы ветра", " м/с", 1),
        ("visibility_km", "Видимость", " км", 0)):
        if key in data:
            field(label, f"{number(data[key], digits)}{unit}")
    if any(key in data for key in ("sunrise", "sunset", "timezone_offset", "weather_time")):
        print()
    for key, label in (("sunrise", "Восход"), ("sunset", "Закат")):
        if key in data:
            field(label, time(data[key]))
    if "timezone_offset" in data:
        field("Часовой пояс", timezone_label(data["timezone_offset"]))
    if "weather_time" in data:
        field("Данные обновлены", f"{date(data['weather_time'])}, {time(data['weather_time'])}")
    from recommendations import recommend
    advice = recommend(data)
    if advice:
        print("\nРекомендации:")
        for item in advice:
            print(f"• {item}")
    print(f"\n{Fore.CYAN}{LINE}{Style.RESET_ALL}")


def _value(data, key, unit="", digits=1, signed=False):
    value = data.get(key)
    if value is None:
        return "нет"
    if key in ("rain_total", "snow_total", "rain_3h", "snow_3h"):
        return f"{amount(value)}{unit}"
    return f"{number(value, digits, signed)}{unit}" if isinstance(value, (int, float)) else str(value)


def show_forecast(result, daily):
    if daily:
        heading("ПРОГНОЗ НА 5 ДНЕЙ")
        print(result["city"])
        date_width = max(len(f"00.00.0000 {weekday}") for weekday in WEEKDAYS)
        columns = (("Дата", date_width), ("Мин", 8), ("Макс", 8), ("Осадки", 8),
                   ("Дождь", 9), ("Снег", 9), ("Данные", 15))
        print(" | ".join(f"{title:<{width}}" for title, width in columns))
        for day in result["daily"]:
            day_date = datetime.fromisoformat(day["date"])
            values = (f"{date(day['date'])} {WEEKDAYS[day_date.weekday()]}",
                      _value(day, "temperature_min", " °C", signed=True),
                      _value(day, "temperature_max", " °C", signed=True),
                      _value(day, "precipitation_probability_max", "%", 0),
                      _value(day, "rain_total", " мм"), _value(day, "snow_total", " мм"),
                      "Полный день" if day["complete"] else "Неполный день")
            print(" | ".join(f"{value:<{width}}" for value, (_, width) in zip(values, columns)))
            print(f"  Погода: {day['description']}")
    else:
        heading("ПРОГНОЗ НА 24 ЧАСА")
        zone = f" | {timezone_label(result['timezone_offset'])}" if "timezone_offset" in result else ""
        print(f"{result['city']}{zone}\n")
        for index, item in enumerate(result["next_24_hours"]):
            if index:
                print(f"\n{SEPARATOR}\n")
            print(f"{date(item['local_time'])} | {time(item['local_time'])}\n")
            for key, label, unit, digits, signed in (
                ("temperature", "Температура", " °C", 1, True),
                ("feels_like", "Ощущается как", " °C", 1, True),
                ("description", "Погода", "", 1, False),
                ("precipitation_probability", "Вероятность осадков", "%", 0, False),
                ("humidity", "Влажность", "%", 0, False),
                ("pressure", "Давление", " гПа", 0, False)):
                if key in item:
                    field(label, _value(item, key, unit, digits, signed))
            if "wind_speed" in item:
                direction = WIND.get(item.get("wind_direction"), item.get("wind_direction"))
                if direction in WIND.values():
                    direction = direction[:-2] + "ый"
                degrees = item.get("wind_direction_degrees")
                if degrees is not None:
                    angle = f"{number(degrees, 0)}°"
                    direction = f"{direction} ({angle})" if direction else angle
                wind = f"{number(item['wind_speed'])} м/с"
                field("Ветер", f"{direction}, {wind}" if direction else wind)
            elif "wind_direction_degrees" in item:
                field("Направление ветра", f"{number(item['wind_direction_degrees'], 0)}°")
            elif "wind_direction" in item:
                field("Направление ветра", WIND.get(item["wind_direction"], item["wind_direction"]))
            for key, label, unit, digits in (
                ("wind_gust", "Порывы ветра", " м/с", 1),
                ("rain_3h", "Количество дождя", " мм", 1),
                ("snow_3h", "Количество снега", " мм", 1)):
                if key in item:
                    field(label, _value(item, key, unit, digits))
    if not result["daily" if daily else "next_24_hours"]:
        print(f"{Fore.YELLOW}Нет доступных интервалов.{Style.RESET_ALL}")


def show_comparison(result):
    names = [f"{city_name(city)} ({country_name(city['country'])})" for city in result["cities"]]
    keys = (("temperature", "Температура", " °C", 1, True),
            ("feels_like", "Ощущается", " °C", 1, True),
            ("description", "Описание", "", 1, False),
            ("humidity", "Влажность", "%", 0, False),
            ("pressure", "Давление", " гПа", 0, False),
            ("wind_speed", "Ветер", " м/с", 1, False),
            ("visibility_km", "Видимость", " км", 0, False))
    widths = [max(22, len(name), *(
        len(_value(result["weather"][index], key, unit, digits, signed))
        for key, _, unit, digits, signed in keys)) for index, name in enumerate(names)]
    heading("СРАВНЕНИЕ ГОРОДОВ")
    print(f"{'Показатель':22} | {names[0]:<{widths[0]}} | {names[1]:<{widths[1]}}")
    for key, label, unit, digits, signed in keys:
        print(f"{label:22} | {_value(result['weather'][0], key, unit, digits, signed):<{widths[0]}} | "
              f"{_value(result['weather'][1], key, unit, digits, signed):<{widths[1]}}")
    warmer = result["warmer_city_index"]
    difference = result["temperature_difference"]
    if warmer is None:
        print("Температура одинакова.")
    elif round(difference, 1) == 0:
        print(f"Теплее: {city_name(result['cities'][warmer])} менее чем на 0,1 °C.")
    else:
        print(f"Теплее: {city_name(result['cities'][warmer])} на {number(difference)} °C.")
