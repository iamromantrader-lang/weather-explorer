# Weather Explorer

Консольное приложение для просмотра текущей погоды по названию города или координатам. Использует OpenWeather Geocoding API и Current Weather API.

## Установка

Требуется Python 3.13. Создайте виртуальное окружение и установите зависимости:

```bash
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

Если Python установлен без `ensurepip`, используйте `python3.13 -m venv --without-pip .venv` и `uv pip install --python .venv/bin/python -r requirements.txt`.

Укажите `OPENWEATHER_API_KEY` в переменной окружения или в локальном `.env` по образцу `.env.example`. Не добавляйте `.env` в Git.

## Запуск

```bash
.venv/bin/python main.py
```

Меню позволяет узнать погоду по названию города или по широте и долготе. Для координат допустимы нулевые значения. Температура выводится в °C, давление в гПа, скорость ветра в м/с.

## Тесты

```bash
.venv/bin/python -m pytest -q
```

Автоматические тесты используют моки и не выполняют сетевые запросы.
