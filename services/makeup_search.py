
import requests

from services.venue_search import (
    calculate_distance,
    OVERPASS_SERVERS,
    HEADERS
)

from services.osm_cache import (
    build_cache_key,
    save_cache,
    get_cache
)


def _add_cache_metadata(results, cache_status, cache_info):
    """Attach SQLite cache metadata to makeup results."""

    for item in results:
        item["cache_status"] = cache_status
        item["is_stale"] = cache_info["is_stale"]
        item["cache_age_seconds"] = round(
            cache_info["age_seconds"], 2
        )
        item["cache_fetched_at"] = cache_info["fetched_at"]

    return results


def search_makeup_artists(
    latitude: float,
    longitude: float,
    radius_km: int = 10
) -> list[dict]:
    """Discover makeup artists and beauty salons using OSM."""

    # 1. Validate inputs
    if not -90 <= latitude <= 90:
        raise ValueError("Invalid latitude.")

    if not -180 <= longitude <= 180:
        raise ValueError("Invalid longitude.")

    if not 1 <= radius_km <= 100:
        raise ValueError("Radius must be between 1 and 100 km.")

    # 2. Build SQLite cache key
    cache_key = build_cache_key(
        service="makeup",
        latitude=latitude,
        longitude=longitude,
        radius_km=radius_km
    )

    # 3. Check fresh cache
    cached = get_cache(cache_key)

    if cached is not None:
        print("Makeup search: Using fresh SQLite cache.")

        return _add_cache_metadata(
            cached["data"],
            "cached_fresh",
            cached
        )

    radius_m = radius_km * 1000

    # 4. OpenStreetMap query
    query = f"""
    [out:json][timeout:25];
    (
      nwr(around:{radius_m},{latitude},{longitude})["shop"="beauty"]["name"];
      nwr(around:{radius_m},{latitude},{longitude})["craft"="beautician"]["name"];
    );
    out center tags;
    """

    errors = []

    # 5. Try Overpass servers
    for server in OVERPASS_SERVERS:

        try:
            print(f"Trying makeup search server: {server}")

            response = requests.post(
                server,
                data={"data": query},
                headers=HEADERS,
                timeout=(10, 30)
            )

            response.raise_for_status()

            elements = response.json().get("elements", [])
            makeup_providers = []

            for element in elements:

                tags = element.get("tags", {})

                name = (
                    tags.get("name")
                    or tags.get("name:en")
                    or tags.get("name:hi")
                )

                if not name:
                    continue

                if element["type"] == "node":
                    lat = element.get("lat")
                    lon = element.get("lon")
                else:
                    center = element.get("center", {})
                    lat = center.get("lat")
                    lon = center.get("lon")

                if lat is None or lon is None:
                    continue

                distance = calculate_distance(
                    latitude,
                    longitude,
                    float(lat),
                    float(lon)
                )

                if distance > radius_km:
                    continue

                category = (
                    "beautician"
                    if tags.get("craft") == "beautician"
                    else "beauty_salon"
                )

                address_parts = [
                    tags.get(key)
                    for key in (
                        "addr:housenumber",
                        "addr:street",
                        "addr:suburb",
                        "addr:city",
                        "addr:postcode"
                    )
                    if tags.get(key)
                ]

                makeup_providers.append({
                    "name": name,
                    "latitude": float(lat),
                    "longitude": float(lon),
                    "distance_km": round(distance, 2),
                    "category": category,

                    "makeup_evidence": (
                        "OSM beautician listing"
                        if category == "beautician"
                        else "OSM beauty salon - bridal makeup capability unverified"
                    ),

                    "phone": (
                        tags.get("contact:phone")
                        or tags.get("phone")
                    ),

                    "email": (
                        tags.get("contact:email")
                        or tags.get("email")
                    ),

                    "website": (
                        tags.get("contact:website")
                        or tags.get("website")
                    ),

                    "address": ", ".join(address_parts) or None,
                    "osm_type": element["type"],
                    "osm_id": element["id"],
                    "source": "OpenStreetMap",
                    "tags": tags
                })

            # 6. Deduplicate by name and proximity
            unique_providers = []

            for provider in sorted(
                makeup_providers,
                key=lambda item: item["distance_km"]
            ):

                duplicate = next(
                    (
                        existing
                        for existing in unique_providers
                        if existing["name"].casefold()
                        == provider["name"].casefold()
                        and calculate_distance(
                            existing["latitude"],
                            existing["longitude"],
                            provider["latitude"],
                            provider["longitude"]
                        ) < 0.15
                    ),
                    None
                )

                if duplicate:

                    for field in (
                        "phone",
                        "email",
                        "website",
                        "address"
                    ):
                        if (
                            not duplicate.get(field)
                            and provider.get(field)
                        ):
                            duplicate[field] = provider[field]

                else:
                    unique_providers.append(provider)

            print(
                f"Unique makeup candidates: "
                f"{len(unique_providers)}"
            )

            final_results = unique_providers[:25]

            # 7. Save successful results to SQLite
            save_cache(cache_key, final_results)

            cache_info = {
                "is_stale": False,
                "age_seconds": 0,
                "fetched_at": None
            }

            return _add_cache_metadata(
                final_results,
                "live",
                cache_info
            )

        except (
            requests.RequestException,
            ValueError
        ) as error:

            errors.append(f"{server}: {error}")

            print(f"Makeup search server failed: {error}")

    # 8. Try stale cache
    stale_cache = get_cache(
        cache_key,
        allow_stale=True
    )

    if stale_cache is not None:
        print("Makeup search: Using stale SQLite cache.")

        return _add_cache_metadata(
            stale_cache["data"],
            "cached_stale",
            stale_cache
        )

    # 9. No results available
    raise RuntimeError(
        "All makeup search servers failed and no cached "
        "results are available:\n"
        + "\n".join(errors)
    )
