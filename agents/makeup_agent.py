
from services.location_service import get_location_coordinates
from services.makeup_search import search_makeup_artists
from services.makeup_filter import rank_makeup_artists
from services.service_discovery_fallback import discover_with_fallback


def makeup_discovery_agent(event_request: dict) -> dict:
    location = event_request.get("location")
    radius_km = event_request.get("radius_km", 60)

    if not location:
        return {
            "makeup_results": [],
            "ranked_makeup_results": [],
            "makeup_error": "Location is required.",
        }

    try:
        coordinates = get_location_coordinates(location)

        discovery = discover_with_fallback(
            service="makeup",
            location=location,
            osm_search=search_makeup_artists,
            coordinates=coordinates,
            radius_km=radius_km,
        )

        candidates = discovery["results"]
        ranked_candidates = rank_makeup_artists(
            candidates,
            event_request,
        )

        for vendor in ranked_candidates:
            vendor.setdefault(
                "location",
                coordinates.get("display_name", location),
            )
            vendor["discovery_source"] = discovery["discovery_source"]

            if vendor.get("discovery_type") == "web_lead":
                vendor["verification_status"] = "unverified"
                vendor["location_status"] = "location_unverified"
                vendor["contact_profile"] = {
                    "name": vendor.get("name"),
                    "web_search_status": "not_attempted",
                }

        return {
            "makeup_results": candidates,
            "ranked_makeup_results": ranked_candidates,
            "makeup_error": discovery.get("error"),
            "resolved_location": coordinates.get("display_name", location),
            "makeup_discovery_source": discovery["discovery_source"],
            "makeup_cache_status": discovery["cache_status"],
            "makeup_is_stale": discovery["is_stale"],
            "makeup_cache_age_seconds": discovery["cache_age_seconds"],
        }

    except Exception as error:
        return {
            "makeup_results": [],
            "ranked_makeup_results": [],
            "makeup_error": str(error),
            "makeup_discovery_source": "none",
            "makeup_cache_status": "unavailable",
            "makeup_is_stale": False,
            "makeup_cache_age_seconds": None,
        }
