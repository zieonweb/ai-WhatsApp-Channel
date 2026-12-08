"""Traffic incident adapter using a strategy registry per region."""

from __future__ import annotations

import os
from typing import Any, Callable

import feedparser
import requests

REQUEST_TIMEOUT = 12
USER_AGENT = "ai-WhatsApp-Channel/1.0 (+https://github.com/ai-WhatsApp-Channel)"


def _filter_by_priority_roads(items: list[str], priority_roads: list[str], limit: int = 4) -> list[str]:
    """Prioritize items mentioning configured priority roads, then fill up to `limit`."""
    if not items:
        return []
    if not priority_roads:
        return items[:limit]

    roads_lower = [r.lower() for r in priority_roads]
    prioritized: list[str] = []
    others: list[str] = []
    for item in items:
        item_lower = item.lower()
        if any(road in item_lower for road in roads_lower):
            prioritized.append(item)
        else:
            others.append(item)
    return (prioritized + others)[:limit]


def _handle_au_sa_traffic(traffic_cfg: dict[str, Any]) -> dict[str, Any]:
    """Fetch SA traffic datasets/incidents from data.sa.gov.au CKAN API."""
    endpoint = traffic_cfg.get("endpoint", "")
    fallback_url = traffic_cfg.get("fallback_url", "https://traffic.sa.gov.au")
    priority_roads = traffic_cfg.get("priority_roads", [])

    if not endpoint:
        return {
            "ok": False,
            "items": [],
            "fallback_url": fallback_url,
            "priority_roads": priority_roads,
            "reason": "No endpoint configured",
        }

    resp = requests.get(
        endpoint,
        headers={"User-Agent": USER_AGENT},
        timeout=REQUEST_TIMEOUT,
    )
    if resp.status_code != 200:
        return {
            "ok": False,
            "items": [],
            "fallback_url": fallback_url,
            "priority_roads": priority_roads,
            "reason": f"HTTP {resp.status_code}",
        }

    content_type = resp.headers.get("Content-Type", "").lower()
    items: list[str] = []
    if "json" in content_type:
        payload = resp.json()
        # Support CKAN package_search or GeoJSON features if endpoint returns either
        features = payload.get("features")
        if isinstance(features, list):
            for feat in features:
                props = feat.get("properties", {})
                title = props.get("title") or props.get("headline") or props.get("road") or props.get("description")
                if title:
                    items.append(str(title).strip())
        else:
            results = payload.get("result", {}).get("results", [])
            for pkg in results:
                title = pkg.get("title")
                if title:
                    items.append(f"[SA Open Data] {str(title).strip()}")
    else:
        parsed = feedparser.parse(resp.content)
        for entry in parsed.entries:
            title = (entry.get("title") or "").strip()
            if title:
                items.append(title)

    filtered = _filter_by_priority_roads(items, priority_roads, limit=4)
    return {
        "ok": True,
        "items": filtered,
        "fallback_url": fallback_url,
        "priority_roads": priority_roads,
        "reason": None,
    }


def _handle_au_nsw_livetraffic(traffic_cfg: dict[str, Any]) -> dict[str, Any]:
    """Fetch NSW Live Traffic incidents using optional NSW_TRANSPORT_API_KEY."""
    endpoint = traffic_cfg.get("endpoint", "")
    fallback_url = traffic_cfg.get("fallback_url", "https://www.livetraffic.com")
    priority_roads = traffic_cfg.get("priority_roads", [])
    api_key = os.getenv("NSW_TRANSPORT_API_KEY", "").strip()

    if not api_key:
        return {
            "ok": False,
            "items": [],
            "fallback_url": fallback_url,
            "priority_roads": priority_roads,
            "reason": "NSW_TRANSPORT_API_KEY not set",
        }

    resp = requests.get(
        endpoint,
        headers={
            "Authorization": f"apikey {api_key}",
            "Accept": "application/json",
            "User-Agent": USER_AGENT,
        },
        timeout=REQUEST_TIMEOUT,
    )
    if resp.status_code != 200:
        return {
            "ok": False,
            "items": [],
            "fallback_url": fallback_url,
            "priority_roads": priority_roads,
            "reason": f"HTTP {resp.status_code}",
        }

    payload = resp.json()
    items: list[str] = []
    for feat in payload.get("features", []):
        props = feat.get("properties", {})
        headline = props.get("headline") or props.get("displayName") or ""
        roads = props.get("roads", [])
        road_name = roads[0].get("mainStreet", "") if roads and isinstance(roads[0], dict) else ""
        label = f"{road_name}: {headline}".strip(": ") if road_name or headline else ""
        if label:
            items.append(label)

    filtered = _filter_by_priority_roads(items, priority_roads, limit=4)
    return {
        "ok": True,
        "items": filtered,
        "fallback_url": fallback_url,
        "priority_roads": priority_roads,
        "reason": None,
    }


