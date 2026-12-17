
from services.location_service import get_location_coordinates
from services.photography_search import search_photographers
from services.photography_filter import rank_photographers
from services.service_discovery_fallback import discover_with_fallback


def photography_discovery_agent(event_request: dict) -> dict:
    location = event_request.get("location")
    radius_km = event_request.get("radius_km", 60)

    if not location:
        return {
            "photography_results": [],
            "ranked_photography_results": [],
            "photography_error": "Location is required.",
        }

    try:
        coordinates = get_location_coordinates(location)

        discovery = discover_with_fallback(
            service="photography",
            location=location,
            osm_search=search_photographers,
            coordinates=coordinates,
            radius_km=radius_km,
        )

        candidates = discovery["results"]
        ranked_candidates = rank_photographers(
            candidates,
            event_request,
        )

        for vendor in ranked_candidates:
            vendor.setdefault("location", coordinates.get("display_name", location))
            vendor["discovery_source"] = discovery["discovery_source"]

            if vendor.get("discovery_type") == "web_lead":
                vendor["verification_status"] = "unverified"
                vendor["location_status"] = "location_unverified"
                vendor["contact_profile"] = {
                    "name": vendor.get("name"),
                    "web_search_status": "not_attempted",
                }

        return {
            "photography_results": candidates,
            "ranked_photography_results": ranked_candidates,
            "photography_error": discovery.get("error"),
            "resolved_location": coordinates.get("display_name", location),
            "photography_discovery_source": discovery["discovery_source"],
            "photography_cache_status": discovery["cache_status"],
            "photography_is_stale": discovery["is_stale"],
            "photography_cache_age_seconds": discovery["cache_age_seconds"],
        }

    except Exception as error:
        return {
            "photography_results": [],
            "ranked_photography_results": [],
            "photography_error": str(error),
            "photography_discovery_source": "none",
            "photography_cache_status": "unavailable",
            "photography_is_stale": False,
            "photography_cache_age_seconds": None,
        }
