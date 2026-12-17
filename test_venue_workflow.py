
from agents.supervisor import run_eventpilot


def test_venue_workflow():

    prompt = """
    Plan an engagement ceremony in Nagpur
    for 200 guests.
    My budget is 5 lakh.
    Find venues.
    """

    result = run_eventpilot(prompt)

    print("\nExtracted event:")
    print(result["event_request"])

    print("\nVenue count:")
    print(len(result["venue_results"]))

    print("\nVenue error:")
    print(result["venue_error"])

    for venue in result["venue_results"][:5]:
        print(
            venue["name"],
            venue["distance_km"],
            "km"
        )


if __name__ == "__main__":
    test_venue_workflow()
