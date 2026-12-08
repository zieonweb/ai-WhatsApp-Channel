"""Vehicle recall, road law, and safety news adapter using RSS keyword filtering."""

from __future__ import annotations

from typing import Any

import feedparser
import requests

REQUEST_TIMEOUT = 12
USER_AGENT = "ai-WhatsApp-Channel/1.0 (+https://github.com/ai-WhatsApp-Channel)"


def fetch_news(region_config: dict[str, Any]) -> dict[str, Any]:
    """Fetch RSS feeds and filter up to 3 entries matching configured keywords."""
    news_cfg = region_config.get("adapters", {}).get("news_recall", {})
    feeds = news_cfg.get("feeds", [])
    keywords = [str(k).lower() for k in news_cfg.get("keywords", [])]

    if not feeds:
        return {"ok": True, "items": []}

    matched_items: list[dict[str, str]] = []
    seen_links: set[str] = set()
    errors: list[str] = []

    try:
        for feed_url in feeds:
            try:
                resp = requests.get(
                    feed_url,
                    headers={"User-Agent": USER_AGENT},
                    timeout=REQUEST_TIMEOUT,
                )
                if resp.status_code != 200:
                    errors.append(f"{feed_url}: HTTP {resp.status_code}")
                    continue

                parsed = feedparser.parse(resp.content)
                for entry in parsed.entries:
                    title = (entry.get("title") or "").strip()
                    summary = (entry.get("summary") or entry.get("description") or "").strip()
                    link = (entry.get("link") or "").strip()
                    haystack = f"{title} {summary}".lower()

                    if not title:
                        continue
                    if keywords and not any(kw in haystack for kw in keywords):
                        continue
                    if link and link in seen_links:
                        continue

                    if link:
                        seen_links.add(link)
                    matched_items.append({"title": title, "link": link})
                    if len(matched_items) >= 3:
                        return {"ok": True, "items": matched_items}
            except Exception as exc:
                errors.append(f"{feed_url}: {exc}")

        if not matched_items and len(errors) == len(feeds):
            return {"ok": False, "items": [], "error": "; ".join(errors)}

        return {"ok": True, "items": matched_items[:3]}
    except Exception as exc:
        return {"ok": False, "items": [], "error": str(exc)}
