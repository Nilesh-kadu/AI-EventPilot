
"""Central vendor shortlisting for AI EventPilot."""

from __future__ import annotations

import re
from copy import deepcopy
from typing import Any


MAX_BUDGET_QUALIFIED = 5
DEFAULT_CATERING_PRICE_PER_PLATE = 500

TOTAL_PRICE_FIELDS = (
    "estimated_cost",
    "total_price",
    "package_price",
    "event_package_price",
    "starting_price",
    "estimated_price",
    "price",
    "cost",
)


def positive_number(value: Any) -> float | None:
    """Convert a usable price or quantity into a positive number."""

    if isinstance(value, bool) or value is None:
        return None

    if isinstance(value, (int, float)):
        return float(value) if value > 0 else None

    if isinstance(value, str):
        cleaned = value.replace(",", "").replace("₹", "").strip()
        match = re.search(r"(?<!\d)(\d+(?:\.\d+)?)", cleaned)

        if match:
            amount = float(match.group(1))
            return amount if amount > 0 else None

    return None


def calculate_vendor_cost(
    vendor: dict[str, Any],
    service: str,
    event: dict[str, Any],
) -> float | None:

    if service == "catering":
        total = positive_number(vendor.get("total_price"))

        if total is not None:
            return total

        per_plate = positive_number(vendor.get("price_per_plate"))
        guests = positive_number(event.get("guest_count"))

        if guests is None:
            return None

        # Use an assumed rate when the vendor has no published price.
        if per_plate is None:
            per_plate = DEFAULT_CATERING_PRICE_PER_PLATE

        return per_plate * guests

    if service == "makeup":
        total = positive_number(
            vendor.get("total_price") or vendor.get("package_price")
        )

        if total is not None:
            return total

        per_person = positive_number(vendor.get("price_per_person"))
        people = positive_number(
            event.get("makeup_people_count")
            or event.get("people_needing_makeup")
        )

        if per_person is not None and people is not None:
            return per_person * people

        return None

    if service == "transport":
        total = positive_number(
            vendor.get("total_price") or vendor.get("package_price")
        )

        if total is not None:
            return total

        per_vehicle = positive_number(
            vendor.get("price_per_vehicle")
            or vendor.get("price_per_trip")
        )
        vehicles = positive_number(
            event.get("transport_vehicle_count")
            or event.get("vehicle_count")
        )

        if per_vehicle is not None and vehicles is not None:
            return per_vehicle * vehicles

        return None

    # Venue, decoration and photography.
    for field in TOTAL_PRICE_FIELDS:
        amount = positive_number(vendor.get(field))

        if amount is not None:
            return amount

    return None


def get_vendor_identity(vendor: dict[str, Any]) -> str:
    name = (
        vendor.get("name")
        or vendor.get("business_name")
        or vendor.get("vendor_name")
        or vendor.get("title")
        or ""
    )

    website = vendor.get("website") or vendor.get("source_url") or ""

    return str(name or website).strip().casefold()


def shortlist_vendors(
    service: str,
    vendors: list[dict[str, Any]] | None,
    event_request: dict[str, Any],
    max_qualified: int = MAX_BUDGET_QUALIFIED,
) -> dict[str, list[dict[str, Any]]]:

    category_budgets = event_request.get("category_budgets") or {}
    category_budget = positive_number(category_budgets.get(service))

    qualified_vendors = []
    unpriced_vendors = []
    seen_vendors = set()

    for original_vendor in vendors or []:

        if not isinstance(original_vendor, dict):
            continue

        vendor = deepcopy(original_vendor)
        identity = get_vendor_identity(vendor)

        if identity and identity in seen_vendors:
            continue

        if identity:
            seen_vendors.add(identity)

        # Detect whether catering needs the assumed price.
        assumed_catering_price = (
            service == "catering"
            and positive_number(vendor.get("total_price")) is None
            and positive_number(vendor.get("price_per_plate")) is None
            and positive_number(event_request.get("guest_count")) is not None
        )

        estimated_cost = calculate_vendor_cost(
            vendor=vendor,
            service=service,
            event=event_request,
        )

        # Unknown price: show separately.
        if estimated_cost is None or category_budget is None:
            vendor.update({
                "budget_status": "price_unavailable",
                "estimated_event_cost": None,
                "category_budget": category_budget,
                "price_display_label": "Price not available",
            })

            unpriced_vendors.append(vendor)
            continue

        # Exclude vendors exceeding category budget.
        if estimated_cost > category_budget:
            continue

        vendor.update({
            "budget_status": "within_budget_estimate",
            "estimated_event_cost": round(estimated_cost, 2),
            "category_budget": category_budget,
            "budget_remaining": round(
                category_budget - estimated_cost, 2
            ),
        })

        if assumed_catering_price:
            vendor.update({
                "price_display_label": "Assumed estimate",
                "price_verification": "assumed_estimate",
                "pricing_basis": "assumed_rate",
                "assumed_price_per_plate": DEFAULT_CATERING_PRICE_PER_PLATE,
            })
        else:
            vendor.update({
                "price_display_label": "Estimated price",
                "price_verification": vendor.get(
                    "price_verification", "unverified"
                ),
            })

        qualified_vendors.append(vendor)

    return {
        "budget_qualified": qualified_vendors[:max_qualified],
        "price_unavailable": unpriced_vendors,
    }
