"""Monetizable tech & specification proposal adapter (HN Show, GitHub Trending, Tech RSS)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import feedparser
import requests

REQUEST_TIMEOUT = 12
USER_AGENT = "ai-WhatsApp-Channel/1.0 (+https://github.com/ai-WhatsApp-Channel)"


def _fetch_hn_show(hn_api: str) -> list[dict[str, str]]:
    """Fetch recent Show HN projects via Algolia HN Search API."""
    if not hn_api:
        return []
    try:
        resp = requests.get(
            hn_api,
            headers={"User-Agent": USER_AGENT},
            timeout=REQUEST_TIMEOUT,
        )
        if resp.status_code != 200:
            return []
        hits = resp.json().get("hits", [])
        results: list[dict[str, str]] = []
        for hit in hits[:3]:
            title = (hit.get("title") or "").strip()
            url = (hit.get("url") or f"https://news.ycombinator.com/item?id={hit.get('objectID', '')}").strip()
            points = hit.get("points") or 0
            if title:
                results.append({"title": title, "url": url, "points": str(points)})
        return results
    except Exception:
        return []


def _fetch_github_trending(github_api: str) -> list[dict[str, str]]:
    """Fetch recently active high-star GitHub repositories without auth."""
    if not github_api:
        return []
    try:
        since_date = (datetime.now(timezone.utc) - timedelta(days=14)).strftime("%Y-%m-%d")
        params = {
            "q": f"stars:>100 pushed:>{since_date}",
            "sort": "stars",
            "order": "desc",
            "per_page": 3,
        }
        resp = requests.get(
            github_api,
            params=params,
            headers={
                "Accept": "application/vnd.github+json",
                "User-Agent": USER_AGENT,
            },
            timeout=REQUEST_TIMEOUT,
        )
        if resp.status_code != 200:
            return []
        items = resp.json().get("items", [])
        results: list[dict[str, str]] = []
        for repo in items[:3]:
            name = repo.get("full_name", "")
            desc = (repo.get("description") or "No description").strip()
            stars = repo.get("stargazers_count", 0)
            url = repo.get("html_url", "")
            if name:
                results.append({
                    "name": name,
                    "description": desc[:100],
                    "stars": str(stars),
                    "url": url,
                })
        return results
    except Exception:
        return []


def _fetch_tech_rss(feeds: list[str]) -> list[dict[str, str]]:
    """Fetch top articles from configured tech RSS feeds."""
    articles: list[dict[str, str]] = []
    for feed_url in feeds:
        try:
            resp = requests.get(
                feed_url,
                headers={"User-Agent": USER_AGENT},
                timeout=REQUEST_TIMEOUT,
            )
            if resp.status_code != 200:
                continue
            parsed = feedparser.parse(resp.content)
            for entry in parsed.entries[:2]:
                title = (entry.get("title") or "").strip()
                link = (entry.get("link") or "").strip()
                if title:
                    articles.append({"title": title, "link": link})
            if len(articles) >= 3:
                break
        except Exception:
            continue
    return articles[:3]


def fetch_tech_monetize(topic_config: dict[str, Any]) -> dict[str, Any]:
    """Collect trending tech & generate actionable monetization spec ideas."""
    try:
        hn_items = _fetch_hn_show(topic_config.get("hn_api", ""))
        gh_items = _fetch_github_trending(topic_config.get("github_api", ""))
        rss_items = _fetch_tech_rss(topic_config.get("rss_feeds", []))

        if not hn_items and not gh_items and not rss_items:
            return {
                "ok": False,
                "error": "All tech trend sources were unreachable",
            }

        spec_ideas = [
            "自動化Bot / マイクロSaaS: 特定業界の公開データ（RSS/API）を自動要約し、有料WhatsApp・LINE配信する月額サブスクモデル",
            "ニッチ向けAIワークフロー受託: オープンソースツールをテンプレート化し、初期設定＋保守費用で提供するパッケージ案件",
        ]

        return {
            "ok": True,
            "hn_items": hn_items,
            "gh_items": gh_items,
            "rss_items": rss_items,
            "spec_ideas": spec_ideas,
        }
    except Exception as exc:
        return {"ok": False, "error": str(exc)}
