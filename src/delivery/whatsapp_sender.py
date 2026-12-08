"""Localized report formatter and WhatsApp Channel dispatcher (WAHA / Webhook / Dry-Run)."""

from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import requests

REQUEST_TIMEOUT = 12


def render_report(
    region_code: str,
    region_config: dict[str, Any],
    templates: dict[str, dict[str, str]],
    weather_data: dict[str, Any],
    traffic_data: dict[str, Any],
    infra_data: dict[str, Any],
    news_data: dict[str, Any],
) -> str:
    """Format the collected driver intelligence into a localized WhatsApp message."""
    lang = region_config.get("language", "en")
    t = templates.get(lang) or templates["en"]
    hazards_only = bool(region_config.get("hazards_only", False))

    tz_name = region_config.get("timezone", "UTC")
    try:
        local_dt = datetime.now(ZoneInfo(tz_name))
    except Exception:
        local_dt = datetime.utcnow()
    local_time_str = local_dt.strftime("%Y-%m-%d %H:%M")

    lines: list[str] = [
        t["header_title"],
        t["region_label"].format(
            display_name=region_config.get("display_name", region_code),
            region_code=region_code,
        ),
        t["timestamp_label"].format(local_time=local_time_str, timezone=tz_name),
        "",
        t["section_weather"],
    ]

    # 1. Weather & Road Hazard
    if weather_data.get("ok"):
        lines.append(
            t["weather_summary"].format(
                min_temp=weather_data["min_temp"],
                max_temp=weather_data["max_temp"],
                precip=weather_data["precip"],
                max_wind=weather_data["max_wind"],
                wind_unit=weather_data["wind_unit"],
            )
        )
        has_hazard = False
        if weather_data.get("ice_risk"):
            lines.append(t["weather_hazard_ice"])
            has_hazard = True
        if weather_data.get("wind_risk"):
            lines.append(t["weather_hazard_wind"])
            has_hazard = True
        if not has_hazard and not hazards_only:
            lines.append(t["weather_hazard_clear"])

        alerts = weather_data.get("alerts", [])
        if alerts:
            lines.append(t["weather_alerts_header"])
            for alert in alerts:
                lines.append(f"• {alert}")
        elif not hazards_only:
            lines.append(t["weather_alerts_header"])
            lines.append(t["weather_alerts_none"])
    elif not hazards_only:
        lines.append(t["weather_fallback"].format(error=weather_data.get("error", "Unknown error")))

    lines.extend(["", t["section_traffic"]])

    # 2. Traffic
    priority_roads = traffic_data.get("priority_roads", [])
    if priority_roads:
        lines.append(t["traffic_priority_note"].format(roads=", ".join(priority_roads)))

    fallback_url = traffic_data.get("fallback_url", "")
    if traffic_data.get("ok"):
        items = traffic_data.get("items", [])
        if items:
            for item in items:
                lines.append(f"• {item}")
        elif not hazards_only:
            lines.append(t["traffic_no_incidents"])
    elif not hazards_only:
        lines.append(t["traffic_fallback"].format(reason=traffic_data.get("reason", "Unavailable")))

    if fallback_url:
        lines.append(t["traffic_map_link"].format(url=fallback_url))

    # 3. Infrastructure
    if infra_data.get("ok"):
        lines.extend(["", t["section_infra"]])
        lines.append(
            t["infra_counts"].format(
                radius_km=infra_data["radius_km"],
                fuel_count=infra_data["fuel_count"],
                hgv_count=infra_data["hgv_count"],
                ev_count=infra_data["ev_count"],
            )
        )
        lines.append(t["infra_fuel_ref"].format(fuel_reference=infra_data["fuel_reference"]))
        nearest = infra_data.get("nearest", [])
        if nearest:
            lines.append(t["infra_nearest_header"])
            for fac in nearest:
                lines.append(f"• {fac}")
        elif not hazards_only:
            lines.append(t["infra_nearest_header"])
            lines.append(t["infra_none_named"])
    elif not hazards_only:
        lines.extend(["", t["section_infra"]])
        lines.append(t["infra_fallback"].format(error=infra_data.get("error", "Unknown error")))

    # 4. Vehicle Recalls & Road Law News
    if news_data.get("ok"):
        news_items = news_data.get("items", [])
        if news_items:
            lines.extend(["", t["section_news"]])
            for item in news_items:
                title = item.get("title", "")
                link = item.get("link", "")
                lines.append(f"• {title}" + (f"\n  {link}" if link else ""))
        elif not hazards_only:
            lines.extend(["", t["section_news"]])
            lines.append(t["news_none"])
    elif not hazards_only:
        lines.extend(["", t["section_news"]])
        lines.append(t["news_fallback"].format(error=news_data.get("error", "Unknown error")))

    lines.extend(["", t["footer"]])
    return "\n".join(lines)


def _format_local_time(region_config: dict[str, Any]) -> tuple[str, str]:
    """Return formatted local timestamp and timezone name."""
    tz_name = region_config.get("timezone", "Asia/Tokyo")
    try:
        local_dt = datetime.now(ZoneInfo(tz_name))
    except Exception:
        local_dt = datetime.utcnow()
    return local_dt.strftime("%Y-%m-%d %H:%M"), tz_name


