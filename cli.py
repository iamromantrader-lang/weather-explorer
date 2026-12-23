"""Русскоязычное консольное меню Weather Explorer."""

from datetime import datetime, timedelta, timezone
import os

from colorama import Fore, Style, init, just_fix_windows_console

import comparison
import display
import forecast
import storage
from api_client import ApiError
from weather import WeatherError, find_cities, get_current_weather, select_city


def _warning(message):
    print(f"{Fore.YELLOW}{message}{Style.RESET_ALL}")


def _cacheable_error(exc):
    return exc.network_error or str(exc) == "Ошибка OpenWeather HTTP 429"


def _choose_city(allow_cache=False):
    query = input("Название города (или 0 для отмены): ").strip()
    if query == "0":
        _warning("Операция отменена.")
        return None
    if not query:
        _warning("Укажите название города.")
        return None
    try:
        places = find_cities(query)
    except ApiError as exc:
        if allow_cache and _cacheable_error(exc):
            return {"cache_query": query, "error": exc}
        raise
    if len(places) == 1:
        chosen = places[0]
    else:
        for number, place in enumerate(places, 1):
            region = (place.get("state") or "").strip()
            names = (place["name"], place.get("local_names", {}).get("ru", ""))
            if region and region.casefold() not in {name.strip().casefold() for name in names}:
                region = f", {region}"
            else:
                region = ""
            print(f"{Fore.CYAN}{number}{Style.RESET_ALL}. {display.city_name(place)}{region}, "
                  f"{display.country_name(place['country'])} ({place['lat']:.4f}, {place['lon']:.4f})")
        choice = input("Номер города (0 — отмена): ").strip()
        if choice == "0":
            _warning("Операция отменена.")
            return None
        if not choice.isdecimal():
            _warning("Укажите номер из списка.")
            return None
        try:
            chosen = select_city(places, int(choice))
        except WeatherError:
            _warning("Укажите номер из списка.")
            return None
    names = (chosen["name"], chosen.get("local_names", {}).get("ru", ""))
    if " ".join(query.split()).casefold() not in {" ".join(name.split()).casefold() for name in names}:
        return {**chosen, "requested_name": query}
    return chosen


def _coordinates():
    latitude = input("Введите широту (от -90 до 90): ").strip()
    longitude = input("Введите долготу (от -180 до 180): ").strip()
    if not latitude or not longitude:
        _warning("Укажите широту и долготу.")
        return None
    return latitude, longitude


