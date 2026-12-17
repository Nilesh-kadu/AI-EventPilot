
from services.location_service import get_location_coordinates
from services.decoration_search import search_decorators
from services.decoration_filter import rank_decorators
from services.vendor_contact_enrichment import enrich_vendor_contact
from services.service_discovery_fallback import discover_with_fallback


def decoration_discovery_agent(event_request: dict) -> dict:
    """Discover, rank and enrich decoration business leads."""

    location = event_request.get("location")
    radius_km = event_request.get("radius_km", 60)

    if not location:
        return {
            "decoration_results": [],
            "ranked_decoration_results": [],
            "decoration_error": "Event location is missing.",
            "decoration_discovery_source": "none",
            "decoration_cache_status": "not_available",
            "decoration_is_stale": False,
            "decoration_cache_age_seconds": None,
        }

    try:
        # Step 1: Resolve location
        coordinates = get_location_coordinates(location)

        # Step 2: Discover using OSM with web-search fallback
        discovery = discover_with_fallback(
            service="decoration",
            location=location,
            osm_search=search_decorators,
            coordinates=coordinates,
            radius_km=radius_km,
        )

        candidates = discovery["results"]

        # Step 3: Rank decoration leads
        ranked_candidates = rank_decorators(
            candidates,
            event_request,
        )

        # Step 4: Add location and discovery metadata
        for index, vendor in enumerate(ranked_candidates):

            vendor.setdefault(
                "location",
                coordinates.get("display_name", location),
            )

            vendor["discovery_source"] = discovery["discovery_source"]

            # Web-search leads must not be presented as verified vendors
            if vendor.get("discovery_type") == "web_lead":
                vendor["verification_status"] = "unverified"
                vendor["location_status"] = "location_unverified"
                vendor["contact_profile"] = {
                    "name": vendor.get("name"),
                    "web_search_status": "not_attempted",
                }

            # Enrich only the top five OSM vendors
            elif index < 5:
                vendor["contact_profile"] = enrich_vendor_contact(
                    vendor
                )

            else:
                vendor["contact_profile"] = {
                    "name": vendor.get("name"),
                    "web_search_status": "not_attempted_limit",
                }

        # Step 5: Return category-specific results and metadata
        return {
            "decoration_results": candidates,
            "ranked_decoration_results": ranked_candidates,
            "decoration_error": discovery.get("error"),
            "resolved_location": coordinates.get(
                "display_name", location
            ),
            "decoration_discovery_source": discovery["discovery_source"],
            "decoration_cache_status": discovery["cache_status"],
            "decoration_is_stale": discovery["is_stale"],
            "decoration_cache_age_seconds": discovery["cache_age_seconds"],
        }

    except Exception as error:
        return {
            "decoration_results": [],
            "ranked_decoration_results": [],
            "decoration_error": str(error),
            "decoration_discovery_source": "none",
            "decoration_cache_status": "unavailable",
            "decoration_is_stale": False,
            "decoration_cache_age_seconds": None,
        }
