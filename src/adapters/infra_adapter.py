"""Driver infrastructure adapter querying OpenStreetMap Overpass API."""

from __future__ import annotations

import math
from typing import Any

import requests

REQUEST_TIMEOUT = 12
OVERPASS_URL = "https://overpass-api.de/api/interpreter"
USER_AGENT = "ai-WhatsApp-Channel/1.0 (+https://github.com/ai-WhatsApp-Channel)"


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compute great-circle distance in kilometers between two coordinates."""
    r = 6371.0
    d_lat = math.radians(lat2 - lat1)
    d_lon = math.radians(lon2 - lon1)
    a = (
        math.sin(d_lat / 2) ** 2
        + math.cos(math.radians(lat1))
        * math.cos(math.radians(lat2))
        * math.sin(d_lon / 2) ** 2
    )
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def _extract_coords(element: dict[str, Any]) -> tuple[float, float] | None:
    """Extract (lat, lon) from an Overpass node, way, or relation element."""
    if "lat" in element and "lon" in element:
        return float(element["lat"]), float(element["lon"])
    center = element.get("center")
    if isinstance(center, dict) and "lat" in center and "lon" in center:
        return float(center["lat"]), float(center["lon"])
    return None


def fetch_infrastructure(region_config: dict[str, Any]) -> dict[str, Any]:
    """Query OSM Overpass for 24/7 fuel, HGV parking/rest stops, and EV chargers."""
    infra_cfg = region_config.get("adapters", {}).get("infrastructure", {})
    coords = region_config["coords"]
    lat = float(coords["lat"])
    lon = float(coords["lon"])
    radius = int(infra_cfg.get("radius_meters", 15000))
    fuel_reference = infra_cfg.get("fuel_reference", "OpenStreetMap")

    query = f"""
    [out:json][timeout:{REQUEST_TIMEOUT}];
    (
      nwr["amenity"="fuel"]["opening_hours"="24/7"](around:{radius},{lat},{lon});
      nwr["hgv"="yes"](around:{radius},{lat},{lon});
      nwr["amenity"="parking"](around:{radius},{lat},{lon});
      nwr["amenity"="charging_station"](around:{radius},{lat},{lon});
    );
    out center 150;
    """

    try:
        resp = requests.post(
            OVERPASS_URL,
            data={"data": query},
            headers={"User-Agent": USER_AGENT},
            timeout=REQUEST_TIMEOUT,
        )
        if resp.status_code != 200:
            return {
                "ok": False,
                "radius_km": round(radius / 1000, 1),
                "fuel_reference": fuel_reference,
                "error": f"HTTP {resp.status_code}",
            }

        elements = resp.json().get("elements", [])
        fuel_count = 0
        hgv_count = 0
        ev_count = 0
        named_facilities: list[tuple[float, str]] = []
        seen_names: set[str] = set()

        for el in elements:
            tags = el.get("tags", {})
            amenity = tags.get("amenity", "")
            opening_hours = tags.get("opening_hours", "")
            hgv = tags.get("hgv", "")

            category = None
            if amenity == "fuel" and opening_hours == "24/7":
                fuel_count += 1
                category = "24/7 Fuel"
            elif hgv == "yes" or amenity == "parking":
                hgv_count += 1
                category = "HGV/Rest Parking"
            elif amenity == "charging_station":
                ev_count += 1
                category = "EV Charger"

            name = (tags.get("name") or "").strip()
            el_coords = _extract_coords(el)
            if name and category and el_coords and name not in seen_names:
                seen_names.add(name)
                dist = _haversine_km(lat, lon, el_coords[0], el_coords[1])
                suburb = tags.get("addr:suburb") or tags.get("addr:city") or ""
                loc_str = f"{suburb}, " if suburb else ""
                label = (
                    f"[{category}] {name} ({loc_str}{dist:.1f} km | "
                    f"{el_coords[0]:.4f}, {el_coords[1]:.4f})"
                )
                named_facilities.append((dist, label))

        named_facilities.sort(key=lambda item: item[0])
        nearest = [label for _, label in named_facilities[:3]]

        return {
            "ok": True,
            "radius_km": round(radius / 1000, 1),
            "fuel_count": fuel_count,
            "hgv_count": hgv_count,
            "ev_count": ev_count,
            "fuel_reference": fuel_reference,
            "nearest": nearest,
        }
    except Exception as exc:
        return {
            "ok": False,
            "radius_km": round(radius / 1000, 1),
            "fuel_reference": fuel_reference,
            "error": str(exc),
        }
