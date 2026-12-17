
def rank_makeup_artists(
    candidates: list[dict],
    event_request: dict
) -> list[dict]:
    """Rank makeup-related business leads."""

    radius_km = event_request.get("radius_km", 60)
    ranked = []

    for vendor in candidates:
        distance = vendor.get("distance_km")

        # Respect the user's selected search radius
        if distance is not None and distance > radius_km:
            continue

        score = 0
        reasons = []
        category = vendor.get("category", "")

        if category == "makeup_artist":
            score += 40
            reasons.append("Makeup artist listing")

        elif category == "beauty_salon":
            score += 25
            reasons.append(
                "Beauty salon - bridal service unverified"
            )

        elif category == "beautician":
            score += 20
            reasons.append("Beautician listing")

        # Distance relevance based on selected radius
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
                "Potential makeup lead - verification required"
            ),
            "verification_needed": [
                "Bridal makeup services",
                "Portfolio and previous work",
                "Makeup products and techniques",
                "Bridal and guest packages",
                "Availability on event date",
                "Travel and home service availability"
            ]
        })

        ranked.append(item)

    return sorted(
        ranked,
        key=lambda x: x["relevance_score"],
        reverse=True
    )[:25]
