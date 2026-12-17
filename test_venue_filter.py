
from agents.venue_agent import venue_discovery_agent
from services.venue_filter import rank_venues


def test_venue_filter():

    event_request = {
        "event_type": "engagement ceremony",
        "location": "Nagpur, Maharashtra",
        "guest_count": 200,
        "budget": 500000,
        "radius_km": 10
    }

    # Discover candidates
    discovery = venue_discovery_agent(event_request)

    if discovery["venue_error"]:
        print("Discovery error:", discovery["venue_error"])
        return

    # Rank candidates
    ranked = rank_venues(
        discovery["venue_results"],
        event_request
    )

    print("\nTotal ranked venues:", len(ranked))

    for venue in ranked[:10]:
        print("\nVenue:", venue["name"])
        print("Distance:", venue["distance_km"], "km")
        print("Score:", venue["relevance_score"])
        print("Status:", venue["suitability_status"])
        print("Reasons:", venue["relevance_reasons"])
        print("Verification:", venue["verification_needed"])


if __name__ == "__main__":
    test_venue_filter()
