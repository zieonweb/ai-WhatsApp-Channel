"""Daily dinner recipe proposal adapter using weather context and TheMealDB."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

import requests

from src.adapters.weather_adapter import fetch_weather

REQUEST_TIMEOUT = 12
USER_AGENT = "ai-WhatsApp-Channel/1.0 (+https://github.com/ai-WhatsApp-Channel)"

_WEATHER_MENU_HINTS = {
    "cold": [
        "豚バラと白菜のミルフィーユ鍋（15分・体ポカポカ）",
        "鶏団子と根菜の具だくさん味噌汁＋焼き魚定食",
    ],
    "hot": [
        "冷しゃぶサラダうどん（ごまだれ・火を使わず時短）",
        "鶏むね肉のネギ塩だれ＋冷奴とトマトのさっぱり副菜",
    ],
    "rainy": [
        "買い物いらずの乾物・冷凍活用：サバ缶トマトカレー",
        "ワンパンで作る豚キムチ丼＋わかめスープ",
    ],
    "mild": [
        "鶏もも肉の照り焼きチキン＋ブロッコリーと卵のサラダ",
        "豚の生姜焼き＋キャベツ千切り・お味噌汁",
    ],
}


def _select_weather_hint(weather_data: dict[str, Any]) -> tuple[str, list[str]]:
    """Choose localized Japanese dinner suggestions based on today's weather."""
    if not weather_data.get("ok"):
        return "標準（気象データなし）", _WEATHER_MENU_HINTS["mild"]

    max_temp = float(weather_data.get("max_temp", 20.0))
    min_temp = float(weather_data.get("min_temp", 12.0))
    precip = float(weather_data.get("precip", 0.0))

    if precip >= 3.0:
        return f"雨天・時短重視（降水量 {precip}mm）", _WEATHER_MENU_HINTS["rainy"]
    if min_temp <= 8.0 or max_temp <= 14.0:
        return f"肌寒い日（{min_temp}°C〜{max_temp}°C）", _WEATHER_MENU_HINTS["cold"]
    if max_temp >= 27.0:
        return f"暑い日・さっぱり重視（最高 {max_temp}°C）", _WEATHER_MENU_HINTS["hot"]
    return f"過ごしやすい気候（{min_temp}°C〜{max_temp}°C）", _WEATHER_MENU_HINTS["mild"]


def fetch_dinner_recipe(
    region_config: dict[str, Any],
    topic_config: dict[str, Any],
) -> dict[str, Any]:
    """Fetch a random international recipe from TheMealDB + weather-matched Japanese ideas."""
    weather_data = fetch_weather(region_config)
    weather_label, jp_suggestions = _select_weather_hint(weather_data)

    tz_name = region_config.get("timezone", "Asia/Tokyo")
    try:
        weekday_idx = datetime.now(ZoneInfo(tz_name)).weekday()
    except Exception:
        weekday_idx = datetime.utcnow().weekday()
    weekdays_ja = ["月", "火", "水", "木", "金", "土", "日"]
    weekday_ja = weekdays_ja[weekday_idx]

    mealdb_api = topic_config.get("mealdb_api", "https://www.themealdb.com/api/json/v1/1/random.php")
    featured_meal: dict[str, Any] | None = None
    mealdb_error: str | None = None

    try:
        resp = requests.get(
            mealdb_api,
            headers={"User-Agent": USER_AGENT},
            timeout=REQUEST_TIMEOUT,
        )
        if resp.status_code == 200:
            meals = resp.json().get("meals") or []
            if meals:
                m = meals[0]
                ingredients: list[str] = []
                for idx in range(1, 7):
                    ing = (m.get(f"strIngredient{idx}") or "").strip()
                    meas = (m.get(f"strMeasure{idx}") or "").strip()
                    if ing:
                        ingredients.append(f"{ing} ({meas})" if meas else ing)
                featured_meal = {
                    "name": (m.get("strMeal") or "").strip(),
                    "category": (m.get("strCategory") or "").strip(),
                    "area": (m.get("strArea") or "").strip(),
                    "ingredients": ingredients,
                    "source_url": (m.get("strSource") or m.get("strYoutube") or "").strip(),
                }
        else:
            mealdb_error = f"HTTP {resp.status_code}"
    except Exception as exc:
        mealdb_error = str(exc)

    return {
        "ok": True,
        "weekday": weekday_ja,
        "weather_label": weather_label,
        "jp_suggestions": jp_suggestions,
        "featured_meal": featured_meal,
        "mealdb_error": mealdb_error,
    }
