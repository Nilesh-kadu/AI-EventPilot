
import json
import pytest

from deepeval import assert_test
from deepeval.metrics import GEval
from deepeval.test_case import LLMTestCase, SingleTurnParams

from agents.supervisor import run_eventpilot
from evaluation.groq_judge import GroqJudge


TEST_SCENARIOS = [
    {
        "name": "wedding_event",
        "prompt": """
        Plan a wedding in Nagpur for 300 guests.
        Budget is 10 lakh.
        Find venues and caterers.
        """,
        "expected": {
            "event_type": "wedding",
            "location": "Nagpur",
            "guest_count": 300,
            "budget": 1000000.0,
            "currency": "INR",
            "categories": ["venue", "catering"]
        }
    },
    {
        "name": "birthday_event",
        "prompt": """
        Plan a birthday party in Nagpur for 50 guests.
        Budget is 50 thousand.
        Find caterers and decorators.
        """,
        "expected": {
            "event_type": "birthday",
            "location": "Nagpur",
            "guest_count": 50,
            "budget": 50000.0,
            "currency": "INR",
            "categories": ["catering", "decoration"]
        }
    },
    {
        "name": "housewarming_without_budget",
        "prompt": """
        Plan a housewarming ceremony in Nanded
        for 40 guests.
        Find decorators.
        """,
        "expected": {
            "event_type": "housewarming",
            "location": "Nanded",
            "guest_count": 40,
            "budget": None,
            "currency": "INR",
            "categories": ["decoration"]
        }
    }
]


@pytest.mark.parametrize(
    "scenario",
    TEST_SCENARIOS,
    ids=[item["name"] for item in TEST_SCENARIOS]
)
def test_event_extraction(scenario):

    result = run_eventpilot(scenario["prompt"])

    actual = result["event_request"]
    expected = scenario["expected"]

    # Deterministic field-by-field validation
    assert actual["event_type"].lower() == expected["event_type"]
    assert actual["location"].lower() == expected["location"].lower()
    assert actual["guest_count"] == expected["guest_count"]
    assert actual["budget"] == expected["budget"]
    assert actual["currency"] == expected["currency"]
    assert set(actual["categories"]) == set(expected["categories"])

    # DeepEval semantic evaluation
    test_case = LLMTestCase(
        input=scenario["prompt"],
        actual_output=json.dumps(actual),
        expected_output=json.dumps(expected)
    )

    correctness_metric = GEval(
        name="Event Extraction Correctness",
        criteria="""
        Evaluate whether the extracted event details accurately
        match the user's requirements.

        Check:
        1. Event type.
        2. Location.
        3. Guest count.
        4. Budget and currency.
        5. Requested service categories.

        Treat integer and float representations of the same
        budget as numerically equivalent.

        Missing optional information must remain null.
        Do not reward invented information.
        """,
        evaluation_params=[
            SingleTurnParams.INPUT,
            SingleTurnParams.ACTUAL_OUTPUT,
            SingleTurnParams.EXPECTED_OUTPUT
        ],
        threshold=0.80,
        model=GroqJudge()
    )

    assert_test(test_case, [correctness_metric])
