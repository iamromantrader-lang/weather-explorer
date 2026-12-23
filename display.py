"""Табличный вывод прогноза и сравнения."""

from colorama import Fore, Style


def _value(data, key, unit=""):
    value = data.get(key)
    return "—" if value is None else f"{value}{unit}"


def show_forecast(result, daily):
    print(f"{Fore.GREEN}Прогноз: {result['city']}{Style.RESET_ALL}")
    if daily:
        print("Дата       | Мин °C | Макс °C | Осадки % | Описание                 | Данные")
        for day in result["daily"]:
            status = "полный" if day["complete"] else "неполный день"
            print(f"{day['date']} | {_value(day, 'temperature_min'):>6} | "
                  f"{_value(day, 'temperature_max'):>7} | "
                  f"{_value(day, 'precipitation_probability_max'):>8} | "
                  f"{day['description']:<24} | {status}")
            extras = [f"дождь: {_value(day, 'rain_total', ' мм')}" if "rain_total" in day else None,
                      f"снег: {_value(day, 'snow_total', ' мм')}" if "snow_total" in day else None]
            if any(extras):
                print("  " + ", ".join(item for item in extras if item))
    else:
        print("Местное время (UTC±)        | °C   | Осадки % | Описание                 | Дополнительно")
        for item in result["next_24_hours"]:
            extras = [f"ощущается {_value(item, 'feels_like', ' °C')}",
                      f"влажность {_value(item, 'humidity', ' %')}",
                      f"давление {_value(item, 'pressure', ' гПа')}",
                      f"ветер {_value(item, 'wind_speed', ' м/с')}"]
            for key, label in (("wind_direction", "направление"),
                               ("wind_gust", "порывы"), ("rain_3h", "дождь"),
                               ("snow_3h", "снег")):
                if key in item:
                    extras.append(f"{label} {item[key]}")
            print(f"{item['local_time']:<26} | {_value(item, 'temperature'):>4} | "
                  f"{_value(item, 'precipitation_probability'):>8} | "
                  f"{item['description']:<24} | {', '.join(extras)}")
    if not result["daily" if daily else "next_24_hours"]:
        print(f"{Fore.YELLOW}Нет доступных интервалов.{Style.RESET_ALL}")


def show_comparison(result):
    names = [f"{city['name']} ({city['country']})" for city in result["cities"]]
    keys = (("temperature", "Температура", " °C"),
            ("feels_like", "Ощущается", " °C"),
            ("description", "Описание", ""),
            ("humidity", "Влажность", " %"),
            ("pressure", "Давление", " гПа"),
            ("wind_speed", "Ветер", " м/с"),
            ("visibility_km", "Видимость", " км"))
    widths = [max(22, len(name), *(len(_value(result["weather"][index], key, unit))
                                  for key, _, unit in keys)) for index, name in enumerate(names)]
    print(f"{Fore.GREEN}Сравнение: {names[0]} и {names[1]}{Style.RESET_ALL}")
    print(f"{'Показатель':22} | {names[0]:<{widths[0]}} | {names[1]:<{widths[1]}}")
    for key, label, unit in keys:
        print(f"{label:22} | {_value(result['weather'][0], key, unit):<{widths[0]}} | "
              f"{_value(result['weather'][1], key, unit):<{widths[1]}}")
    warmer = result["warmer_city_index"]
    if warmer is None:
        print("Температура одинакова.")
    else:
        print(f"Теплее: {names[warmer]}, разница {result['temperature_difference']} °C.")