def _handle_au_vic_traffic(traffic_cfg: dict[str, Any]) -> dict[str, Any]:
    """Fetch VIC traffic RSS/API feed or fall back gracefully."""
    endpoint = traffic_cfg.get("endpoint", "")
    fallback_url = traffic_cfg.get("fallback_url", "https://traffic.transport.vic.gov.au")
    priority_roads = traffic_cfg.get("priority_roads", [])

    if not endpoint:
        return {
            "ok": False,
            "items": [],
            "fallback_url": fallback_url,
            "priority_roads": priority_roads,
            "reason": "No endpoint configured",
        }

    resp = requests.get(
        endpoint,
        headers={"User-Agent": USER_AGENT},
        timeout=REQUEST_TIMEOUT,
    )
    if resp.status_code != 200:
        return {
            "ok": False,
            "items": [],
            "fallback_url": fallback_url,
            "priority_roads": priority_roads,
            "reason": f"HTTP {resp.status_code}",
        }

    parsed = feedparser.parse(resp.content)
    items = [
        (entry.get("title") or "").strip()
        for entry in parsed.entries
        if (entry.get("title") or "").strip()
    ]
    if not items:
        return {
            "ok": False,
            "items": [],
            "fallback_url": fallback_url,
            "priority_roads": priority_roads,
            "reason": "No RSS/incident feed items returned",
        }

    filtered = _filter_by_priority_roads(items, priority_roads, limit=4)
    return {
        "ok": True,
        "items": filtered,
        "fallback_url": fallback_url,
        "priority_roads": priority_roads,
        "reason": None,
    }


def _handle_generic_rss(traffic_cfg: dict[str, Any]) -> dict[str, Any]:
    """Fetch generic RSS traffic feed or fall back to official map URL."""
    endpoint = traffic_cfg.get("endpoint", "")
    fallback_url = traffic_cfg.get("fallback_url", "")
    priority_roads = traffic_cfg.get("priority_roads", [])

    if not endpoint:
        return {
            "ok": False,
            "items": [],
            "fallback_url": fallback_url,
            "priority_roads": priority_roads,
            "reason": "Official map link only (no RSS endpoint configured)",
        }

    resp = requests.get(
        endpoint,
        headers={"User-Agent": USER_AGENT},
        timeout=REQUEST_TIMEOUT,
    )
    if resp.status_code != 200:
        return {
            "ok": False,
            "items": [],
            "fallback_url": fallback_url,
            "priority_roads": priority_roads,
            "reason": f"HTTP {resp.status_code}",
        }

    parsed = feedparser.parse(resp.content)
    items = [
        (entry.get("title") or "").strip()
        for entry in parsed.entries
        if (entry.get("title") or "").strip()
    ]
    filtered = _filter_by_priority_roads(items, priority_roads, limit=4)
    return {
        "ok": True,
        "items": filtered,
        "fallback_url": fallback_url,
        "priority_roads": priority_roads,
        "reason": None,
    }


TRAFFIC_ADAPTERS: dict[str, Callable[[dict[str, Any]], dict[str, Any]]] = {
    "au_sa_traffic": _handle_au_sa_traffic,
    "au_nsw_livetraffic": _handle_au_nsw_livetraffic,
    "au_vic_traffic": _handle_au_vic_traffic,
    "generic_rss": _handle_generic_rss,
}


def fetch_traffic(region_config: dict[str, Any]) -> dict[str, Any]:
    """Dispatch traffic data collection to the configured regional adapter."""
    traffic_cfg = region_config.get("adapters", {}).get("traffic", {})
    adapter_type = traffic_cfg.get("type", "generic_rss")
    fallback_url = traffic_cfg.get("fallback_url", "")
    priority_roads = traffic_cfg.get("priority_roads", [])

    handler = TRAFFIC_ADAPTERS.get(adapter_type, _handle_generic_rss)
    try:
        return handler(traffic_cfg)
    except Exception as exc:
        return {
            "ok": False,
            "items": [],
            "fallback_url": fallback_url,
            "priority_roads": priority_roads,
            "reason": str(exc),
        }
