"""Booking Agent.

Takes the winning provider's offer and produces a Booking record:
- Confirmation message in the user's language (one LLM call, with fallback)
- Reminder slot
- Persists to in-memory booking store
"""
from __future__ import annotations

import logging
import time
import uuid

from app.agents.coordinator import ConversationResult
from app.agents.followup import schedule_followups
from app.agents.ranking import RankedProvider
from app.config import settings
from app.models.booking import Booking, FollowUpScheduleEntry
from app.models.intent import Intent
from app.tools.gemini_client import QuotaExhausted, generate_text
from app.tools.state import booking_store, trace_store

logger = logging.getLogger(__name__)


_CONFIRM_PROMPT = """You are writing a short WhatsApp-style booking confirmation for a customer in Pakistan.
Output ONE message, no preamble, no markdown, under 35 words.

The message must:
- Confirm the booking is set
- Mention the provider's name
- Mention the time (use whatever phrasing matches user's language)
- Mention the price
- Mirror the customer's original language ({language})
- Be warm but concise
"""


def _fallback_confirmation(
    intent: Intent,
    provider_name: str,
    time_label: str,
    price_pkr: int | None,
) -> str:
    """Templated confirmation used when LLM is unavailable."""
    price = f"PKR {price_pkr}" if price_pkr else "agreed price"
    if intent.language in ("urdu", "roman_urdu"):
        return (
            f"Booking confirmed! {provider_name} aapke paas {time_label} ko pohnchein ge. "
            f"Total {price}. Reminder 1 ghante pehle bhej dein ge."
        )
    return (
        f"Booking confirmed with {provider_name} for {time_label}. "
        f"Total {price}. We'll remind you 1 hour before."
    )


def _llm_confirmation(
    intent: Intent,
    provider_name: str,
    time_label: str,
    price_pkr: int | None,
) -> str | None:
    """Generate a natural confirmation via Gemini. Returns None on quota issues."""
    price = f"PKR {price_pkr}" if price_pkr else "the agreed amount"
    user = (
        f"Provider: {provider_name}\n"
        f"Time: {time_label}\n"
        f"Price: {price}\n"
        f"Service: {intent.service_type.replace('_', ' ')}\n"
        f"Location: {intent.location or 'customer location'}\n"
        f"Reminder will be sent 1 hour before."
    )
    try:
        text = generate_text(
            _CONFIRM_PROMPT.format(language=intent.language),
            user,
            model_name=settings.gemini_model_intake,
            temperature=0.4,
            max_output_tokens=100,
        )
        return text.strip().split("\n")[0] if text else None
    except QuotaExhausted:
        logger.warning("booking: confirmation LLM quota-exhausted, using fallback")
        return None
    except Exception as exc:
        logger.warning("booking: confirmation LLM failed: %s", exc)
        return None


def create_booking(
    session_id: str,
    intent: Intent,
    ranked: list[RankedProvider],
    coordinator_result_transcripts: list[ConversationResult],
    recommended_provider_id: str | None,
) -> Booking | None:
    """Build a Booking from the coordinator outcome and persist it.

    Returns None if the coordinator couldn't recommend anyone.
    """
    start = time.perf_counter()
    if not recommended_provider_id:
        logger.info("booking: no recommendation, skipping")
        trace_store.append(
            session_id,
            "booking",
            "Skipped — no provider committed",
            inputs={"recommended_provider_id": None},
            outputs={"created": False},
            latency_ms=0,
        )
        return None

    # Find the winning conversation
    winner_conv = next(
        (c for c in coordinator_result_transcripts if c.provider_id == recommended_provider_id),
        None,
    )
    if winner_conv is None:
        logger.warning("booking: recommended provider %s not in transcripts", recommended_provider_id)
        return None

    # And the matching ranked provider for richer metadata
    winner_ranked = next(
        (r for r in ranked if r.provider.id == recommended_provider_id),
        None,
    )

    offer = winner_conv.offer
    time_label = offer.proposed_time or intent.time_hint or "as agreed"

    confirmation = _llm_confirmation(
        intent,
        winner_conv.provider_name,
        time_label,
        offer.quoted_price_pkr,
    ) or _fallback_confirmation(
        intent,
        winner_conv.provider_name,
        time_label,
        offer.quoted_price_pkr,
    )

    booking = Booking(
        booking_id=str(uuid.uuid4()),
        session_id=session_id,
        provider_id=recommended_provider_id,
        provider_name=winner_conv.provider_name,
        service_type=intent.service_type,
        location=intent.location,
        scheduled_at_label=time_label,
        quoted_price_pkr=offer.quoted_price_pkr,
        eta_minutes=offer.eta_minutes,
        confirmation_message=confirmation,
        reminder_at_label="1 hour before scheduled time",
        status="confirmed",
    )

    # Run Follow-up Agent inline so the booking response includes the schedule.
    followups = schedule_followups(booking, intent, session_id=session_id)
    booking = booking.model_copy(
        update={
            "followups": [
                FollowUpScheduleEntry(
                    seq=e.seq, kind=e.kind, when_label=e.when_label, message=e.message
                )
                for e in followups
            ]
        }
    )

    booking_store.add(booking)
    latency_ms = int((time.perf_counter() - start) * 1000)
    logger.info(
        "booking: created %s for provider=%s session=%s",
        booking.booking_id[:8],
        booking.provider_id,
        session_id[:8],
    )
    trace_store.append(
        session_id,
        "booking",
        f"Confirmed booking with {booking.provider_name} for {booking.scheduled_at_label}",
        inputs={
            "provider_id": recommended_provider_id,
            "offer": {
                "price_pkr": offer.quoted_price_pkr,
                "eta_minutes": offer.eta_minutes,
            },
        },
        outputs={
            "booking_id": booking.booking_id,
            "status": booking.status,
            "confirmation_message": booking.confirmation_message,
            "reminder_at": booking.reminder_at_label,
        },
        latency_ms=latency_ms,
        reasoning="Persisted booking record + generated language-matched confirmation message.",
    )
    return booking
