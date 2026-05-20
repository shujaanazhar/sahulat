"""Provider directory schema (matches backend/mock_data/providers.json)."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.models.intent import ServiceType


ResponseStyle = Literal["friendly", "brusque", "professional", "chatty", "terse"]
TutorSubject = Literal["maths", "physics", "chemistry", "quran", "english"]


class Provider(BaseModel):
    id: str
    name: str
    service: ServiceType
    tutor_subject: TutorSubject | None = None
    location_key: str
    address_label: str
    lat: float
    lng: float
    rating: float = Field(ge=0.0, le=5.0)
    price_range_pkr: tuple[int, int]
    languages_spoken: list[str]
    response_style: ResponseStyle
    availability_today: bool
    availability_tomorrow: bool
    typical_eta_minutes: int
    years_experience: int


class Location(BaseModel):
    key: str
    label: str
    city: str
    lat: float
    lng: float
