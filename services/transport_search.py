
import requests

from services.venue_search import (
    calculate_distance,
    OVERPASS_SERVERS,
    HEADERS,
)

from services.osm_cache import (
    build_cache_key,
    get_cache,
    save_cache,
)


def search_transport(latitude, longitude, radius_km=60):
    """Discover transport providers using OpenStreetMap and SQLite cache."""

    service = "transport"

    # 1. Validate and build cache key
    cache_key = build_cache_key(
        service=service,
        latitude=latitude,
        longitude=longitude,
        radius_km=radius_km,
    )

    # 2. Check fresh cache
    cache = get_cache(cache_key)

    if cache is not None and cache.get("data"):
        print("Transport search: Using fresh SQLite cache.")

        cached_results = cache["data"]

        for item in cached_results:
            item["cache_status"] = "cached_fresh"
            item["is_stale"] = cache["is_stale"]
            item["cache_age_seconds"] = cache["age_seconds"]
            item["cache_fetched_at"] = cache["fetched_at"]

        return cached_results

    if cache is not None:
        print(
            "Transport search: Cached results are empty. "
            "Attempting fresh discovery."
        )

    # 3. Prepare Overpass query
    radius_m = radius_km * 1000

    query = f"""
    [out:json][timeout:25];
    (
      nwr["amenity"="car_rental"]
        (around:{radius_m},{latitude},{longitude});

      nwr["amenity"="taxi"]
        (around:{radius_m},{latitude},{longitude});
    );
    out center tags;
    """

    results = []
    errors = []

    # 4. Live Overpass search
    for server in OVERPASS_SERVERS:

        try:
            print(f"Trying transport search server: {server}")

            response = requests.post(
                server,
                data={"data": query},
                headers=HEADERS,
                timeout=(10, 30),
            )

            response.raise_for_status()

            elements = response.json().get("elements", [])

            for element in elements:

                tags = element.get("tags", {})
                name = (
                    tags.get("name")
                    or tags.get("name:en")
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

                lat = float(lat)
                lon = float(lon)

                distance = calculate_distance(
                    latitude,
                    longitude,
                    lat,
                    lon,
                )

                if distance > radius_km:
                    continue

                address_parts = [
                    tags.get(key)
                    for key in (
                        "addr:housenumber",
                        "addr:street",
                        "addr:suburb",
                        "addr:city",
                        "addr:postcode",
                    )
                    if tags.get(key)
                ]

                results.append({
                    "name": name,
                    "category": tags.get("amenity", "transport"),
                    "latitude": lat,
                    "longitude": lon,
                    "distance_km": round(distance, 2),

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
                    "verification_status": "unverified",
                    "discovery_type": "osm",
                })

            # Successful response: do not query more servers
            print(
                f"Transport candidates discovered: {len(results)}"
            )
            break

        except (
            requests.RequestException,
            ValueError,
        ) as error:

            errors.append(f"{server}: {error}")

            print(
                f"Transport Overpass server failed: {error}"
            )

    # 5. If all servers failed, try stale cache
    if errors and not results:

        stale_cache = get_cache(
            cache_key,
            allow_stale=True,
        )

        if stale_cache is not None and stale_cache.get("data"):

            print("Transport search: Using stale SQLite cache.")

            stale_results = stale_cache["data"]

            for item in stale_results:
                item["cache_status"] = "cached_stale"
                item["is_stale"] = True
                item["cache_age_seconds"] = stale_cache["age_seconds"]
                item["cache_fetched_at"] = stale_cache["fetched_at"]

            return stale_results

        raise RuntimeError(
            "Transport OSM search failed and no cached results "
            "are available: " + "; ".join(errors)
        )

    # 6. Deduplicate results
    unique = {}

    for vendor in results:

        key = (
            vendor["name"].strip().casefold(),
            round(vendor["latitude"], 5),
            round(vendor["longitude"], 5),
        )

        unique[key] = vendor

    final_results = list(unique.values())

    # 7. Save only non-empty results
    if final_results:

        save_cache(
            cache_key,
            final_results,
        )

        print("Transport search: Results saved to SQLite cache.")

    else:
        print(
            "Transport search: No providers found. "
            "Skipping empty cache."
        )

    # 8. Attach cache metadata
    for item in final_results:
        item["cache_status"] = (
            "live" if final_results else "no_results"
        )
        item["is_stale"] = False
        item["cache_age_seconds"] = 0
        item["cache_fetched_at"] = None

    return final_results


# Compatibility alias for the transport agent
search_transport_providers = search_transport
