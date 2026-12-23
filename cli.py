"""Русскоязычное консольное меню Weather Explorer."""

from datetime import datetime

import storage
from colorama import Fore, Style, just_fix_windows_console

from api_client import ApiError
from weather import WeatherError, get_current_weather


def _show_weather(data):
    lines = (
        f"Город: {data['city']}",
        f"Температура: {data['temperature']} °C",
        f"Ощущается как: {data['feels_like']} °C",
        f"Описание: {data['description']}",
        f"Влажность: {data['humidity']} %",
        f"Атмосферное давление: {data['pressure']} гПа",
        f"Скорость ветра: {data['wind_speed']} м/с",
    )
    for line in lines:
        print(f"{Fore.GREEN}{line}{Style.RESET_ALL}")
    extra = (("country_code", "Код страны", ""),
             ("wind_direction_degrees", "Направление ветра", "°"),
             ("wind_direction", "Сторона света", ""),
             ("wind_gust", "Порывы ветра", "м/с"),
             ("visibility_km", "Видимость", "км"),
             ("cloudiness", "Облачность", "%"),
             ("pressure_mm_hg", "Давление", "мм рт. ст."),
             ("sunrise", "Восход", ""),
             ("sunset", "Закат", ""),
             ("timezone_offset", "Смещение часового пояса", "с"),
             ("weather_time", "Время погодных данных", ""))
    for key, label, unit in extra:
        if key in data:
            print(f"{Fore.GREEN}{label}: {data[key]} {unit}".rstrip() + Style.RESET_ALL)


def main():
    """Показывать меню до выхода пользователя."""
    just_fix_windows_console()
    while True:
        print(f"\n{Fore.GREEN}WEATHER EXPLORER v1.0{Style.RESET_ALL}")
        print(f"{Fore.CYAN}1{Style.RESET_ALL}. Погода по названию города")
        print(f"{Fore.CYAN}2{Style.RESET_ALL}. Погода по координатам")
        print(f"{Fore.CYAN}3{Style.RESET_ALL}. Выход")
        try:
            choice = input("Выберите пункт: ").strip()
            if choice == "3":
                print(f"{Fore.GREEN}Выход.{Style.RESET_ALL}")
                return
            if choice == "1":
                city = input("Название города: ").strip()
                if not city:
                    print(f"{Fore.YELLOW}Укажите название города.{Style.RESET_ALL}")
                    continue
                result = get_current_weather(city=city)
            elif choice == "2":
                latitude = input("Широта: ").strip()
                longitude = input("Долгота: ").strip()
                if not latitude or not longitude:
                    print(f"{Fore.YELLOW}Укажите широту и долготу.{Style.RESET_ALL}")
                    continue
                result = get_current_weather(latitude=latitude, longitude=longitude)
            else:
                print(f"{Fore.YELLOW}Неизвестный пункт меню.{Style.RESET_ALL}")
                continue
            _show_weather(result)
        except ApiError as exc:
            if exc.network_error:
                saved = storage.load_weather(city=city) if choice == "1" else storage.load_weather(
                    lat=float(latitude), lon=float(longitude))
                if saved:
                    print(f"{Fore.YELLOW}Сеть недоступна. Использовать сохранённые данные? [д/н]{Style.RESET_ALL}")
                    if input("Ваш выбор: ").strip().casefold() in ("д", "да"):
                        weather, fetched_at = saved
                        received = datetime.fromtimestamp(fetched_at).astimezone().strftime("%Y-%m-%d %H:%M:%S %Z")
                        print(f"{Fore.YELLOW}Сохранённые данные, получены {received}{Style.RESET_ALL}")
                        _show_weather(weather)
                        continue
            print(f"{Fore.RED}{exc}{Style.RESET_ALL}")
        except WeatherError as exc:
            print(f"{Fore.RED}{exc}{Style.RESET_ALL}")
        except (KeyboardInterrupt, EOFError):
            print(f"\n{Fore.YELLOW}Выход.{Style.RESET_ALL}")
            return
