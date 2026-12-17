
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
    """Attach SQLite cache metadata to photography results."""

    for item in results:
        item["cache_status"] = cache_status
        item["is_stale"] = cache_info["is_stale"]
        item["cache_age_seconds"] = round(
            cache_info["age_seconds"], 2
        )
        item["cache_fetched_at"] = cache_info["fetched_at"]

    return results


def search_photographers(
    latitude: float,
    longitude: float,
    radius_km: int = 10
) -> list[dict]:
    """Discover photographers and photo studios using OpenStreetMap."""

    # 1. Validate inputs
    if not -90 <= latitude <= 90:
        raise ValueError("Invalid latitude.")

    if not -180 <= longitude <= 180:
        raise ValueError("Invalid longitude.")

    if not 1 <= radius_km <= 100:
        raise ValueError("Radius must be between 1 and 100 km.")

    # 2. Build SQLite cache key
    cache_key = build_cache_key(
        service="photography",
        latitude=latitude,
        longitude=longitude,
        radius_km=radius_km
    )

    # 3. Check fresh cache
    cached = get_cache(cache_key)

    if cached is not None:
        print("Photography search: Using fresh SQLite cache.")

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
      nwr(around:{radius_m},{latitude},{longitude})["craft"="photographer"]["name"];
      nwr(around:{radius_m},{latitude},{longitude})["shop"="photo"]["name"];
    );
    out center tags;
    """

    errors = []

    # 5. Try Overpass servers
    for server in OVERPASS_SERVERS:

        try:
            print(f"Trying photography server: {server}")

            response = requests.post(
                server,
                data={"data": query},
                headers=HEADERS,
                timeout=(10, 30)
            )

            response.raise_for_status()

            elements = response.json().get("elements", [])
            photographers = []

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
                    "photographer"
                    if tags.get("craft") == "photographer"
                    else "photo_shop"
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

                photographers.append({
                    "name": name,
                    "latitude": float(lat),
                    "longitude": float(lon),
                    "distance_km": round(distance, 2),
                    "category": category,

                    "photography_evidence": (
                        "OSM photographer listing"
                        if category == "photographer"
                        else "OSM photo shop - event photography capability unverified"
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
            unique_photographers = []

            for photographer in sorted(
                photographers,
                key=lambda item: item["distance_km"]
            ):

                duplicate = next(
                    (
                        existing
                        for existing in unique_photographers
                        if existing["name"].casefold()
                        == photographer["name"].casefold()
                        and calculate_distance(
                            existing["latitude"],
                            existing["longitude"],
                            photographer["latitude"],
                            photographer["longitude"]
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
                            and photographer.get(field)
                        ):
                            duplicate[field] = photographer[field]

                else:
                    unique_photographers.append(photographer)

            print(
                f"Unique photography candidates: "
                f"{len(unique_photographers)}"
            )

            final_results = unique_photographers[:25]

            # 7. Save successful results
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

            print(f"Photography server failed: {error}")

    # 8. Stale cache fallback
    stale_cache = get_cache(
        cache_key,
        allow_stale=True
    )

    if stale_cache is not None:
        print("Photography search: Using stale SQLite cache.")

        return _add_cache_metadata(
            stale_cache["data"],
            "cached_stale",
            stale_cache
        )

    # 9. No results available
    raise RuntimeError(
        "All photography search servers failed and no cached "
        "results are available:\n"
        + "\n".join(errors)
    )
