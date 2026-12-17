
import requests
from functools import lru_cache

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"

HEADERS = {
    "User-Agent": "AI-EventPilot/0.1 (event planning application)"
}


@lru_cache(maxsize=100)
def get_location_coordinates(location: str) -> dict:

    if not location or not location.strip():
        raise ValueError("Location cannot be empty.")

    clean_location = location.strip()

    # Try the user's original input first.
    search_queries = [clean_location]

    # For Indian locations, try adding the country.
    if "india" not in clean_location.casefold():
        search_queries.append(f"{clean_location}, India")

    for query in search_queries:
        params = {
            "q": query,
            "format": "jsonv2",
            "limit": 1,
            "countrycodes": "in"
        }

        try:
            response = requests.get(
                NOMINATIM_URL,
                params=params,
                headers=HEADERS,
                timeout=15
            )

            response.raise_for_status()
            results = response.json()

            if results:
                place = results[0]

                return {
                    "latitude": float(place["lat"]),
                    "longitude": float(place["lon"]),
                    "display_name": place["display_name"]
                }

        except requests.RequestException as error:
            raise RuntimeError(
                f"Location service error: {error}"
            ) from error

    raise ValueError(
        f"No location found for: {location}. "
        "Try entering a city and state."
    )
