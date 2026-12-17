
"""Vendor relevance validation for AI EventPilot.

Filters articles, category listing pages, generic web results and
businesses that do not match the requested service.
"""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import urlparse


ARTICLE_TITLE_PATTERNS = [
    r"\btop\s+\d+\b",
    r"\bbest\s+.+\s+(in|near)\s+",
    r"\blist\s+of\b",
    r"\bhow\s+to\b",
    r"\bguide\s+to\b",
    r"\btips\s+for\b",
    r"\bideas\s+for\b",
    r"\btrends\s+in\b",
    r"\bthings\s+to\s+know\b",
    r"\bnear\s+me\b",
    r"\bin\s+\w+\s*[-|:]\s*best\b",
]

# Search-result titles that describe a category or collection,
# rather than one identifiable individual business.

CATEGORY_LISTING_PATTERNS = [
    # Generic numbered/category listings
    r"^\d+\s+(best|top)\s+.+\b(from|in|near)\b",
    r"\b\d+\s+results?\b",

    # Common directory and search-result titles
    r"^\s*(top|best)\s+photographers?\s+in\b",
    r"^\s*(top|best)\s+photography\s+studios?\s+in\b",
    r"\bmakeup\s+artists?\s+in\s+[a-z]",
    r"\bbridal\s+makeup\s+artists?\s+in\s+[a-z]",
    r"\|\s*(sulekha|justdial|urbanpro|wedmegood)\s*$",

    # Photography listings
    r"\bphotographers?\s+in\s+[a-z][a-z\s,-]*$",
    r"\bwedding\s+photographers?\s+in\b",
    r"\bevent\s+photographers?\s+in\b",
    r"\bphoto\s+studios?\s+in\b",
    r"\bphotography\s+providers?\s+in\b",
    r"\bevent\s+photography\s+in\b",
    r"\bphotography\s+services\s+in\b",
    r"\bphotographers?\s+near\s+me\b",
    r"\bphoto\s+studios?\s+near\s+me\b",
    r"\bcompare\s+(the\s+)?(best\s+)?photographers?\b",
    r"\bbrowse\s+(the\s+)?(best\s+)?photographers?\b",

    # Makeup listings
    r"\bmakeup\s+artists?\s+in\s+[a-z][a-z\s,-]*$",
    r"\bbridal\s+makeup\s+artists?\s+in\b",
    r"\bmakeup\s+services\s+in\b",
    r"\bmakeup\s+studios?\s+in\b",
    r"\bmakeover\s+salons?\s+in\b",
    r"\bmakeup\s+artists?\s+near\s+me\b",

    # Decoration listings
    r"\bdecorators?\s+in\s+[a-z][a-z\s,-]*$",
    r"\bevent\s+decorators?\s+in\b",
    r"\bwedding\s+decorators?\s+in\b",
    r"\bdecoration\s+services\s+in\b",
    r"\bevent\s+decoration\s+in\b",

    # Venue listings
    r"\bbanquet\s+halls?\s+in\s+[a-z][a-z\s,-]*$",
    r"\bparty\s+halls?\s+in\b",
    r"\bwedding\s+venues?\s+in\b",
    r"\bevent\s+venues?\s+in\b",
    r"\bmarriage\s+halls?\s+in\b",
    r"\bfunction\s+halls?\s+in\b",

    # Catering listings
    r"\bcaterers?\s+in\s+[a-z][a-z\s,-]*$",
    r"\bcatering\s+services\s+in\b",
    r"\bwedding\s+caterers?\s+in\b",

    # Transport listings
    r"\bcab\s+services\s+in\b",
    r"\btaxi\s+services\s+in\b",
    r"\bcar\s+rentals?\s+in\b",
    r"\btravel\s+agencies\s+in\b",
    r"\btransport\s+services\s+in\b",
]


DIRECTORY_DOMAINS = {
    "justdial.com",
    "sulekha.com",
    "weddingwire.in",
    "wedmegood.com",
    "threebestrated.in",
    "indiamart.com",
    "tradeindia.com",
    "wedding.net",
    "cliqora.com",
    "bookmyshoot.com",
    "stylogram.app",
    "serviceonwheel.com",
    "weddingbazaar.com",
    "vendoradda.com",
    "ratemymua.com",
    "instagram.com",
    "theweddingcompany.com",
    "indianphotographerdatabase.in",
    "weddinglovers.in",
    "karloshaadi.com",
}


