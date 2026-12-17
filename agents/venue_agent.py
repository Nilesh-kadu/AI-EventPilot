
from services.location_service import get_location_coordinates
from services.venue_search import search_venues
from services.venue_filter import rank_venues
from services.vendor_contact_enrichment import enrich_vendor_contact


def venue_discovery_agent(event_request: dict) -> dict:
    """Discover, rank and enrich nearby venue candidates."""

    location = event_request.get("location")
    radius_km = event_request.get("radius_km", 60)

    if not location:
        return {
            "venue_results": [],
            "ranked_venue_results": [],
            "venue_error": "Event location is missing.",
            "cache_status": "not_available",
            "is_stale": False
        }

    try:
        # Step 1: Resolve location into coordinates
        coordinates = get_location_coordinates(location)

        # Step 2: Discover venue candidates
        venues = search_venues(
            latitude=coordinates["latitude"],
            longitude=coordinates["longitude"],
            radius_km=radius_km
        )

        # Step 3: Capture cache metadata
        cache_status = (
            venues[0].get("cache_status", "unknown")
            if venues else "no_results"
        )

        is_stale = (
            venues[0].get("is_stale", False)
            if venues else False
        )

        cache_age_seconds = (
            venues[0].get("cache_age_seconds")
            if venues else None
        )

        # Step 4: Rank venues
        ranked_venues = rank_venues(
            venues,
            event_request
        )

        # Step 5: Propagate metadata to ranked results
        for venue in ranked_venues:
            venue["location"] = coordinates["display_name"]

            venue["cache_status"] = cache_status
            venue["is_stale"] = is_stale
            venue["cache_age_seconds"] = cache_age_seconds

        # Step 6: Enrich contact details for top 5 only
        for index, venue in enumerate(ranked_venues):

            if index < 5:
                venue["contact_profile"] = enrich_vendor_contact(
                    venue
                )

            else:
                venue["contact_profile"] = {
                    "name": venue.get("name"),
                    "web_search_status": "not_attempted_limit"
                }

        # Step 7: Return complete results
        return {
            "venue_results": venues,
            "ranked_venue_results": ranked_venues,
            "venue_error": None,
            "resolved_location": coordinates["display_name"],
            "cache_status": cache_status,
            "is_stale": is_stale,
            "cache_age_seconds": cache_age_seconds
        }

    except (ValueError, RuntimeError) as error:
        return {
            "venue_results": [],
            "ranked_venue_results": [],
            "venue_error": str(error),
            "cache_status": "unavailable",
            "is_stale": False
        }
