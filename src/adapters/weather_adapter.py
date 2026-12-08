"""Weather and road hazard adapter using Open-Meteo and regional alert RSS feeds."""

from __future__ import annotations

from typing import Any

import feedparser
import requests

REQUEST_TIMEOUT = 12
OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"
USER_AGENT = "ai-WhatsApp-Channel/1.0 (+https://github.com/ai-WhatsApp-Channel)"


def _fetch_alert_titles(alert_rss: str, limit: int = 2) -> list[str]:
    """Fetch up to `limit` active warning titles from an RSS/Atom feed."""
    if not alert_rss:
        return []
    try:
        resp = requests.get(
            alert_rss,
            headers={"User-Agent": USER_AGENT},
            timeout=REQUEST_TIMEOUT,
        )
        if resp.status_code != 200:
            return []
        parsed = feedparser.parse(resp.content)
        titles: list[str] = []
        for entry in parsed.entries[:limit]:
            title = (entry.get("title") or "").strip()
            if title:
                titles.append(title)
        return titles
    except Exception:
        return []


def fetch_weather(region_config: dict[str, Any]) -> dict[str, Any]:
    """Fetch daily weather forecast, compute road hazard flags, and parse alert RSS."""
    try:
        coords = region_config["coords"]
        units = region_config.get("units", {})
        weather_cfg = region_config.get("adapters", {}).get("weather", {})
        wind_unit = units.get("wind", "kmh")
        timezone = region_config.get("timezone", "UTC")

        params = {
            "latitude": coords["lat"],
            "longitude": coords["lon"],
            "daily": "temperature_2m_min,temperature_2m_max,precipitation_sum,wind_speed_10m_max",
            "wind_speed_unit": wind_unit,
            "timezone": timezone,
            "forecast_days": 1,
        }
        resp = requests.get(
            OPEN_METEO_URL,
            params=params,
            headers={"User-Agent": USER_AGENT},
            timeout=REQUEST_TIMEOUT,
        )
        if resp.status_code != 200:
            return {
                "ok": False,
                "error": f"HTTP {resp.status_code}",
            }

        data = resp.json()
        daily = data.get("daily", {})
        min_temp = float(daily["temperature_2m_min"][0])
        max_temp = float(daily["temperature_2m_max"][0])
        precip = float(daily["precipitation_sum"][0])
        max_wind = float(daily["wind_speed_10m_max"][0])

        ice_risk = min_temp <= 2.0 and precip > 0.0
        wind_threshold = 11.0 if wind_unit == "ms" else 40.0
        wind_risk = max_wind >= wind_threshold

        alert_titles = _fetch_alert_titles(weather_cfg.get("alert_rss", ""), limit=2)

        return {
            "ok": True,
            "min_temp": round(min_temp, 1),
            "max_temp": round(max_temp, 1),
            "precip": round(precip, 1),
            "max_wind": round(max_wind, 1),
            "wind_unit": "m/s" if wind_unit == "ms" else "km/h",
            "ice_risk": ice_risk,
            "wind_risk": wind_risk,
            "alerts": alert_titles,
        }
    except Exception as exc:
        return {
            "ok": False,
            "error": str(exc),
        }
