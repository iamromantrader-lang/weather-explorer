"""Русскоязычное консольное меню Weather Explorer."""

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
        except (ApiError, WeatherError) as exc:
            print(f"{Fore.RED}{exc}{Style.RESET_ALL}")
        except (KeyboardInterrupt, EOFError):
            print(f"\n{Fore.YELLOW}Выход.{Style.RESET_ALL}")
            return
