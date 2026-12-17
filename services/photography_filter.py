
def rank_photographers(
    candidates: list[dict],
    event_request: dict
) -> list[dict]:
    """Rank photography-related business leads."""

    radius_km = event_request.get("radius_km", 60)
    ranked = []

    for vendor in candidates:
        distance = vendor.get("distance_km")

        # Apply user's selected radius when distance is known
        if distance is not None and distance > radius_km:
            continue

        score = 0
        reasons = []
        category = vendor.get("category", "")

        # Category relevance
        if category == "photographer":
            score += 40
            reasons.append("Photographer business")

        elif category == "photo_shop":
            score += 15
            reasons.append(
                "Photo shop - event photography unverified"
            )

        # Distance relevance based on user's selected radius
        if distance is not None:
            score += max(
                0,
                round(20 * (1 - distance / radius_km))
            )
            reasons.append(
                f"Distance: {distance} km within selected radius"
            )
        else:
            reasons.append("Distance not verified")

        # Contact availability
        if vendor.get("phone"):
            score += 5
            reasons.append("Phone listed")

        if vendor.get("website"):
            score += 5
            reasons.append("Website listed")

        item = vendor.copy()

        item.update({
            "relevance_score": score,
            "relevance_reasons": reasons,
            "suitability_status": (
                "Potential photography lead - verification required"
            ),
            "verification_needed": [
                "Wedding and event photography services",
                "Candid and traditional photography options",
                "Portfolio and previous work",
                "Packages and pricing",
                "Availability on event date",
                "Video and album services"
            ]
        })

        ranked.append(item)

    return sorted(
        ranked,
        key=lambda x: x["relevance_score"],
        reverse=True
    )[:25]
