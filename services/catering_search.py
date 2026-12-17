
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
    """Attach cache information to every catering result."""

    for item in results:
        item["cache_status"] = cache_status
        item["is_stale"] = cache_info["is_stale"]
        item["cache_age_seconds"] = round(
            cache_info["age_seconds"], 2
        )
        item["cache_fetched_at"] = cache_info["fetched_at"]

    return results


def search_caterers(latitude, longitude, radius_km=60):

    # Validate coordinates
    if not (-90 <= latitude <= 90):
        raise ValueError("Invalid latitude.")

    if not (-180 <= longitude <= 180):
        raise ValueError("Invalid longitude.")

    if not (1 <= radius_km <= 100):
        raise ValueError("Radius must be between 1 and 100 km.")

    # Build persistent SQLite cache key
    cache_key = build_cache_key(
        service="catering",
        latitude=latitude,
        longitude=longitude,
        radius_km=radius_km
    )

    # 1. Check fresh SQLite cache
    cached = get_cache(cache_key)

    if cached:
        print("Catering search: Using fresh SQLite cache.")

        return _add_cache_metadata(
            cached["data"],
            "cached_fresh",
            cached
        )

    radius_meters = radius_km * 1000

    query = f"""
    [out:json][timeout:30];

    (
      nwr(around:{radius_meters},{latitude},{longitude})
        ["amenity"="catering"];

      nwr(around:{radius_meters},{latitude},{longitude})
        ["shop"="catering"];

      nwr(around:{radius_meters},{latitude},{longitude})
        ["amenity"="restaurant"];

      nwr(around:{radius_meters},{latitude},{longitude})
        ["amenity"="fast_food"];
    );

    out center tags;
    """

    errors = []

    # 2. Live Overpass search
    for server in OVERPASS_SERVERS:

        try:
            print(f"Trying catering search server: {server}")

            response = requests.post(
                server,
                data={"data": query},
                headers=HEADERS,
                timeout=(10, 45)
            )

            response.raise_for_status()
            data = response.json()

            candidates = []

            for element in data.get("elements", []):

                tags = element.get("tags", {})
                center = element.get("center", {})

                name = (
                    tags.get("name")
                    or tags.get("name:en")
                    or tags.get("name:hi")
                    or tags.get("official_name")
                )

                lat = element.get("lat", center.get("lat"))
                lon = element.get("lon", center.get("lon"))

                if lat is None or lon is None or not name:
                    continue

                lat = float(lat)
                lon = float(lon)

                distance = calculate_distance(
                    latitude,
                    longitude,
                    lat,
                    lon
                )

                amenity = tags.get("amenity")
                shop = tags.get("shop")

                # Classify using actual OSM tags
                if amenity == "catering" or shop == "catering":
                    provider_type = "catering_tagged"
                    catering_evidence = (
                        "OpenStreetMap explicitly tags this business "
                        "as catering."
                    )

                elif amenity == "restaurant":
                    provider_type = "restaurant_lead"
                    catering_evidence = (
                        "Restaurant discovered. Event catering "
                        "service needs verification."
                    )

                elif amenity == "fast_food":
                    provider_type = "food_business"
                    catering_evidence = (
                        "Fast-food business discovered. "
                        "Event catering service is not verified."
                    )

                else:
                    continue

                candidates.append({
                    "name": name,
                    "latitude": lat,
                    "longitude": lon,
                    "distance_km": round(distance, 2),
                    "category": amenity or shop,
                    "provider_type": provider_type,
                    "catering_evidence": catering_evidence,

                    "phone": (
                        tags.get("contact:phone")
                        or tags.get("phone")
                    ),

                    "website": (
                        tags.get("contact:website")
                        or tags.get("website")
                    ),

                    "address": (
                        tags.get("addr:full")
                        or ", ".join(
                            str(tags[key])
                            for key in [
                                "addr:housenumber",
                                "addr:street",
                                "addr:city"
                            ]
                            if tags.get(key)
                        )
                        or None
                    ),

                    "osm_type": element.get("type"),
                    "osm_id": element.get("id"),
                    "source": "OpenStreetMap"
                })

            candidates.sort(
                key=lambda item: item["distance_km"]
            )

            # 3. Deduplicate nearby businesses
            unique_candidates = []

            for item in candidates:

                duplicate = None

                for existing in unique_candidates:

                    same_name = (
                        item["name"].strip().casefold()
                        == existing["name"].strip().casefold()
                    )

                    nearby = calculate_distance(
                        item["latitude"],
                        item["longitude"],
                        existing["latitude"],
                        existing["longitude"]
                    ) <= 0.15

                    if same_name and nearby:
                        duplicate = existing
                        break

                if duplicate:

                    for field in ["phone", "website", "address"]:
                        if not duplicate.get(field) and item.get(field):
                            duplicate[field] = item[field]

                    if item["provider_type"] == "catering_tagged":
                        duplicate["provider_type"] = "catering_tagged"
                        duplicate["catering_evidence"] = (
                            item["catering_evidence"]
                        )

                else:
                    unique_candidates.append(item)

            print(
                f"Unique food business candidates: "
                f"{len(unique_candidates)}"
            )

            final_results = unique_candidates[:25]

            # 4. Save successful results to SQLite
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
            print(f"Server unavailable: {error}")

    # 5. If live search fails, try stale SQLite cache
    stale_cache = get_cache(
        cache_key,
        allow_stale=True
    )

    if stale_cache:
        print(
            "Catering search: Live servers failed. "
            "Using stale SQLite cache."
        )

        return _add_cache_metadata(
            stale_cache["data"],
            "cached_stale",
            stale_cache
        )

    # 6. No live or cached results
    raise RuntimeError(
        "All catering search servers failed and no cached "
        "results are available:\n"
        + "\n".join(errors)
    )
