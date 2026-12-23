"""Простые советы по одежде; не являются метеопредупреждениями."""


def recommend(data):
    """Пороги ощущаемой температуры: <0, <10, <20 и >=20 °C."""
    temperature = data.get("feels_like")
    if temperature is None:
        temperature = data.get("temperature")
    if temperature is None:
        return []
    if temperature < 0:
        advice = ["Тёплая куртка, шапка и перчатки."]
    elif temperature < 10:
        advice = ["Куртка или тёплый свитер."]
    elif temperature < 20:
        advice = ["Лёгкая куртка или кофта."]
    else:
        advice = ["Лёгкая одежда."]
    description = data.get("description", "").casefold()
    if "дожд" in description or data.get("rain_3h", 0) > 0:
        advice.append("Возьмите зонт или дождевик.")
    if "снег" in description or data.get("snow_3h", 0) > 0:
        advice.append("Наденьте нескользящую обувь.")
    if data.get("wind_speed") is not None and data["wind_speed"] >= 10:
        advice.append("Защититесь от сильного ветра.")
    return advice