def _offer_cache(city=None, coordinates=None):
    if isinstance(city, str):
        saved = storage.load_weather(city=city, include_location=True)
    elif city is not None:
        saved = storage.load_weather(lat=city["lat"], lon=city["lon"])
    elif coordinates is not None:
        try:
            saved = storage.load_weather(lat=float(coordinates[0]), lon=float(coordinates[1]))
        except ValueError:
            return False
    else:
        return False
    if not saved:
        return False
    if isinstance(city, str):
        try:
            location = saved[2]
            name = location.get("city_ru") or location.get("canonical_city") or location.get("city")
            country = location.get("country") or saved[0].get("country_code")
            region = f", {location['state']}" if location.get("state") else ""
            country_label = f", {display.country_name(country)}" if country else ""
            _warning(f"Сохранённый город: {name}{region}{country_label} "
                     f"({location['lat']:.4f}, {location['lon']:.4f}).")
        except (ValueError, TypeError, KeyError, IndexError, OverflowError):
            _warning("Сохранённые данные повреждены.")
            return False
    _warning("Сеть недоступна. Использовать сохранённые данные? [д/н]")
    if input("Ваш выбор: ").strip().casefold() not in ("д", "да"):
        return False
    data, fetched_at = saved[:2]
    received = datetime.fromtimestamp(fetched_at, tz=timezone.utc)
    age_minutes = int((datetime.now(timezone.utc) - received).total_seconds() // 60)
    try:
        offset = data.get("timezone_offset", 0)
        zone = timezone(timedelta(seconds=offset))
        local = received.astimezone(zone)
        _warning(f"Источник: кэш текущей погоды. Сохранённые данные получены "
                 f"{display.date(local.isoformat())}, {display.time(local.isoformat())} "
                 f"({display.timezone_label(offset)}); возраст: {age_minutes} мин.")
        place = city
        if isinstance(city, str):
            place = {"name": data["city"]}
            if data.get("city_ru"):
                place["local_names"] = {"ru": data["city_ru"]}
        display.show_weather(data, place)
    except (ValueError, TypeError, KeyError, OverflowError):
        _warning("Сохранённые данные повреждены.")
        return False
    return True


def _current(choice):
    city = None
    coordinates = None
    if choice == "1":
        city = _choose_city(allow_cache=True)
        if city is None:
            return
        if "cache_query" in city:
            if not _offer_cache(city=city["cache_query"]):
                print(f"{Fore.RED}{city['error']}{Style.RESET_ALL}")
            return
    else:
        coordinates = _coordinates()
        if coordinates is None:
            return
    try:
        if city is not None:
            result = get_current_weather(selected_city=city)
        else:
            result = get_current_weather(latitude=coordinates[0], longitude=coordinates[1])
        display.show_weather(result, city)
    except ApiError as exc:
        if not (exc.network_error and _offer_cache(city, coordinates)):
            print(f"{Fore.RED}{exc}{Style.RESET_ALL}")


def _forecast(choice):
    mode = input("Поиск: 1 — город, 2 — координаты, 0 — отмена: ").strip()
    if mode == "0":
        _warning("Операция отменена.")
        return
    city = None
    coordinates = None
    if mode == "1":
        city = _choose_city(allow_cache=True)
        if city is None:
            return
    elif mode == "2":
        coordinates = _coordinates()
        if coordinates is None:
            return
    else:
        _warning("Неизвестный способ поиска.")
        return
    cached = False
    try:
        if city is not None and "cache_query" in city:
            raise city["error"]
        if city is not None:
            result = forecast.get_forecast(selected_city=city)
        else:
            result = forecast.get_forecast(latitude=coordinates[0], longitude=coordinates[1])
    except ApiError as exc:
        if not _cacheable_error(exc):
            raise
        if city is not None:
            if "cache_query" in city:
                saved = storage.load_forecast(city=city["cache_query"])
            else:
                saved = storage.load_forecast(city["lat"], city["lon"],
                                              city=city["name"], country=city["country"])
        else:
            try:
                saved = storage.load_forecast(float(coordinates[0]), float(coordinates[1]))
            except ValueError:
                saved = None
        if not saved:
            raise
        if city is not None and "cache_query" in city:
            try:
                data = saved[0]
                name = data.get("city_ru") or data["city"]
                region = f", {data['state']}" if data.get("state") else ""
                country = f", {display.country_name(data['country'])}" if data.get("country") else ""
                _warning(f"Сохранённый город: {name}{region}{country} "
                         f"({data['lat']:.4f}, {data['lon']:.4f}).")
            except (ValueError, TypeError, KeyError, IndexError, OverflowError):
                _warning("Сохранённые данные повреждены.")
                return
        _warning("Прогноз из кэша доступен. Использовать сохранённые данные? [д/н]")
        if input("Ваш выбор: ").strip().casefold() not in ("д", "да"):
            raise
        data, fetched_at = saved
        received = datetime.fromtimestamp(fetched_at, tz=timezone.utc)
        age_minutes = int((datetime.now(received.tzinfo) - received).total_seconds() // 60)
        try:
            offset = data.get("timezone_offset", 0)
            zone = timezone(timedelta(seconds=offset))
            local = received.astimezone(zone)
            _warning(f"Источник: прогнозный кэш. Получен: "
                     f"{display.date(local.isoformat())}, {display.time(local.isoformat())} "
                     f"({display.timezone_label(offset)}); возраст: {age_minutes} мин.")
            result = forecast.from_cached(data)
            cached = True
        except (ValueError, TypeError, KeyError, OverflowError):
            _warning("Сохранённые данные повреждены.")
            return
    if city is not None and "cache_query" not in city:
        result = {**result, "city": display.city_name(city)}
    try:
        display.show_forecast(result, daily=choice == "3")
    except (ValueError, TypeError, KeyError, OverflowError):
        if not cached:
            raise
        _warning("Сохранённые данные повреждены.")


def _compare():
    print("Первый город:")
    first = _choose_city()
    if first is None:
        return
    print("Второй город:")
    second = _choose_city()
    if second is None:
        return
    display.show_comparison(comparison.compare_weather(first, second))


def main():
    """Показывать меню до выхода пользователя."""
    if os.environ.get("NO_COLOR"):
        init(strip=True)
    else:
        just_fix_windows_console()
    while True:
        print(f"\n{Fore.GREEN}WEATHER EXPLORER v1.1.1{Style.RESET_ALL}")
        for number, title in ((1, "Текущая погода по городу"),
                              (2, "Текущая погода по координатам"),
                              (3, "Прогноз на 5 дней"),
                              (4, "Прогноз на ближайшие 24 часа"),
                              (5, "Сравнение погоды в двух городах"),
                              (6, "Выход")):
            print(f"{Fore.CYAN}{number}{Style.RESET_ALL}. {title}")
        try:
            choice = input("Выберите пункт: ").strip()
            if choice == "6":
                print(f"{Fore.GREEN}Выход.{Style.RESET_ALL}")
                return
            if choice in ("1", "2"):
                _current(choice)
            elif choice in ("3", "4"):
                _forecast(choice)
            elif choice == "5":
                _compare()
            else:
                _warning("Неизвестный пункт меню.")
        except comparison.ComparisonError as exc:
            if getattr(exc, "place", None) is not None and exc.__cause__ is not None:
                place = exc.place
                print(f"{Fore.RED}Не удалось получить погоду для "
                      f"{display.city_name(place)} ({display.country_name(place['country'])}): "
                      f"{exc.__cause__}{Style.RESET_ALL}")
            else:
                print(f"{Fore.RED}{exc}{Style.RESET_ALL}")
        except (ApiError, WeatherError, forecast.ForecastError) as exc:
            print(f"{Fore.RED}{exc}{Style.RESET_ALL}")
        except (KeyboardInterrupt, EOFError):
            print(f"\n{Fore.YELLOW}Выход.{Style.RESET_ALL}")
            return
