
import math
import requests

from services.osm_cache import (
    build_cache_key,
    save_cache,
    get_cache
)

OVERPASS_SERVERS = [
    "https://ovp.dresel.systems/api-as/interpreter",
    "https://overpass.private.coffee/api/interpreter",
    "https://overpass-api.de/api/interpreter",
]

HEADERS = {
    "User-Agent": "AI-EventPilot/0.1 (contact: kadunilesh81@gmail.com)",
    "Accept": "application/json"
}


def calculate_distance(lat1, lon1, lat2, lon2):
    earth_radius = 6371

    lat1, lon1, lat2, lon2 = map(
        math.radians, [lat1, lon1, lat2, lon2]
    )

    dlat = lat2 - lat1
    dlon = lon2 - lon1

    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1)
        * math.cos(lat2)
        * math.sin(dlon / 2) ** 2
    )

    return 2 * earth_radius * math.asin(math.sqrt(a))


def _add_cache_metadata(
    venues,
    cache_status,
    cache_info=None
):
    """Attach cache freshness information to every venue."""

    for venue in venues:
        venue["cache_status"] = cache_status
        venue["is_stale"] = (
            cache_info["is_stale"] if cache_info else False
        )
        venue["cache_age_seconds"] = (
            cache_info["age_seconds"] if cache_info else 0
        )
        venue["cache_fetched_at"] = (
            cache_info["fetched_at"] if cache_info else None
        )

    return venues


def search_venues(latitude, longitude, radius_km=10):
    """Search venues with persistent caching and stale fallback."""

    if not (-90 <= latitude <= 90):
        raise ValueError("Invalid latitude.")

    if not (-180 <= longitude <= 180):
        raise ValueError("Invalid longitude.")

    if not (1 <= radius_km <= 100):
        raise ValueError("Radius must be between 1 and 100 km.")

    # Step 1: Generate cache key
    cache_key = build_cache_key(
        "venue",
        latitude,
        longitude,
        radius_km
    )

    # Step 2: Check fresh cache
    cached = get_cache(cache_key)

    if cached is not None:
        print("Venue search: Using fresh SQLite cache.")

        return _add_cache_metadata(
            cached["data"],
            "cached_fresh",
            cached
        )

    radius_meters = radius_km * 1000

    query = f"""
    [out:json][timeout:20];

    (
      nwr(around:{radius_meters},{latitude},{longitude})
        ["amenity"~"^(events_venue|community_centre|conference_centre|social_centre|townhall)$"]
        ["name"];

      nwr(around:{radius_meters},{latitude},{longitude})
        ["building"~"^(event_venue|hall)$"]
        ["name"];
    );

    out center tags;
    """

    errors = []

    # Step 3: Try live Overpass servers
    for server in OVERPASS_SERVERS:
        try:
            print(f"Trying venue search server: {server}")

            response = requests.post(
                server,
                data={"data": query},
                headers=HEADERS,
                timeout=(10, 30)
            )

            response.raise_for_status()
            data = response.json()

            venues = []

            for element in data.get("elements", []):
                tags = element.get("tags", {})
                center = element.get("center", {})

                venue_lat = element.get(
                    "lat", center.get("lat")
                )
                venue_lon = element.get(
                    "lon", center.get("lon")
                )

                if venue_lat is None or venue_lon is None:
                    continue

                venue_lat = float(venue_lat)
                venue_lon = float(venue_lon)

                distance = calculate_distance(
                    latitude,
                    longitude,
                    venue_lat,
                    venue_lon
                )

                name = tags.get("name")

                if not name:
                    continue

                venues.append({
                    "name": name,
                    "latitude": venue_lat,
                    "longitude": venue_lon,
                    "distance_km": round(distance, 2),
                    "category": (
                        tags.get("amenity")
                        or tags.get("building")
                    ),
                    "address": tags.get("addr:full"),
                    "phone": (
                        tags.get("contact:phone")
                        or tags.get("phone")
                    ),
                    "website": (
                        tags.get("contact:website")
                        or tags.get("website")
                    ),
                    "osm_type": element.get("type"),
                    "osm_id": element.get("id"),
                    "source": "OpenStreetMap"
                })

            # Step 4: Sort by nearest distance
            venues.sort(
                key=lambda venue: venue["distance_km"]
            )

            # Step 5: Remove duplicate venues
            unique_venues = []

            for venue in venues:
                duplicate = None

                for existing in unique_venues:
                    same_name = (
                        venue["name"].strip().casefold()
                        == existing["name"].strip().casefold()
                    )

                    nearby = calculate_distance(
                        venue["latitude"],
                        venue["longitude"],
                        existing["latitude"],
                        existing["longitude"]
                    ) <= 0.15

                    if same_name and nearby:
                        duplicate = existing
                        break

                if duplicate:
                    for field in ["address", "phone", "website"]:
                        if not duplicate.get(field) and venue.get(field):
                            duplicate[field] = venue[field]

                    duplicate["osm_ids"].append({
                        "type": venue["osm_type"],
                        "id": venue["osm_id"]
                    })

                else:
                    venue["osm_ids"] = [{
                        "type": venue["osm_type"],
                        "id": venue["osm_id"]
                    }]

                    unique_venues.append(venue)

            print(f"Raw candidates: {len(venues)}")
            print(f"Unique venues: {len(unique_venues)}")

            # Step 6: Save successful results
            final_results = unique_venues[:25]

            save_cache(cache_key, final_results)

            return _add_cache_metadata(
                final_results,
                "live"
            )

        except (requests.RequestException, ValueError) as error:
            errors.append(f"{server}: {error}")
            print(f"Server unavailable: {error}")

    # Step 7: All live servers failed; try stale cache
    print("All Overpass servers failed. Checking stale cache.")

    stale_cache = get_cache(
        cache_key,
        allow_stale=True
    )

    if stale_cache is not None:
        print(
            "Using stale venue cache. "
            f"Cache age: {stale_cache['age_seconds']} seconds."
        )

        return _add_cache_metadata(
            stale_cache["data"],
            "cached_stale",
            stale_cache
        )

    # Step 8: No live or cached data available
    raise RuntimeError(
        "All Overpass servers failed and no cached venue data "
        "is available:\n" + "\n".join(errors)
    )
