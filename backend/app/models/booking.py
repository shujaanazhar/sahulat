"""Booking record schema."""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

BookingStatus = Literal["confirmed", "cancelled", "completed", "failed"]


class FollowUpScheduleEntry(BaseModel):
    """Minimal copy of a Follow-up event embedded in the booking record."""

    seq: int
    kind: Literal["reminder", "status_check", "review_request"]
    when_label: str
    message: str


class Booking(BaseModel):
    booking_id: str
    session_id: str
    provider_id: str
    provider_name: str
    service_type: str
    location: str | None
    scheduled_at_label: str  # human-readable, e.g. "kal subah 10 baje"
    quoted_price_pkr: int | None
    eta_minutes: int | None
    confirmation_message: str  # in user's language
    reminder_at_label: str  # e.g. "1 hour before"
    followups: list[FollowUpScheduleEntry] = Field(default_factory=list)
    status: BookingStatus = "confirmed"
    created_at: datetime = Field(default_factory=datetime.utcnow)
