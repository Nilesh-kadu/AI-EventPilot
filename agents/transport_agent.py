
from services.location_service import get_location_coordinates
from services.transport_search import search_transport_providers
from services.transport_filter import rank_transport_providers
from services.service_discovery_fallback import discover_with_fallback


def transport_discovery_agent(event_request: dict) -> dict:
    location = event_request.get("location")
    radius_km = event_request.get("radius_km", 60)

    if not location:
        return {
            "transport_results": [],
            "ranked_transport_results": [],
            "transport_error": "Location is required.",
        }

    try:
        coordinates = get_location_coordinates(location)

        discovery = discover_with_fallback(
            service="transport",
            location=location,
            osm_search=search_transport_providers,
            coordinates=coordinates,
            radius_km=radius_km,
        )

        candidates = discovery["results"]
        ranked_candidates = rank_transport_providers(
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
            "transport_results": candidates,
            "ranked_transport_results": ranked_candidates,
            "transport_error": discovery.get("error"),
            "resolved_location": coordinates.get("display_name", location),
            "transport_discovery_source": discovery["discovery_source"],
            "transport_cache_status": discovery["cache_status"],
            "transport_is_stale": discovery["is_stale"],
            "transport_cache_age_seconds": discovery["cache_age_seconds"],
        }

    except Exception as error:
        return {
            "transport_results": [],
            "ranked_transport_results": [],
            "transport_error": str(error),
            "transport_discovery_source": "none",
            "transport_cache_status": "unavailable",
            "transport_is_stale": False,
            "transport_cache_age_seconds": None,
        }
