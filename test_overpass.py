
import requests
from services.venue_search import OVERPASS_SERVERS, HEADERS

query = """
[out:json][timeout:20];
(
  nwr(around:10000,21.1498,79.0820)["amenity"="restaurant"];
  nwr(around:10000,21.1498,79.0820)["amenity"="fast_food"];
  nwr(around:10000,21.1498,79.0820)["amenity"="catering"];
  nwr(around:10000,21.1498,79.0820)["shop"="catering"];
);
out center tags;
"""

url = OVERPASS_SERVERS[0]

try:
    response = requests.post(
        url,
        data={"data": query},
        headers=HEADERS,
        timeout=(10, 40)
    )
    response.raise_for_status()

    elements = response.json().get("elements", [])

    print("Total raw records:", len(elements))

    for item in elements[:15]:
        tags = item.get("tags", {})
        name = (
            tags.get("name")
            or tags.get("name:en")
            or tags.get("name:hi")
            or "Unnamed business"
        )
        print(name, "|", tags.get("amenity"), "|", tags.get("shop"))

except Exception as error:
    print("Error:", error)
