
from datetime import date
from typing import Literal
from pydantic import field_validator

from pydantic import BaseModel, Field, ConfigDict


EventCategory = Literal[
    "venue",
    "catering",
    "decoration",
    "photography",
    "makeup",
    "transport",
    "event_management"
]


class EventRequest(BaseModel):

    model_config = ConfigDict(extra="forbid")

    event_type: str | None = None

    location: str | None = None

    event_date: date | None = None

    guest_count: int | None = Field(
        default=None,
        gt=0,
        le=100000
    )

    budget: float | None = Field(
        default=None,
        gt=0
    )

    currency: str = "INR"

    radius_km: int = Field(
        default=60,
        ge=1,
        le=100
    )

    categories: list[EventCategory] | None = Field(default_factory=list)

    @field_validator("categories", mode="before")
    @classmethod
    def normalize_categories(cls, value):
        return [] if value is None else value
