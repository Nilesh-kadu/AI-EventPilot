
from services.location_service import get_location_coordinates
from services.catering_search import search_caterers
from services.catering_filter import rank_caterers
from services.vendor_contact_enrichment import enrich_vendor_contact
from services.vendor_price_enrichment import enrich_catering_price


def catering_discovery_agent(event_request: dict) -> dict:
    """Discover, rank and enrich nearby catering businesses."""

    location = event_request.get("location")
    radius_km = event_request.get("radius_km", 60)

    if not location:
        return {
            "catering_results": [],
            "ranked_catering_results": [],
            "catering_error": "Event location is missing.",
            "cache_status": "not_available",
            "is_stale": False,
        }

    try:
        # Step 1: Resolve location
        coordinates = get_location_coordinates(location)

        # Step 2: Discover catering businesses
        candidates = search_caterers(
            latitude=coordinates["latitude"],
            longitude=coordinates["longitude"],
            radius_km=radius_km,
        )

        # Step 3: Capture cache metadata
        cache_status = (
            candidates[0].get("cache_status", "unknown")
            if candidates else "no_results"
        )

        is_stale = (
            candidates[0].get("is_stale", False)
            if candidates else False
        )

        cache_age_seconds = (
            candidates[0].get("cache_age_seconds")
            if candidates else None
        )

        # Step 4: Initial ranking
        ranked_candidates = rank_caterers(
            candidates,
            event_request,
        )

        # Step 5: Propagate metadata
        for vendor in ranked_candidates:
            vendor["location"] = (
                vendor.get("address")
                or coordinates["display_name"]
            )
            vendor["cache_status"] = cache_status
            vendor["is_stale"] = is_stale
            vendor["cache_age_seconds"] = cache_age_seconds

        # Step 6: Enrich prices for the initial top 5 vendors
        for vendor in ranked_candidates[:5]:
            price_profile = enrich_catering_price(vendor)
            vendor.update(price_profile)

        # Step 7: Rerank using newly discovered price information
        ranked_candidates = rank_caterers(
            ranked_candidates,
            event_request,
        )

        # Step 8: Restore metadata after reranking
        for vendor in ranked_candidates:
            vendor["location"] = (
                vendor.get("address")
                or coordinates["display_name"]
            )
            vendor["cache_status"] = cache_status
            vendor["is_stale"] = is_stale
            vendor["cache_age_seconds"] = cache_age_seconds

        # Step 9: Enrich contact details for final top 5 vendors
        for index, vendor in enumerate(ranked_candidates):

            if index < 5:
                vendor["contact_profile"] = enrich_vendor_contact(
                    vendor
                )
            else:
                vendor["contact_profile"] = {
                    "name": vendor.get("name"),
                    "web_search_status": "not_attempted_limit",
                }

        # Step 10: Return results
        return {
            "catering_results": candidates,
            "ranked_catering_results": ranked_candidates,
            "catering_error": None,
            "resolved_location": coordinates["display_name"],
            "cache_status": cache_status,
            "is_stale": is_stale,
            "cache_age_seconds": cache_age_seconds,
        }

    except (ValueError, RuntimeError) as error:
        return {
            "catering_results": [],
            "ranked_catering_results": [],
            "catering_error": str(error),
            "cache_status": "unavailable",
            "is_stale": False,
        }
