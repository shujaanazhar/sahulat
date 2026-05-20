"""Pydantic schema for the structured intent the Intake Agent returns."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


ServiceType = Literal[
    "plumber",
    "electrician",
    "ac_technician",
    "tutor",
    "beautician",
    "unknown",
]


class Intent(BaseModel):
    service_type: ServiceType = Field(description="What kind of service the user needs")
    location: str | None = Field(
        default=None,
        description="Neighborhood / city mentioned by user, e.g. 'G-13' or 'DHA Karachi'",
    )
    time_hint: str | None = Field(
        default=None,
        description="When the user wants service, e.g. 'tomorrow morning', 'today', 'urgent'",
    )
    urgency: Literal["low", "normal", "high", "emergency"] = Field(
        default="normal",
        description="How time-sensitive the request is",
    )
    budget_hint_pkr: int | None = Field(
        default=None,
        description="Budget in PKR if user mentioned one",
    )
    language: Literal["urdu", "roman_urdu", "english", "mixed"] = Field(
        default="english",
        description="Primary language the user wrote in",
    )
    raw_text: str = Field(description="Original user message")
