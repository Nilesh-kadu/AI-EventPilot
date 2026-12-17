
import re
import time
from copy import deepcopy

from ddgs import DDGS


# Search configuration
SEARCH_TIMEOUT_SECONDS = 8
CACHE_TTL_SECONDS = 24 * 60 * 60
MAX_CACHE_ENTRIES = 256

# In-memory search cache
_SEARCH_CACHE = {}


def extract_contacts(text: str) -> dict:
    """Extract publicly listed contact details from search-result text."""

    emails = list(dict.fromkeys(re.findall(
        r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}",
        text
    )))

    phone_pattern = r"(?<!\d)(?:\+91[\s-]?)?[6-9]\d{9}(?!\d)"
    phones = list(dict.fromkeys(re.findall(phone_pattern, text)))

    website_pattern = (
        r"(?i)\b(?:https?://)?(?:www\.)?"
        r"[a-z0-9-]+\.[a-z]{2,}(?:/[^\s]*)?"
    )

    websites = list(dict.fromkeys(re.findall(
        website_pattern, text
    )))

    # Exclude email domains from website candidates
    email_domains = {
        email.split("@")[1].lower()
        for email in emails
    }

    websites = [
        website for website in websites
        if website.lower().removeprefix("www.").split("/")[0]
        not in email_domains
    ]

    return {
        "phones": phones,
        "emails": emails,
        "websites": websites
    }


def _search_vendor_web_uncached(
    vendor_name: str,
    location: str,
    max_results: int = 8,
    purpose: str = "contact",
) -> list[dict]:
    """Search public web results with bounded request time."""

    if not vendor_name or not vendor_name.strip():
        raise ValueError("Vendor name is required.")

    if not location or not location.strip():
        raise ValueError("Vendor location is required.")

    if not 1 <= max_results <= 10:
        raise ValueError("max_results must be between 1 and 10.")

    if purpose not in {"contact", "price"}:
        raise ValueError("purpose must be 'contact' or 'price'.")

    # Build a query based on the search purpose.
    if purpose == "price":
        query = (
            f'"{vendor_name}" {location} '
            f'catering price per plate package cost rates'
        )
    else:
        query = (
            f'"{vendor_name}" {location} '
            f'official website contact phone email'
        )

    try:
        print(f"Searching public web for: {vendor_name} ({purpose})")

        with DDGS(timeout=SEARCH_TIMEOUT_SECONDS) as ddgs:
            results = list(
                ddgs.text(
                    query,
                    region="in-en",
                    max_results=max_results,
                    backend="yahoo",

                )
            )

        vendor_results = []

        for result in results:
            title = result.get("title", "")
            url = result.get("href", "")
            snippet = result.get("body", "")

            if not url:
                continue

            # Only absolute URLs are treated as direct source URLs.
            direct_url = (
                url
                if url.startswith(("https://", "http://"))
                else None
            )

            contacts = extract_contacts(snippet)

            contact_evidence = []

            for field in ("phones", "emails", "websites"):
                for value in contacts[field]:
                    contact_evidence.append({
                        "field": field,
                        "value": value,
                        "source": title,
                        "source_url": direct_url,
                        "evidence": snippet,
                        "verification_status": "unverified"
                    })

            vendor_results.append({
                "vendor_name": vendor_name,
                "title": title,
                "url": direct_url,
                "search_result_url": url,
                "snippet": snippet,
                "phones": contacts["phones"],
                "emails": contacts["emails"],
                "websites": contacts["websites"],
                "contact_evidence": contact_evidence,
                "source": "DuckDuckGo Search",
                "verification_status": "unverified"
            })

        print(
            f"Web search completed for {vendor_name}: "
            f"{len(vendor_results)} results"
        )

        return vendor_results

    except Exception as error:
        print(
            f"Web search unavailable for {vendor_name}: {error}"
        )
        return []


def search_vendor_web(
    vendor_name: str,
    location: str,
    max_results: int = 8,
    purpose: str = "contact",
) -> list[dict]:
    """Search vendor information with caching and bounded request time."""

    if not vendor_name or not vendor_name.strip():
        raise ValueError("Vendor name is required.")

    if not location or not location.strip():
        raise ValueError("Vendor location is required.")

    if not 1 <= max_results <= 10:
        raise ValueError("max_results must be between 1 and 10.")

    if purpose not in {"contact", "price"}:
        raise ValueError("purpose must be 'contact' or 'price'.")

    # Include purpose to prevent contact/price cache collisions.
    cache_key = (
        vendor_name.strip().casefold(),
        location.strip().casefold(),
        max_results,
        purpose,
    )

    current_time = time.time()

    # 1. Check cache
    cached = _SEARCH_CACHE.get(cache_key)

    if cached:
        cached_time, cached_results = cached

        if current_time - cached_time < CACHE_TTL_SECONDS:
            print(
                f"Using cached {purpose} search results: {vendor_name}"
            )
            return deepcopy(cached_results)

        del _SEARCH_CACHE[cache_key]

    # 2. Perform bounded web search
    results = _search_vendor_web_uncached(
        vendor_name=vendor_name,
        location=location,
        max_results=max_results,
        purpose=purpose,
    )

    # 3. Cache successful results only
    if results:
        if len(_SEARCH_CACHE) >= MAX_CACHE_ENTRIES:
            oldest_key = min(
                _SEARCH_CACHE,
                key=lambda key: _SEARCH_CACHE[key][0]
            )

            del _SEARCH_CACHE[oldest_key]

        _SEARCH_CACHE[cache_key] = (
            time.time(),
            deepcopy(results)
        )

    return results


