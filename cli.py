"""Русскоязычное консольное меню Currency Explorer."""

from colorama import Fore, Style, just_fix_windows_console

from currency import DISPLAY_CURRENCIES, convert_currency, get_currency_rates


def main():
    """Показывать меню до выхода пользователя."""
    just_fix_windows_console()
    while True:
        print(f"\n{Fore.GREEN}CURRENCY EXPLORER v1.0{Style.RESET_ALL}")
        print(f"{Fore.CYAN}1{Style.RESET_ALL}. Курсы валют RUB, EUR, GBP")
        print(f"{Fore.CYAN}2{Style.RESET_ALL}. Конвертация валют")
        print(f"{Fore.CYAN}3{Style.RESET_ALL}. Выход")
        try:
            choice = input("Выберите пункт: ").strip()
            if choice == "3":
                print(f"{Fore.GREEN}Выход.{Style.RESET_ALL}")
                return
            if choice == "1":
                base = input("Базовая валюта [USD]: ").strip() or "USD"
                try:
                    rates = get_currency_rates(base)
                    for code in DISPLAY_CURRENCIES:
                        print(f"{Fore.GREEN}{code}: {rates[code]}{Style.RESET_ALL}")
                except (ValueError, RuntimeError) as exc:
                    print(f"{Fore.RED}{exc}{Style.RESET_ALL}")
            elif choice == "2":
                source = input("Исходная валюта: ")
                target = input("Целевая валюта: ")
                amount = input("Сумма: ")
                try:
                    result = convert_currency(amount, source, target)
                    print(f"{Fore.GREEN}{source.strip().upper()} → {target.strip().upper()}: {result:.4f}{Style.RESET_ALL}")
                except (ValueError, RuntimeError) as exc:
                    print(f"{Fore.RED}{exc}{Style.RESET_ALL}")
            else:
                print(f"{Fore.YELLOW}Неизвестный пункт меню.{Style.RESET_ALL}")
        except (KeyboardInterrupt, EOFError):
            print(f"\n{Fore.YELLOW}Выход.{Style.RESET_ALL}")
            return
