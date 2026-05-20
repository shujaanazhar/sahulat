"""Follow-up Agent.

Given a confirmed booking, produces a schedule of follow-up events:
  - Reminder ~1 hour before scheduled time
  - Status check after expected completion
  - Optional review request

Each event has a templated message in the user's language. Single LLM call
generates the natural-language variant of each; falls back to deterministic
templates when quota is dead.
"""
from __future__ import annotations

import json
import logging
import time
from typing import Literal

from pydantic import BaseModel, Field

from app.config import settings
from app.models.booking import Booking
from app.models.intent import Intent
from app.tools.gemini_client import QuotaExhausted, generate_text
from app.tools.state import trace_store

logger = logging.getLogger(__name__)


FollowUpKind = Literal["reminder", "status_check", "review_request"]


class FollowUpEvent(BaseModel):
    booking_id: str
    seq: int
    kind: FollowUpKind
    when_label: str = Field(description="Human-readable scheduling label, e.g. '1 hour before'")
    message: str = Field(description="Message body in user's language")


def _templated_events(booking: Booking, intent: Intent) -> list[FollowUpEvent]:
    """Deterministic templates when LLM is unavailable."""
    is_urdu = intent.language in ("urdu", "roman_urdu")
    name = booking.provider_name

    def msg(en: str, ur: str) -> str:
        return ur if is_urdu else en

    return [
        FollowUpEvent(
            booking_id=booking.booking_id,
            seq=1,
            kind="reminder",
            when_label="1 hour before scheduled time",
            message=msg(
                f"Reminder: {name} is arriving in about an hour for your {booking.service_type.replace('_', ' ')}.",
                f"Yaad-dahani: {name} ek ghante mein aapke {booking.service_type.replace('_', ' ')} ke liye pohnchein ge.",
            ),
        ),
        FollowUpEvent(
            booking_id=booking.booking_id,
            seq=2,
            kind="status_check",
            when_label="2 hours after scheduled time",
            message=msg(
                f"Hi! Did {name} arrive and complete the work?",
                f"Salam! Kya {name} pohnch gaye aur kaam mukammal kar diya?",
            ),
        ),
        FollowUpEvent(
            booking_id=booking.booking_id,
            seq=3,
            kind="review_request",
            when_label="24 hours after completion",
            message=msg(
                f"How was the service from {name}? A quick rating helps others find good providers.",
                f"{name} ki service kaisi rahi? Aapki rating doosron ko achay providers dhoondhne mein madad karti hai.",
            ),
        ),
    ]


def _llm_polished_events(
    booking: Booking, intent: Intent, base: list[FollowUpEvent]
) -> list[FollowUpEvent] | None:
    """One LLM call to polish all 3 messages in user's language. None on failure."""
    payload = [
        {
            "kind": e.kind,
            "when_label": e.when_label,
            "english_draft": e.message,
        }
        for e in base
    ]
    prompt = f"""You are the Follow-up Agent for Sahulat. The user's language is "{intent.language}".
A booking was just made:
- Provider: {booking.provider_name}
- Service: {booking.service_type.replace('_', ' ')}
- Scheduled: {booking.scheduled_at_label}
- Location: {booking.location or 'customer location'}

Rewrite each follow-up message below in the user's language. Each message must:
- Be 1 sentence, under 25 words
- Sound like a real WhatsApp notification
- Use natural Roman Urdu / Urdu / English depending on user's language
- No markdown, no emojis (one occasional is fine)

Output ONLY valid JSON, this exact shape:
{{
  "messages": [
    {{"kind": "reminder", "message": "..."}},
    {{"kind": "status_check", "message": "..."}},
    {{"kind": "review_request", "message": "..."}}
  ]
}}

DRAFTS:
{json.dumps(payload, indent=2)}
"""
    try:
        raw = generate_text(
            "Output only valid JSON. No prose, no markdown fences.",
            prompt,
            model_name=settings.gemini_model_intake,
            temperature=0.3,
            max_output_tokens=400,
        )
    except QuotaExhausted:
        return None
    except Exception as exc:
        logger.warning("followup: LLM polish failed: %s", exc)
        return None

    text = raw.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.lower().startswith("json"):
            text = text[4:].strip()
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        logger.warning("followup: could not parse LLM output: %r", text[:200])
        return None

    msg_by_kind: dict[str, str] = {}
    for m in parsed.get("messages", []):
        if isinstance(m, dict) and "kind" in m and "message" in m:
            msg_by_kind[m["kind"]] = m["message"].strip()

    return [
        e.model_copy(update={"message": msg_by_kind.get(e.kind, e.message)})
        for e in base
    ]


def schedule_followups(
    booking: Booking, intent: Intent, session_id: str | None = None
) -> list[FollowUpEvent]:
    start = time.perf_counter()
    base = _templated_events(booking, intent)
    polished = _llm_polished_events(booking, intent, base)
    events = polished if polished is not None else base
    used_llm = polished is not None
    latency_ms = int((time.perf_counter() - start) * 1000)

    if session_id:
        trace_store.append(
            session_id,
            "followup",
            f"Scheduled {len(events)} follow-up events (reminder, status check, review)",
            inputs={"booking_id": booking.booking_id, "language": intent.language},
            outputs={
                "events": [
                    {"kind": e.kind, "when": e.when_label, "message": e.message}
                    for e in events
                ],
                "used_llm_polish": used_llm,
            },
            latency_ms=latency_ms,
            reasoning=(
                "Deterministic template + single LLM polish for language matching. "
                "Falls back to templates when LLM unavailable."
            ),
        )
    return events
