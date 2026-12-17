
def rank_decorators(
    candidates: list[dict],
    event_request: dict
) -> list[dict]:
    """Rank decoration-related business leads safely."""

    radius_km = event_request.get("radius_km", 60)
    ranked = []

    for vendor in candidates:

        distance = vendor.get("distance_km")

        # Web leads have unknown distance.
        # Apply radius filtering only when distance is available.
        if distance is not None:
            try:
                distance = float(distance)
            except (TypeError, ValueError):
                distance = None

        if distance is not None and distance > radius_km:
            continue

        score = 0
        reasons = []

        category = vendor.get("category", "")

        if category == "party_shop":
            score += 35
            reasons.append("Party supplies business")

        elif category == "interior_decorator":
            score += 40
            reasons.append("Interior decoration business")

        elif category == "florist":
            score += 15
            reasons.append("Florist - event decoration unverified")

        # Award distance points only when distance is known.
        if distance is not None:

            if distance <= 5:
                score += 20
                reasons.append("Within 5 km")

            elif distance <= 15:
                score += 15
                reasons.append("Within 15 km")

            else:
                score += 5
                reasons.append("Within requested radius")

        else:
            reasons.append("Distance not verified")

        if vendor.get("phone"):
            score += 5
            reasons.append("Phone listed")

        if vendor.get("website"):
            score += 5
            reasons.append("Website listed")

        ranked_vendor = vendor.copy()

        ranked_vendor.update({
            "distance_km": distance,
            "relevance_score": score,
            "relevance_reasons": reasons,
            "suitability_status": (
                "Potential decoration lead - verification required"
            ),
            "verification_needed": [
                "Does the business provide event decoration?",
                "Wedding or engagement decoration experience",
                "Decoration packages and pricing",
                "Availability on event date",
                "Ability to handle requested guest count",
                "Setup, delivery and dismantling arrangements"
            ]
        })

        ranked.append(ranked_vendor)

    return sorted(
        ranked,
        key=lambda item: item["relevance_score"],
        reverse=True
    )[:25]
