
from agents.supervisor import run_eventpilot


def test_event_request():

    prompt = """
    Plan an engagement ceremony in Nagpur
    for 200 guests.

    My budget is 5 lakh.

    Find photographers, caterers and decorators.
    """

    result = run_eventpilot(prompt)

    print("\nAI EventPilot Response:")
    print(result["response"])

    print("\nExtracted Event Details:")

    for key, value in result["event_request"].items():
        print(f"{key}: {value}")


if __name__ == "__main__":
    test_event_request()
