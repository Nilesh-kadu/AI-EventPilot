
def rank_caterers(candidates, event_request):
    """Rank catering leads using relevance, distance and budget evidence."""

    radius_km = event_request.get("radius_km", 60)
    guest_count = event_request.get("guest_count")
    category_budgets = event_request.get("category_budgets", {})
    category_budget = category_budgets.get("catering")

    ranked = []

    for item in candidates:
        score = 0
        reasons = []

        name = (item.get("name") or "").casefold()
        provider_type = item.get("provider_type")

        # 1. Respect selected radius when distance is known.
        distance = item.get("distance_km")

        if distance is not None and distance > radius_km:
            continue

        # 2. Catering relevance.
        if provider_type == "catering_tagged":
            score += 50
            reasons.append("Explicit catering tag in OpenStreetMap")

        elif "caterer" in name or "catering" in name:
            score += 35
            reasons.append("Business name suggests catering services")

        elif provider_type == "restaurant_lead":
            score += 20
            reasons.append("Restaurant identified as a potential lead")

        elif provider_type == "food_business":
            score += 5
            reasons.append("General food business identified")

        # 3. Distance scoring.
        if distance is not None:
            distance_score = max(
                0,
                round(20 * (1 - distance / radius_km))
            )
            score += distance_score
            reasons.append(
                f"Distance: {distance} km within selected radius"
            )
        else:
            reasons.append("Distance not verified")

        # 4. Contact availability.
        if item.get("phone"):
            score += 5
            reasons.append("Phone number available")

        if item.get("website"):
            score += 5
            reasons.append("Website available")

        # 5. Budget evaluation using actual available price evidence.
        price_per_plate = item.get("price_per_plate")
        total_price = item.get("total_price")

        estimated_cost = None
        budget_status = "price_unavailable"

        if price_per_plate is not None and guest_count:
            estimated_cost = float(price_per_plate) * guest_count

        elif total_price is not None:
            estimated_cost = float(total_price)

        if estimated_cost is not None:
            if category_budget is not None:
                if estimated_cost <= category_budget:
                    budget_status = "within_budget"
                    score += 30
                    reasons.append("Published price fits category budget")
                else:
                    budget_status = "over_budget"
                    reasons.append("Published price exceeds category budget")
            else:
                budget_status = "price_available"
                reasons.append("Price available; category budget not provided")

        else:
            reasons.append("Vendor pricing not publicly available")

        result = item.copy()

        result.update({
            "relevance_score": score,
            "relevance_reasons": reasons,
            "estimated_cost": estimated_cost,
            "budget_status": budget_status,
            "category_budget": category_budget,
            "suitability_status": (
                "Potential catering lead - verification required"
            ),
            "verification_needed": [
                "Does the business provide event catering?",
                "Menu and per-plate pricing",
                "Availability on event date",
                "Ability to serve requested guest count",
                "Delivery and service arrangements",
            ],
        })

        ranked.append(result)

    # Prioritize within-budget providers, then unknown prices,
    # then over-budget providers.
    priority = {
        "within_budget": 0,
        "price_available": 1,
        "price_unavailable": 2,
        "over_budget": 3,
    }

    ranked.sort(
        key=lambda item: (
            priority[item["budget_status"]],
            -item["relevance_score"],
            item.get("distance_km") or float("inf"),
        )
    )

    return ranked[:25]
