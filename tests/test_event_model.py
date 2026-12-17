
import pytest
from pydantic import ValidationError
from models.event import EventRequest


def test_valid_event_request():
    event = EventRequest(
        event_type="engagement",
        location="Nagpur",
        guest_count=200,
        budget=500000,
        categories=["photography", "catering"]
    )

    assert event.event_type == "engagement"
    assert event.guest_count == 200
    assert event.budget == 500000
    assert event.currency == "INR"
    assert event.radius_km == 60


def test_invalid_guest_count():
    with pytest.raises(ValidationError):
        EventRequest(guest_count=-5)


def test_invalid_budget():
    with pytest.raises(ValidationError):
        EventRequest(budget=-1000)


def test_invalid_category():
    with pytest.raises(ValidationError):
        EventRequest(categories=["DJ"])


def test_default_values():
    event = EventRequest()

    assert event.budget is None
    assert event.radius_km == 60
    assert event.categories == []
