
from services.vendor_web_search import search_service_web


def discover_with_fallback(
    service: str,
    location: str,
    osm_search,
    coordinates: dict,
    radius_km: int,
) -> dict:
    """Try OpenStreetMap first, then use web search as fallback."""

    osm_error = None

    try:
        candidates = osm_search(
            latitude=coordinates["latitude"],
            longitude=coordinates["longitude"],
            radius_km=radius_km,
        )

        if candidates:
            first = candidates[0]
            return {
                "results": candidates,
                "discovery_source": "OpenStreetMap",
                "cache_status": first.get("cache_status", "unknown"),
                "is_stale": first.get("is_stale", False),
                "cache_age_seconds": first.get("cache_age_seconds"),
                "error": None,
            }

    except Exception as exc:
        osm_error = str(exc)
        print(f"[{service}] OSM search failed: {osm_error}")

    # Fallback to DuckDuckGo web search
    try:
        web_results = search_service_web(
            service=service,
            location=location,
            max_results=15,
        )

        for vendor in web_results:
            vendor["location"] = location
            vendor["location_status"] = "location_unverified"
            vendor["cache_status"] = "web_search"
            vendor["is_stale"] = False
            vendor["cache_age_seconds"] = None
            vendor["discovery_type"] = "web_lead"

        if web_results:
            return {
                "results": web_results,
                "discovery_source": "DuckDuckGo Search",
                "cache_status": "web_search",
                "is_stale": False,
                "cache_age_seconds": None,
                "error": None,
            }

    except Exception as exc:
        print(f"[{service}] Web fallback failed: {exc}")

    return {
        "results": [],
        "discovery_source": "none",
        "cache_status": "unavailable",
        "is_stale": False,
        "cache_age_seconds": None,
        "error": osm_error or "OSM and web search returned no results.",
    }
