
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
    """Attach SQLite cache metadata to each decoration result."""

    for item in results:
        item["cache_status"] = cache_status
        item["is_stale"] = cache_info["is_stale"]
        item["cache_age_seconds"] = round(
            cache_info["age_seconds"], 2
        )
        item["cache_fetched_at"] = cache_info["fetched_at"]

    return results


def search_decorators(
    latitude: float,
    longitude: float,
    radius_km: int = 10
) -> list[dict]:
    """Discover decoration-related business leads using OpenStreetMap."""

    # 1. Validate coordinates and radius
    if not -90 <= latitude <= 90:
        raise ValueError("Invalid latitude.")

    if not -180 <= longitude <= 180:
        raise ValueError("Invalid longitude.")

    if not 1 <= radius_km <= 100:
        raise ValueError("Radius must be between 1 and 100 km.")

    # 2. Build persistent SQLite cache key
    cache_key = build_cache_key(
        service="decoration",
        latitude=latitude,
        longitude=longitude,
        radius_km=radius_km
    )

    # 3. Check fresh SQLite cache
    cached = get_cache(cache_key)

    # Use cache only when it contains actual results
    if cached is not None and cached.get("data"):
        print("Decoration search: Using fresh SQLite cache.")

        return _add_cache_metadata(
            cached["data"],
            "cached_fresh",
            cached
        )

    if cached is not None:
        print(
            "Decoration search: Cached result is empty. "
            "Attempting fresh discovery."
        )

    # 4. Prepare Overpass query
    radius_m = radius_km * 1000

    query = f"""
    [out:json][timeout:25];
    (
      nwr(around:{radius_m},{latitude},{longitude})
        ["shop"="party"]["name"];

      nwr(around:{radius_m},{latitude},{longitude})
        ["craft"="interior_decorator"]["name"];

      nwr(around:{radius_m},{latitude},{longitude})
        ["shop"="florist"]["name"];
    );
    out center tags;
    """

    errors = []

    # 5. Live Overpass search
    for server in OVERPASS_SERVERS:

        try:
            print(f"Trying decoration search server: {server}")

            response = requests.post(
                server,
                data={"data": query},
                headers=HEADERS,
                timeout=(10, 30)
            )

            response.raise_for_status()

            elements = response.json().get("elements", [])

            decorators = []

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

                decoration_type = (
                    "party_shop"
                    if tags.get("shop") == "party"
                    else "interior_decorator"
                    if tags.get("craft") == "interior_decorator"
                    else "florist"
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

                decorators.append({
                    "name": name,
                    "latitude": float(lat),
                    "longitude": float(lon),
                    "distance_km": round(distance, 2),
                    "category": decoration_type,

                    "decoration_evidence": (
                        "OSM party shop"
                        if decoration_type == "party_shop"
                        else "OSM interior decorator"
                        if decoration_type == "interior_decorator"
                        else "OSM florist - decoration capability unverified"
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
            unique_decorators = []

            for decorator in sorted(
                decorators,
                key=lambda item: item["distance_km"]
            ):

                duplicate = next(
                    (
                        existing
                        for existing in unique_decorators
                        if existing["name"].casefold()
                        == decorator["name"].casefold()
                        and calculate_distance(
                            existing["latitude"],
                            existing["longitude"],
                            decorator["latitude"],
                            decorator["longitude"]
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
                            and decorator.get(field)
                        ):
                            duplicate[field] = decorator[field]

                else:
                    unique_decorators.append(decorator)

            print(
                f"Unique decoration candidates: "
                f"{len(unique_decorators)}"
            )

            final_results = unique_decorators[:25]

            # 7. Save only non-empty results to SQLite
            if final_results:
                save_cache(cache_key, final_results)
                print("Decoration search: Results saved to SQLite cache.")
            else:
                print(
                    "Decoration search: No vendors found. "
                    "Skipping empty cache."
                )

            cache_info = {
                "is_stale": False,
                "age_seconds": 0,
                "fetched_at": None
            }

            return _add_cache_metadata(
                final_results,
                "live" if final_results else "no_results",
                cache_info
            )

        except (
            requests.RequestException,
            ValueError
        ) as error:

            errors.append(f"{server}: {error}")

            print(
                f"Decoration search server failed: {error}"
            )

    # 8. Try stale cache if all Overpass servers fail
    stale_cache = get_cache(
        cache_key,
        allow_stale=True
    )

    if stale_cache is not None and stale_cache.get("data"):

        print(
            "Decoration search: Live servers failed. "
            "Using stale SQLite cache."
        )

        return _add_cache_metadata(
            stale_cache["data"],
            "cached_stale",
            stale_cache
        )

    # 9. No live or cached results
    raise RuntimeError(
        "All decoration search servers failed and no cached "
        "results are available:\n"
        + "\n".join(errors)
    )
