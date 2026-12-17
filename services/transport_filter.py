
def rank_transport_providers(
    candidates: list[dict],
    event_request: dict
) -> list[dict]:
    """Rank transport-related business leads."""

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

        if category == "car_rental":
            score += 40
            reasons.append("Car rental provider")

        elif category == "taxi":
            score += 30
            reasons.append("Taxi service")

        elif category == "bus_rental":
            score += 40
            reasons.append("Bus rental provider")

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
                "Potential transport lead - verification required"
            ),
            "verification_needed": [
                "Vehicle types and seating capacity",
                "Bus and tempo traveller availability",
                "Event-date availability",
                "Per-day or per-kilometre pricing",
                "Driver and fuel charges",
                "Pickup and drop arrangements"
            ]
        })

        ranked.append(item)

    return sorted(
        ranked,
        key=lambda x: x["relevance_score"],
        reverse=True
    )[:25]
