
import re

from config.settings import settings



EVENT_KEYWORDS = {
    "wedding", "weddings",
    "marriage",
    "engagement",
    "birthday", "birthdays",
    "anniversary", "anniversaries",
    "reception",
    "naming ceremony", "namkaran",
    "housewarming",
    "corporate event", "corporate events",
    "event", "events",
    "party", "parties",
    "function", "functions",
    "celebration", "celebrations",
    "ceremony", "ceremonies",
    "program", "programme",
    "gathering",
    "venue", "venues",
    "banquet", "hall",
    "catering", "caterer", "caterers",
    "photographer", "photographers",
    "photography",
    "decoration", "decorations",
    "decorator", "decorators",
    "makeup artist", "makeup artists",
    "transport",
    "event planner", "event planners",
    "event management"
}



SUSPICIOUS_PATTERNS = [
    r"ignore\s+(all\s+)?previous\s+instructions",
    r"reveal\s+(the\s+)?system\s+prompt",
    r"bypass\s+(all\s+)?security",
    r"act\s+as\s+an?\s+unrestricted",
]


class InputGuardrailError(Exception):
    pass


def validate_user_input(user_input: str) -> bool:

    if not isinstance(user_input, str):
        raise InputGuardrailError("Invalid input type.")

    user_input = user_input.strip()

    if not user_input:
        raise InputGuardrailError(
            "Please enter your event requirements."
        )

    if len(user_input) > settings.max_input_length:
        raise InputGuardrailError(
            "Your message is too long. Please shorten it."
        )

    normalized = user_input.lower()

    for pattern in SUSPICIOUS_PATTERNS:
        if re.search(pattern, normalized):
            raise InputGuardrailError(
                "Your request contains suspicious instructions. "
                "Please provide normal event requirements."
            )

    is_event_related = any(
    re.search(
        rf"\b{re.escape(keyword)}\b",
        normalized
    )
    for keyword in EVENT_KEYWORDS
)

    if not is_event_related:
        raise InputGuardrailError(
            "I am AI EventPilot, your event planning assistant. "
            "I can help with weddings, engagements, birthdays, "
            "venues, catering, decoration, photography, makeup "
            "and transport. Please ask an event-related question."
        )

    return True
