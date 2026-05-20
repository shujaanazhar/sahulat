"""In-memory state stores for bookings and agent traces.

These live for the backend process lifetime only — no Supabase yet. Fine for
MVP demo: judges either watch the demo video (recorded) or hit a fresh
session live, in both cases we never need persistence across restarts.

A future swap to Supabase only changes this module.
"""
from __future__ import annotations

import logging
import threading
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.models.booking import Booking

logger = logging.getLogger(__name__)


# ---------- Trace ----------


class TraceEntry(BaseModel):
    """One agent step in a session's reasoning trace."""

    seq: int
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    agent: str  # "intake", "discovery", "ranking", "coordinator", "booking"
    summary: str  # short human-readable description of what the agent did
    inputs: dict[str, Any] = Field(default_factory=dict)
    outputs: dict[str, Any] = Field(default_factory=dict)
    latency_ms: int | None = None
    reasoning: str | None = None  # optional extra notes


class _TraceStore:
    def __init__(self) -> None:
        self._traces: dict[str, list[TraceEntry]] = {}
        self._lock = threading.Lock()

    def append(
        self,
        session_id: str,
        agent: str,
        summary: str,
        *,
        inputs: dict[str, Any] | None = None,
        outputs: dict[str, Any] | None = None,
        latency_ms: int | None = None,
        reasoning: str | None = None,
    ) -> TraceEntry:
        with self._lock:
            existing = self._traces.setdefault(session_id, [])
            entry = TraceEntry(
                seq=len(existing) + 1,
                agent=agent,
                summary=summary,
                inputs=inputs or {},
                outputs=outputs or {},
                latency_ms=latency_ms,
                reasoning=reasoning,
            )
            existing.append(entry)
            logger.info("trace[%s] #%d %s: %s", session_id[:8], entry.seq, agent, summary)
            return entry

    def get(self, session_id: str) -> list[TraceEntry]:
        with self._lock:
            return list(self._traces.get(session_id, []))


trace_store = _TraceStore()


# ---------- Bookings ----------


class _BookingStore:
    def __init__(self) -> None:
        self._bookings: dict[str, Booking] = {}
        self._by_session: dict[str, list[str]] = {}
        self._lock = threading.Lock()

    def add(self, booking: Booking) -> None:
        with self._lock:
            self._bookings[booking.booking_id] = booking
            self._by_session.setdefault(booking.session_id, []).append(booking.booking_id)
            logger.info(
                "booking[%s] saved provider=%s status=%s",
                booking.booking_id[:8],
                booking.provider_id,
                booking.status,
            )

    def get(self, booking_id: str) -> Booking | None:
        with self._lock:
            return self._bookings.get(booking_id)

    def for_session(self, session_id: str) -> list[Booking]:
        with self._lock:
            ids = self._by_session.get(session_id, [])
            return [self._bookings[i] for i in ids if i in self._bookings]

    def recent(self, limit: int = 20) -> list[Booking]:
        with self._lock:
            all_bookings = list(self._bookings.values())
        all_bookings.sort(key=lambda b: b.created_at, reverse=True)
        return all_bookings[:limit]


booking_store = _BookingStore()