def search_service_web(
    service: str,
    location: str,
    max_results: int = 10
) -> list[dict]:
    """Discover service providers using multiple web queries."""

    service_queries = {
        "decoration": [
            ("event_decorator", f"wedding decorators in {location}"),
            ("event_decorator", f"engagement decoration services in {location}"),
            ("party_decorator", f"birthday and party decorators in {location}"),
            ("event_decorator", f"event decoration and stage decoration in {location}"),
        ],

        "photography": [
            ("photographer", f"photographer {location} official website wedding portfolio"),
            ("photographer", f"event photographer {location} photography studio official website"),
            ("photographer", f"wedding photography studio {location} portfolio contact"),
            ("photographer", f"candid wedding photographer {location} business website"),
            ("photographer", f"wedding photographers in {location}"),
        ],

        "makeup": [
            ("makeup_artist", f"bridal makeup artist {location} official website portfolio"),
            ("makeup_artist", f"makeup artist {location} independent business website"),
            ("makeup_artist", f"bridal makeup studio {location} official website contact"),
            ("makeup_artist", f"professional makeup artist {location} portfolio"),
            ("makeup_artist", f"bridal makeup artists in {location}"),
        ],

        "transport": [
            ("car_rental", f"car rental services in {location}"),
            ("taxi", f"taxi services in {location}"),
            ("bus_rental", f"tempo traveller and bus rental in {location}")
        ]
    }

    if service not in service_queries:
        raise ValueError(f"Unsupported service: {service}")

    if not location or not location.strip():
        raise ValueError("Location is required.")

    if not 1 <= max_results <= 15:
        raise ValueError("max_results must be between 1 and 15.")

    cache_key = (
        f"service:{service}",
        location.strip().casefold(),
        max_results
    )

    cached = _SEARCH_CACHE.get(cache_key)

    if cached:
        cached_time, cached_results = cached

        if time.time() - cached_time < CACHE_TTL_SECONDS:
            print(f"Using cached {service} web leads.")
            return deepcopy(cached_results)

        del _SEARCH_CACHE[cache_key]

    leads = []
    seen_urls = set()
    errors = []

    # Try each query independently.
    for category, query in service_queries[service]:

        if len(leads) >= max_results:
            break

        try:
            print(f"Searching: {query}")

            with DDGS(timeout=SEARCH_TIMEOUT_SECONDS) as ddgs:
                results = list(
                    ddgs.text(
                           query,
                           region="in-en",
                           max_results=max_results,
                           backend="yahoo",
                    )
                )

            for result in results:
                title = result.get("title", "")
                url = result.get("href", "")
                snippet = result.get("body", "")

                if not title or not url or url in seen_urls:
                    continue

                seen_urls.add(url)

                contacts = extract_contacts(snippet)
                evidence = []

                for field in ("phones", "emails", "websites"):
                    for value in contacts[field]:
                        evidence.append({
                            "field": field,
                            "value": value,
                            "source": title,
                            "source_url": url,
                            "evidence": snippet,
                            "verification_status": "unverified"
                        })

                leads.append({
                    "name": title,
                    "category": category,
                    "latitude": None,
                    "longitude": None,
                    "distance_km": None,
                    "phone": contacts["phones"][0] if contacts["phones"] else None,
                    "email": contacts["emails"][0] if contacts["emails"] else None,
                    "website": contacts["websites"][0] if contacts["websites"] else url,
                    "address": None,
                    "source": "DuckDuckGo Search",
                    "source_url": url,
                    "source_evidence": snippet,
                    "contact_evidence": evidence,
                    "verification_status": "unverified",
                    "discovery_type": "web_lead",
                    "location_search": location
                })

                if len(leads) >= max_results:
                    break

        except Exception as error:
            errors.append(f"{query}: {error}")
            print(f"Query unavailable; trying next query: {error}")
            continue

    if leads:
        if len(_SEARCH_CACHE) >= MAX_CACHE_ENTRIES:
            oldest_key = min(
                _SEARCH_CACHE,
                key=lambda key: _SEARCH_CACHE[key][0]
            )
            del _SEARCH_CACHE[oldest_key]

        _SEARCH_CACHE[cache_key] = (
            time.time(),
            deepcopy(leads)
        )

    print(f"Total {service} web leads: {len(leads)}")

    if not leads and errors:
        print("All web queries failed or returned no results.")

    return leads
