
import re

from services.vendor_web_search import search_vendor_web


def _contact_field(value=None, source=None, evidence=None,
                   source_url=None, status="not_found"):
    return {
        "value": value,
        "source": source,
        "status": status,
        "evidence": evidence,
        "source_url": source_url
    }


def _matches_vendor(result: dict, vendor_name: str) -> bool:
    """Basic identity check to reduce unrelated search matches."""

    title = result.get("title", "").casefold()
    snippet = result.get("snippet", "").casefold()
    name = vendor_name.casefold().strip()

    return name in title or name in snippet


def enrich_vendor_contact(vendor: dict) -> dict:
    """Enrich vendor contact details using OSM and public web search."""

    tags = vendor.get("tags", {})

    osm_values = {
        "phone": (
            vendor.get("phone")
            or tags.get("contact:phone")
            or tags.get("phone")
        ),
        "email": (
            vendor.get("email")
            or tags.get("contact:email")
            or tags.get("email")
        ),
        "website": (
            vendor.get("website")
            or tags.get("contact:website")
            or tags.get("website")
        ),
        "address": vendor.get("address") or tags.get("addr:full")
    }

    email_pattern = r"[^@\s]+@[^@\s]+\.[^@\s]+"

    if osm_values["email"] and not re.fullmatch(
        email_pattern, osm_values["email"].strip()
    ):
        osm_values["email"] = None

    profile = {}

    for field, value in osm_values.items():
        profile[field] = _contact_field(
            value=value,
            source="OpenStreetMap" if value else None,
            status="found" if value else "not_found"
        )

    vendor_name = vendor.get("name")
    location = vendor.get("address") or vendor.get("location")

    if not vendor_name or not location:
        profile["web_search_status"] = "skipped_missing_vendor_or_location"
        return {
            "name": vendor_name,
            **profile
        }

    # Search only when at least one contact field is missing.
    missing_contact = any(
        not profile[field]["value"]
        for field in ("phone", "email", "website")
    )

    if missing_contact:
        try:
            results = search_vendor_web(
                vendor_name=vendor_name,
                location=location,
                max_results=5
            )

            matched_results = [
                result for result in results
                if _matches_vendor(result, vendor_name)
            ]

            for result in matched_results:
                for item in result.get("contact_evidence", []):
                    field = item.get("field", "").rstrip("s")
                    if field not in ("phone", "email", "website"):
                        continue

                    if not profile[field]["value"]:
                        profile[field] = _contact_field(
                            value=item["value"],
                            source=item.get("source"),
                            evidence=item.get("evidence"),
                            source_url=item.get("source_url"),
                            status="unverified"
                        )

            profile["web_search_status"] = (
                "results_found" if matched_results else "no_matching_results"
            )

        except Exception:
            profile["web_search_status"] = "search_failed"
    else:
        profile["web_search_status"] = "not_needed"

    return {
        "name": vendor_name,
        **profile
    }
