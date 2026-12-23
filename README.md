# Currency Explorer

Консольное приложение для просмотра и конвертации валют. Курсы получает из бесплатного [ExchangeRate-API](https://open.er-api.com/v6/latest/USD) и сохраняет локально на 24 часа.

## Установка и запуск

Требуется Python 3.13. Установите зависимости из `requirements.txt` в виртуальное окружение и запустите `main.py`.

Linux:

```bash
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python main.py
```

Windows (PowerShell):

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

В среде без `ensurepip` и `pip` можно создать окружение командой `python3.13 -m venv --without-pip .venv` и установить зависимости через `uv pip install --python .venv/bin/python -r requirements.txt`.

## Меню

1. Курсы RUB, EUR и GBP относительно выбранной базовой валюты. По умолчанию USD.
2. Конвертация суммы между любыми валютами, представленными в ответе API. Результат выводится с четырьмя знаками после запятой.
3. Выход.

Коды валют вводятся тремя латинскими буквами. Сумма должна быть неотрицательным конечным числом. Ошибки ввода и запроса показываются в меню.

## Структура

- `main.py` — точка запуска.
- `cli.py` — консольное меню.
- `currency.py` — проверка курсов и конвертация через `Decimal`.
- `api_client.py` — GET-запрос, проверка HTTP и разбор JSON.
- `storage.py` — файл `currency_rate.json` с базовой валютой, курсами и временем получения. Кэш действует 24 часа для той же базовой валюты. Файл исключён из Git.
- `tests/` — автоматические тесты.

## Проверка

```bash
.venv/bin/python -m pytest -q
```

Автоматические тесты используют фиксированные курсы и не требуют сети. Для реальной работы приложения требуется доступ к `open.er-api.com`.