GENERIC_PAGE_TERMS = {
    "home",
    "homepage",
    "about us",
    "contact us",
    "services",
    "blog",
    "news",
    "directory",
    "search results",
}


CATERING_NAME_PATTERN = re.compile(
    r"\b(caterer|caterers|catering)\b",
    re.IGNORECASE,
)

CATERING_SERVICE_PATTERN = re.compile(
    r"\b("
    r"event catering|wedding catering|outdoor catering|"
    r"corporate catering|bulk catering|catering services|"
    r"food catering|catering provider|catering packages"
    r")\b",
    re.IGNORECASE,
)


def _get_vendor_name(vendor: dict[str, Any]) -> str:
    contact = vendor.get("contact_profile") or {}

    return str(
        vendor.get("name")
        or vendor.get("business_name")
        or vendor.get("vendor_name")
        or vendor.get("title")
        or contact.get("name")
        or ""
    ).strip()


def _get_vendor_url(vendor: dict[str, Any]) -> str:
    contact = vendor.get("contact_profile") or {}
    website = contact.get("website")

    if isinstance(website, dict):
        website = website.get("value")

    return str(
        vendor.get("website")
        or vendor.get("source_url")
        or vendor.get("url")
        or website
        or ""
    ).strip()


def _is_article_title(name: str) -> bool:
    normalized = name.casefold()

    return any(
        re.search(pattern, normalized)
        for pattern in ARTICLE_TITLE_PATTERNS
    )


def _is_category_listing(name: str) -> bool:
    normalized = re.sub(r"\s+", " ", name.casefold()).strip()

    return any(
        re.search(pattern, normalized)
        for pattern in CATEGORY_LISTING_PATTERNS
    )


def _is_generic_page(name: str) -> bool:
    return name.casefold().strip() in GENERIC_PAGE_TERMS


def _is_directory_url(url: str) -> bool:
    if not url:
        return False

    try:
        hostname = urlparse(url).hostname or ""
        hostname = hostname.casefold().removeprefix("www.")

        return any(
            hostname == domain or hostname.endswith("." + domain)
            for domain in DIRECTORY_DOMAINS
        )
    except ValueError:
        return False


def _is_directory_category_url(url: str) -> bool:
    """Detect directory category pages without rejecting individual profiles."""

    if not url:
        return False

    try:
        parsed = urlparse(url)
        hostname = (parsed.hostname or "").casefold().removeprefix("www.")
        path = parsed.path.casefold().rstrip("/")

        # Wedding.net city-level category pages.
        if hostname == "wedding.net" or hostname.endswith(".wedding.net"):
            if path in {
                "/photographers",
                "/stylists",
                "/makeup-artists",
            }:
                return True

        # Justdial category/search pages.
        if hostname.endswith("justdial.com"):
            if "nct-" in path or "search" in path:
                return True

        # Instagram search/category pages, not individual profiles.
        if hostname == "instagram.com":
            if (
                path.startswith("/popular")
                or path.startswith("/explore")
                or path.startswith("/tags")
            ):
                return True

        # VendorAdda category pages.
        if hostname.endswith("vendoradda.com"):
            if re.search(r"/[a-z-]+/makeup-artists$", path):
                return True

        # RateMyMUA city/category pages.
        if hostname.endswith("ratemymua.com"):
            if re.search(r"/makeup-artists/[a-z-]+$", path):
                return True

        # The Wedding Company city-level photographer listings.
        if hostname.endswith("theweddingcompany.com"):
            if re.search(r"/wedding-photographers/[^/]+$", path):
                return True

        # Indian Photographer Database city-level listings.
        if hostname.endswith("indianphotographerdatabase.in"):
            if re.search(
                r"/maharashtraweddingphotographers/[^/]+$",
                path,
            ):
                return True

        # Wedding Lovers category/search homepage.
        if hostname.endswith("weddinglovers.in"):
            if path in {"", "/"}:
                return True

        # Karloshaadi makeup category pages.
        if hostname.endswith("karloshaadi.com"):
            if re.search(r"/best-makeup-artists-in-[^/]+$", path):
                return True

        return False

    except ValueError:
        return False


