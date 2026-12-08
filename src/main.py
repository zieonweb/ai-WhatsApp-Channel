"""Main entry point for the ai-WhatsApp-Channel multi-topic pipeline."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any, Callable

from src.adapters.infra_adapter import fetch_infrastructure
from src.adapters.news_adapter import fetch_news
from src.adapters.recipe_adapter import fetch_dinner_recipe
from src.adapters.tech_adapter import fetch_tech_monetize
from src.adapters.traffic_adapter import fetch_traffic
from src.adapters.weather_adapter import fetch_weather
from src.delivery.whatsapp_sender import (
    render_recipe_report,
    render_report,
    render_tech_report,
    send_whatsapp_message,
)

BASE_DIR = Path(__file__).resolve().parent.parent
PROFILES_PATH = BASE_DIR / "config" / "profiles.json"
TEMPLATES_PATH = BASE_DIR / "config" / "i18n_templates.json"
TOPICS_PATH = BASE_DIR / "config" / "topics.json"


def _load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def _run_driver_news(
    region_code: str,
    region_config: dict[str, Any],
    templates: dict[str, dict[str, str]],
    _topic_config: dict[str, Any],
) -> str:
    """Collect driver intelligence data and render localized report."""
    weather_data = fetch_weather(region_config)
    traffic_data = fetch_traffic(region_config)
    infra_data = fetch_infrastructure(region_config)
    news_data = fetch_news(region_config)

    return render_report(
        region_code=region_code,
        region_config=region_config,
        templates=templates,
        weather_data=weather_data,
        traffic_data=traffic_data,
        infra_data=infra_data,
        news_data=news_data,
    )


def _run_tech_monetize(
    region_code: str,
    region_config: dict[str, Any],
    _templates: dict[str, dict[str, str]],
    topic_config: dict[str, Any],
) -> str:
    """Collect trending tech & monetization specs and render report."""
    tech_data = fetch_tech_monetize(topic_config)
    return render_tech_report(
        region_code=region_code,
        region_config=region_config,
        tech_data=tech_data,
    )


def _run_dinner_recipe(
    region_code: str,
    region_config: dict[str, Any],
    _templates: dict[str, dict[str, str]],
    topic_config: dict[str, Any],
) -> str:
    """Collect weather-matched dinner ideas and render report."""
    recipe_data = fetch_dinner_recipe(region_config, topic_config)
    return render_recipe_report(
        region_code=region_code,
        region_config=region_config,
        recipe_data=recipe_data,
    )


TOPIC_HANDLERS: dict[
    str,
    Callable[[str, dict[str, Any], dict[str, dict[str, str]], dict[str, Any]], str],
] = {
    "driver_news": _run_driver_news,
    "tech_monetize": _run_tech_monetize,
    "dinner_recipe": _run_dinner_recipe,
}


def run_pipeline(region_code: str | None = None, topic_code: str | None = None) -> int:
    """Execute the end-to-end data collection and WhatsApp delivery pipeline."""
    profiles = _load_json(PROFILES_PATH)
    templates = _load_json(TEMPLATES_PATH)
    topics_doc = _load_json(TOPICS_PATH)

    regions = profiles.get("regions", {})
    default_region = profiles.get("default_region", "AU-SA")
    target_region = (
        region_code
        or os.getenv("TARGET_REGION", "").strip()
        or default_region
    )

    if target_region not in regions:
        available = ", ".join(sorted(regions.keys()))
        print(
            f"Error: Region '{target_region}' not found in {PROFILES_PATH}. "
            f"Available regions: {available}",
            file=sys.stderr,
        )
        return 1

    topics = topics_doc.get("topics", {})
    default_topic = topics_doc.get("default_topic", "driver_news")
    target_topic = (
        topic_code
        or os.getenv("TARGET_TOPIC", "").strip()
        or default_topic
    )

    if target_topic not in TOPIC_HANDLERS or target_topic not in topics:
        available_topics = ", ".join(sorted(TOPIC_HANDLERS.keys()))
        print(
            f"Error: Topic '{target_topic}' is not supported. "
            f"Available topics: {available_topics}",
            file=sys.stderr,
        )
        return 1

    region_config = regions[target_region]
    topic_config = topics[target_topic]
    handler = TOPIC_HANDLERS[target_topic]

    report = handler(target_region, region_config, templates, topic_config)
    send_whatsapp_message(report, output_path=BASE_DIR / "output" / "latest_report.txt")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="ai-WhatsApp-Channel Multi-Topic Intelligence Pipeline"
    )
    parser.add_argument(
        "--region",
        help="Region code in config/profiles.json (e.g., AU-SA, JP-515-0000, JP-460-0000)",
        default=None,
    )
    parser.add_argument(
        "--topic",
        help="Channel topic / type (driver_news, tech_monetize, dinner_recipe)",
        default=None,
    )
    args = parser.parse_args()
    return run_pipeline(region_code=args.region, topic_code=args.topic)


if __name__ == "__main__":
    raise SystemExit(main())
