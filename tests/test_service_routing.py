
from unittest.mock import patch

from agents.supervisor import (
    route_after_extraction,
    route_after_venue
)


def test_venue_only_routing():

    state = {
        "event_request": {
            "location": "Nagpur",
            "categories": ["venue"]
        }
    }

    assert route_after_extraction(state) == "discover_venues"
    assert route_after_venue(state) == "finish"


def test_catering_only_routing():

    state = {
        "event_request": {
            "location": "Nagpur",
            "categories": ["catering"]
        }
    }

    assert route_after_extraction(state) == "discover_catering"


def test_venue_and_catering_routing():

    state = {
        "event_request": {
            "location": "Nagpur",
            "categories": ["venue", "catering"]
        }
    }

    assert route_after_extraction(state) == "discover_venues"
    assert route_after_venue(state) == "discover_catering"


def test_missing_location():

    state = {
        "event_request": {
            "location": None,
            "categories": ["venue", "catering"]
        }
    }

    assert route_after_extraction(state) == "finish"