def _has_identifiable_brand_segment(name: str) -> bool:
    """Detect a business name embedded in an SEO-style search title."""

    parts = re.split(
        r"\s*(?:\||–|—)\s*|\s+-\s+|\s+:\s+",
        name,
    )

    if len(parts) < 2:
        return False

    for part in parts:
        part = part.strip()

        if len(part) < 3:
            continue

        if _is_generic_page(part):
            continue

        if _is_article_title(part):
            continue

        if _is_category_listing(part):
            continue

        return True

    return False


def _has_catering_evidence(vendor: dict[str, Any]) -> bool:
    """Check for actual catering-specific evidence.

    A generic restaurant listing is not enough to establish
    that the business provides event catering.
    """

    name = _get_vendor_name(vendor)

    if CATERING_NAME_PATTERN.search(name):
        return True

    evidence_fields = [
        vendor.get("services"),
        vendor.get("service_type"),
        vendor.get("service_description"),
        vendor.get("description"),
        vendor.get("catering_services"),
        vendor.get("catering_description"),
        vendor.get("tags"),
    ]

    contact = vendor.get("contact_profile") or {}
    evidence_fields.append(contact.get("description"))

    for value in evidence_fields:
        if isinstance(value, list):
            text = " ".join(str(item) for item in value)
        elif isinstance(value, str):
            text = value
        else:
            continue

        if CATERING_SERVICE_PATTERN.search(text):
            return True

    return False


def validate_vendor(
    vendor: dict[str, Any],
    service: str | None = None,
) -> tuple[bool, str]:
    """Return whether a result is a usable individual vendor lead."""

    if not isinstance(vendor, dict):
        return False, "invalid_vendor_record"

    name = _get_vendor_name(vendor)
    url = _get_vendor_url(vendor)

    if not name:
        return False, "missing_business_name"

    if _is_generic_page(name):
        return False, "generic_web_page"

    is_directory = _is_directory_url(url)

    if _is_directory_category_url(url):
        return False, "directory_category_url"

    # Independent websites may use SEO-style titles,
    # provided the title also identifies a business.
    branded_independent_result = (
        not is_directory
        and _has_identifiable_brand_segment(name)
    )

    if not branded_independent_result:
        if _is_article_title(name):
            return False, "article_or_blog_title"

        if _is_category_listing(name):
            return False, "category_listing_page"

    provider_type = str(
        vendor.get("provider_type") or ""
    ).casefold()

    if provider_type in {
        "article",
        "blog",
        "directory_page",
        "search_result",
        "webpage",
    }:
        return False, "non_vendor_search_result"

    source_type = str(
        vendor.get("result_type") or ""
    ).casefold()

    if source_type in {
        "article",
        "blog",
        "directory",
        "news",
    }:
        return False, "non_vendor_search_result"

    # Service-specific validation.
    if service == "catering":
        if not _has_catering_evidence(vendor):
            return False, "catering_service_not_verified"

    # Directory sources can still contain individual businesses.
    if is_directory:
        vendor["directory_source"] = True
        vendor["verification_required"] = True

    return True, "individual_vendor_lead"


def filter_relevant_vendors(
    vendors: list[dict[str, Any]] | None,
    service: str | None = None,
) -> dict[str, list[dict[str, Any]]]:
    """Separate valid vendor leads from rejected search results."""

    valid_vendors = []
    rejected_vendors = []
    seen = set()

    for vendor in vendors or []:
        if not isinstance(vendor, dict):
            continue

        is_valid, reason = validate_vendor(
            vendor,
            service=service,
        )

        if not is_valid:
            rejected_vendors.append({
                "name": _get_vendor_name(vendor),
                "rejection_reason": reason,
            })
            continue

        identity = (
            _get_vendor_name(vendor).casefold()
            or _get_vendor_url(vendor).casefold()
        )

        if identity in seen:
            continue

        seen.add(identity)
        valid_vendors.append(vendor)

    return {
        "valid_vendors": valid_vendors,
        "rejected_vendors": rejected_vendors,
    }
