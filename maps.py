"""Location matching, Google Maps links, and 3-tier Recycler Finder for all cities.

Tier 1: Rows already in SQLite (Ahmedabad from data/recyclers.csv + any added rows)
Tier 2: Cached AI web research in data/cache/<CITY>.json (explicitly labelled
        'AI-researched, unverified: call before visiting')
Tier 3: Always-working Google Maps search and directions links
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any
from urllib.parse import quote_plus

import ai_router
import db

CACHE_DIR = Path(__file__).resolve().parent.parent / "data" / "cache"


def maps_search_url(query: str) -> str:
    """Return a Google Maps search URL for the given query text."""
    return f"https://www.google.com/maps/search/?api=1&query={quote_plus(query.strip())}"


def maps_directions_url(destination: str) -> str:
    """Return a Google Maps directions URL for the given address or place."""
    return f"https://www.google.com/maps/dir/?api=1&destination={quote_plus(destination.strip())}"


def _safe_city_slug(city: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9_-]+", "_", (city or "CITY").strip()).strip("_").upper()
    return slug or "CITY"


def _load_city_cache(city: str, cache_dir: Path = CACHE_DIR) -> list[dict[str, Any]]:
    path = cache_dir / f"{_safe_city_slug(city)}.json"
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def _save_city_cache(city: str, rows: list[dict[str, Any]], cache_dir: Path = CACHE_DIR) -> Path:
    cache_dir.mkdir(parents=True, exist_ok=True)
    path = cache_dir / f"{_safe_city_slug(city)}.json"
    path.write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")
    return path


def find_recyclers_for_city(
    city: str,
    area: str = "",
    pincode: str = "",
    *,
    allow_web_research: bool = True,
    db_path: Path | str = db.DEFAULT_DB_PATH,
    cache_dir: Path = CACHE_DIR,
) -> dict[str, Any]:
    """3-Tier Recycler Finder (Ahmedabad uses provided CSV; any other city uses Tier 1->2->3)."""
    clean_city = (city or "").strip() or "Ahmedabad"
    clean_area = (area or "").strip()
    clean_pin = (pincode or "").strip()

    # Tier 1: Database rows for this city (exclude info_only rows)
    db_rows = [
        r
        for r in db.list_directory_centres(city=clean_city, db_path=db_path)
        if "info_only" not in {p.strip() for p in (r.get("app_route_fit") or "").split("|")}
        and (r.get("accepts_ewaste") or "").strip().lower() == "yes"
    ]
    if db_rows:
        area_low = clean_area.lower()

        def _rank(r: dict[str, Any]) -> tuple[int, str]:
            if clean_pin and r.get("pincode", "").strip() == clean_pin:
                return (0, r["centre_id"])
            if area_low and area_low in r.get("area", "").lower():
                return (1, r["centre_id"])
            if area_low and area_low in r.get("zone_areas", "").lower():
                return (2, r["centre_id"])
            return (3, r["centre_id"])

        ranked = sorted(db_rows, key=_rank)
        return {
            "tier": "Tier 1 (Local Directory DB)",
            "city": clean_city,
            "centres": ranked,
            "maps_search": maps_search_url(f"e-waste recycler in {clean_area + ' ' if clean_area else ''}{clean_city}"),
            "note": f"Showing {len(ranked)} directory centre(s) from database for {clean_city}. Verification status is shown as provided.",
        }

    # Tier 2: Cached city JSON or optional AI web research (never invent phones/addresses)
    cached = _load_city_cache(clean_city, cache_dir=cache_dir)
    if not cached and allow_web_research:
        researched = ai_router.research_city_recyclers(clean_city)
        if researched:
            _save_city_cache(clean_city, researched, cache_dir=cache_dir)
            cached = researched

    if cached:
        enriched = []
        for item in cached:
            name = (item.get("name") or "").strip()
            addr = (item.get("address") or "").strip()
            phone = (item.get("phone") or "").strip()
            enriched.append(
                {
                    "name": name or f"E-waste Centre ({clean_city})",
                    "area": item.get("area") or clean_area or clean_city,
                    "full_address": addr or "Not available",
                    "phone": phone or "Not available",
                    "hours": item.get("hours") or "Not available",
                    "verification_status": "AI-researched, unverified: call before visiting",
                    "source": item.get("source") or "CPCB / State Pollution Control Board search",
                    "maps_search_link": maps_search_url(f"{name} {clean_city}"),
                    "maps_directions_link": maps_directions_url(addr or f"{name}, {clean_city}"),
                }
            )
        return {
            "tier": "Tier 2 (Cached AI Web Research)",
            "city": clean_city,
            "centres": enriched,
            "maps_search": maps_search_url(f"e-waste recycler in {clean_city}"),
            "note": "Every Tier 2 result is labelled 'AI-researched, unverified: call before visiting'.",
        }

    # Tier 3: Always-working Google Maps fallback links
    q_area = f"{clean_area} {clean_city}".strip()
    return {
        "tier": "Tier 3 (Google Maps Links — Always Available)",
        "city": clean_city,
        "centres": [],
        "maps_search": maps_search_url(f"e-waste recycler in {q_area}"),
        "maps_cpcb": maps_search_url(f"CPCB authorised e-waste recycler {clean_city}"),
        "maps_directions": maps_directions_url(f"e-waste collection centre, {q_area}"),
        "note": (
            f"No centre listed for {clean_city} in local database or cache yet. "
            "Use the verified Google Maps search and directions links below."
        ),
    }
