# Weather Explorer

Консольное приложение для просмотра текущей погоды по названию города или координатам. Использует Python 3.13, Requests, python-dotenv, Colorama, OpenWeather Geocoding API и Current Weather API. Тесты написаны на pytest.

## Установка

Требуется Python 3.13. Создайте виртуальное окружение и установите зависимости:

```bash
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

Если Python установлен без `ensurepip`, используйте `python3.13 -m venv --without-pip .venv` и `uv pip install --python .venv/bin/python -r requirements.txt`.

Укажите `OPENWEATHER_API_KEY` в переменной окружения или в локальном `.env` по образцу `.env.example`. Не добавляйте `.env` в Git.

### Windows 11 (PowerShell)

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Скопируйте `.env.example` в `.env` и заполните `OPENWEATHER_API_KEY` локально. Можно также задать переменную окружения в PowerShell. Файл `.env` игнорируется Git.

## Запуск

Linux:

```bash
.venv/bin/python main.py
```

Windows 11 (PowerShell):

```powershell
.\.venv\Scripts\python.exe main.py
```

В меню выберите `1` для поиска по городу, `2` для ввода широты и долготы или `3` для выхода. Для координат допустимы нулевые значения. Температура выводится в °C, давление в гПа, скорость ветра в м/с.

## Тесты

Linux:

```bash
.venv/bin/python -m pytest -q
```

Windows 11 (PowerShell):

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Автоматические тесты используют моки и не выполняют сетевые запросы.

## Сохранённая погода и повторные запросы

После успешного запроса приложение сохраняет последний ответ и город или координаты в локальном `weather_cache.json`. API-ключ в файл не записывается, файл исключён из Git. При сетевой ошибке приложение предлагает данные из кэша только для того же города или тех же координат, если им меньше трёх часов. На экране указывается время получения сохранённых данных. Отсутствующий, повреждённый или устаревший кэш не используется.

При HTTP 429 и временных сетевых ошибках клиент делает до трёх дополнительных попыток с паузами 1, 2 и 4 секунды. Ошибки авторизации и другие постоянные HTTP-ошибки не повторяются.