def render_tech_report(
    region_code: str,
    region_config: dict[str, Any],
    tech_data: dict[str, Any],
) -> str:
    """Format the monetizable tech & specification proposal briefing."""
    local_time_str, tz_name = _format_local_time(region_config)
    lines: list[str] = [
        "💡 *ネットで稼げる技術・仕様提案チャンネル*",
        f"🕒 *配信時刻*: {local_time_str} ({tz_name}) | 基準エリア: `{region_code}`",
        "",
    ]

    if not tech_data.get("ok"):
        lines.append(f"⚠️ 技術トレンドデータの取得に失敗しました（{tech_data.get('error', 'Unknown error')}）。")
    else:
        gh_items = tech_data.get("gh_items", [])
        lines.append("🔥 *1. GitHub 注目の最新急上昇リポジトリ*")
        if gh_items:
            for item in gh_items:
                lines.append(f"• *{item['name']}* (⭐ {item['stars']})")
                lines.append(f"  {item['description']}")
                lines.append(f"  {item['url']}")
        else:
            lines.append("• 取得できるリポジトリがありませんでした。")

        hn_items = tech_data.get("hn_items", [])
        lines.extend(["", "🚀 *2. Show HN（個人開発・新サービス事例）*"])
        if hn_items:
            for item in hn_items:
                lines.append(f"• {item['title']} (▲ {item['points']})\n  {item['url']}")
        else:
            lines.append("• 取得できる事例がありませんでした。")

        rss_items = tech_data.get("rss_items", [])
        lines.extend(["", "📰 *3. エンジニア向け技術トレンド記事*"])
        if rss_items:
            for item in rss_items:
                lines.append(f"• {item['title']}\n  {item['link']}")
        else:
            lines.append("• 本日の該当記事はありませんでした。")

        spec_ideas = tech_data.get("spec_ideas", [])
        lines.extend(["", "💰 *4. 本日の収益化・仕様アイデア提案*"])
        for idea in spec_ideas:
            lines.append(f"• {idea}")

    lines.extend(["", "🤖 _Powered by ai-WhatsApp-Channel (Zero-Cost Multi-Topic Pipeline)_"])
    return "\n".join(lines)


def render_recipe_report(
    region_code: str,
    region_config: dict[str, Any],
    recipe_data: dict[str, Any],
) -> str:
    """Format the daily dinner recipe proposal briefing."""
    local_time_str, tz_name = _format_local_time(region_config)
    display_name = region_config.get("display_name", region_code)
    lines: list[str] = [
        "🍳 *毎日の夕飯 レシピ提案チャンネル*",
        f"📍 *対象エリア*: {display_name} (`{region_code}`)",
        f"🕒 *配信時刻*: {local_time_str}（{recipe_data.get('weekday', '')}曜日）",
        "",
        f"🌦️ *今日の気候コンディション*: {recipe_data.get('weather_label', '')}",
        "",
        "🍚 *1. 本日の和食・時短おすすめ献立*",
    ]

    for idx, dish in enumerate(recipe_data.get("jp_suggestions", []), start=1):
        lines.append(f"{idx}. {dish}")

    lines.extend(["", "🌍 *2. 本日の洋食・ワールドレシピ（TheMealDBピックアップ）*"])
    meal = recipe_data.get("featured_meal")
    if meal:
        lines.append(f"• *料理名*: {meal['name']}（{meal['area']} / {meal['category']}）")
        if meal.get("ingredients"):
            lines.append(f"• *主な材料*: {', '.join(meal['ingredients'])}")
        if meal.get("source_url"):
            lines.append(f"• *作り方・参考URL*: {meal['source_url']}")
    else:
        err = recipe_data.get("mealdb_error") or "Unavailable"
        lines.append(f"⚠️ ワールドレシピの取得に失敗しました（{err}）。上の和食献立をご活用ください。")

    lines.extend(["", "🤖 _Powered by ai-WhatsApp-Channel (Zero-Cost Multi-Topic Pipeline)_"])
    return "\n".join(lines)


def send_whatsapp_message(message: str, output_path: Path | None = None) -> None:
    """Send message to WhatsApp webhook (WAHA/generic) or run in Dry-Run mode."""
    webhook_url = os.getenv("WHATSAPP_WEBHOOK_URL", "").strip()
    api_key = os.getenv("WHATSAPP_API_KEY", "").strip()
    channel_id = os.getenv("WHATSAPP_CHANNEL_ID", "").strip()

    if not webhook_url:
        print("=== [DRY-RUN MODE] WHATSAPP_WEBHOOK_URL is not set ===")
        print(message)
        print("=== [END OF REPORT] ===")

        target_file = output_path or Path("output/latest_report.txt")
        target_file.parent.mkdir(parents=True, exist_ok=True)
        target_file.write_text(message, encoding="utf-8")
        print(f"Saved dry-run report to {target_file}")
        return

    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["X-Api-Key"] = api_key
        headers["Authorization"] = f"Bearer {api_key}"

    payload = {
        "session": os.getenv("WHATSAPP_SESSION", "default"),
        "chatId": channel_id,
        "text": message,
    }

    resp = requests.post(
        webhook_url,
        json=payload,
        headers=headers,
        timeout=REQUEST_TIMEOUT,
    )
    resp.raise_for_status()
    print(f"Successfully dispatched WhatsApp briefing (HTTP {resp.status_code}).")
