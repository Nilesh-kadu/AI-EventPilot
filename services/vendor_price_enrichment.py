
"""Vendor price enrichment for AI EventPilot.

Discovers publicly available vendor pricing and preserves
source evidence. Public search prices are never treated as
verified quotations.
"""

from __future__ import annotations

import re
from typing import Any

from services.vendor_web_search import search_vendor_web


CURRENCY = r"(?:₹|Rs\.?|INR)?\s*"
AMOUNT = r"(\d[\d,]*(?:\.\d{1,2})?)"

PER_PLATE_PATTERNS = [
    rf"{CURRENCY}{AMOUNT}\s*(?:per\s*plate|/\s*plate|per\s*person|/\s*person)",
    rf"(?:per\s*plate|/\s*plate|per\s*person|/\s*person)\s*{CURRENCY}{AMOUNT}",
]

PACKAGE_PATTERNS = [
    rf"(?:event\s+)?package\s+price\s*(?:is|of|:)?\s*{CURRENCY}{AMOUNT}",
    rf"{CURRENCY}{AMOUNT}\s*(?:for\s+the\s+package|package\s+price|event\s+package)",
    rf"(?:total\s+package|event\s+package)\s*(?:price)?\s*(?:is|of|:)?\s*{CURRENCY}{AMOUNT}",
]


def _parse_amount(value: str) -> float | None:
    """Convert a price string into a positive numeric amount."""

    try:
        amount = float(value.replace(",", ""))

        if amount <= 0:
            return None

        return amount

    except (ValueError, TypeError):
        return None


def extract_catering_price(text: str) -> dict:
    """Extract per-plate or event package pricing from text."""

    result = {
        "price_per_plate": None,
        "total_price": None,
    }

    if not isinstance(text, str) or not text.strip():
        return result

    # Per-plate pricing
    for pattern in PER_PLATE_PATTERNS:
        match = re.search(pattern, text, re.IGNORECASE)

        if match:
            value = _parse_amount(match.group(1))

            if value is not None:
                result["price_per_plate"] = value
                return result

    # Event package pricing
    for pattern in PACKAGE_PATTERNS:
        match = re.search(pattern, text, re.IGNORECASE)

        if match:
            value = _parse_amount(match.group(1))

            if value is not None:
                result["total_price"] = value
                return result

    return result


def _normalize_text(value: str) -> str:
    """Normalize text for vendor-name comparison."""

    return re.sub(
        r"[^a-z0-9]+",
        " ",
        value.casefold()
    ).strip()


def _vendor_is_mentioned(
    vendor_name: str,
    title: str,
    snippet: str,
) -> bool:
    """Check whether the search result mentions the requested vendor."""

    normalized_vendor = _normalize_text(vendor_name)
    normalized_result = _normalize_text(f"{title} {snippet}")

    if not normalized_vendor or not normalized_result:
        return False

    return (
        f" {normalized_vendor} " in f" {normalized_result} "
    )


def enrich_catering_price(vendor: dict[str, Any]) -> dict:
    """Search public web evidence for a specific caterer's pricing."""

    vendor_name = (
        vendor.get("name")
        or vendor.get("business_name")
        or vendor.get("vendor_name")
    )

    location = (
        vendor.get("address")
        or vendor.get("location")
        or vendor.get("location_search")
    )

    result = {
        "price_per_plate": None,
        "total_price": None,
        "price_status": "unavailable",
        "price_verification": "not_verified",
        "price_source": None,
        "price_source_url": None,
        "price_evidence": None,
    }

    if not vendor_name or not location:
        return result

    try:
        search_results = search_vendor_web(
            vendor_name=vendor_name,
            location=location,
            max_results=5,
            purpose="price",
        )

        for item in search_results:
            title = item.get("title", "")
            snippet = item.get("snippet", "")
            url = item.get("url") or item.get("search_result_url")

            # Avoid accepting prices from unrelated businesses.
            if not _vendor_is_mentioned(
                vendor_name,
                title,
                snippet,
            ):
                continue

            # Inspect both title and snippet for pricing evidence.
            evidence_text = f"{title}. {snippet}"

            extracted = extract_catering_price(evidence_text)

            if (
                extracted["price_per_plate"] is not None
                or extracted["total_price"] is not None
            ):
                result.update(extracted)

                result.update({
                    "price_status": "price_found",
                    "price_verification": "unverified",
                    "price_source": item.get(
                        "source",
                        "Public web search",
                    ),
                    "price_source_url": url,
                    "price_evidence": snippet,
                })

                return result

    except Exception as exc:
        result["price_search_error"] = str(exc)

    return result
