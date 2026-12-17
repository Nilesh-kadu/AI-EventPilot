
def rank_venues(venues: list[dict], event_request: dict) -> list[dict]:
    """
    Rank venue candidates using available OpenStreetMap evidence.

    This is a preliminary relevance ranking, not a confirmation
    of capacity, price or availability.
    """

    radius_km = event_request.get("radius_km", 60)
    event_type = (event_request.get("event_type") or "").lower()

    ranked_venues = []

    venue_keywords = [
        "banquet",
        "celebration",
        "marriage",
        "mangal",
        "lawns",
        "hall",
        "sabhagruha",
        "event",
        "party"
    ]

    for venue in venues:

        distance = venue.get("distance_km", float("inf"))

        # Hard filter: respect the requested search radius.
        if distance > radius_km:
            continue

        name = (venue.get("name") or "").lower()
        category = (venue.get("category") or "").lower()

        score = 0
        reasons = []

        # Venue name relevance
        if any(keyword in name for keyword in venue_keywords):
            score += 30
            reasons.append("Name suggests an event-related venue")

        # Mapped venue category
        if category == "events_venue":
            score += 30
            reasons.append("Mapped as an events venue")

        elif category in [
            "community_centre",
            "conference_centre",
            "social_centre",
            "townhall"
        ]:
            score += 20
            reasons.append("Mapped as a community or public hall")

        # Distance relevance
        if distance <= 5:
            score += 20
            reasons.append("Within 5 km")

        elif distance <= 15:
            score += 15
            reasons.append("Within 15 km")

        else:
            score += 5
            reasons.append("Within requested search radius")

        # Contact information
        if venue.get("phone"):
            score += 5
            reasons.append("Phone number available")

        if venue.get("website"):
            score += 5
            reasons.append("Website available")



        # These facts cannot be established from our current OSM data.
        verification_needed = [
            "Guest capacity",
            "Venue pricing",
            "Date availability",
            "Event-type suitability",
            "Facilities and amenities"
        ]

        ranked_venue = {
            **venue,
            "relevance_score": score,
            "relevance_reasons": reasons,
            "suitability_status": "Potential match - verification required",
            "verification_needed": verification_needed
        }

        ranked_venues.append(ranked_venue)

    ranked_venues.sort(
        key=lambda item: (
            -item["relevance_score"],
            item["distance_km"]
        )
    )

    return ranked_venues
