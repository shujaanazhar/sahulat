"""Coordinator Agent — the differentiator.

Simulates 3 parallel WhatsApp-style conversations between a Customer Agent (on
behalf of the user) and each top-ranked Provider Agent (an LLM persona). Each
conversation is short (3 turns) and aims to extract: will they come, ETA, price.

After all 3 conversations finish, we ask one LLM to summarize each transcript
into a structured Offer, then pick the best provider.
"""
from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, Field

from app.agents.provider_personas import (
    CUSTOMER_AGENT_SYSTEM_PROMPT,
    build_provider_system_prompt,
)
from app.agents.ranking import RankedProvider
from app.config import settings
from app.models.intent import Intent
from app.tools.gemini_client import (
    QuotaExhausted,
    agenerate_structured_json,
    agenerate_text,
)
from app.tools.state import trace_store

logger = logging.getLogger(__name__)

MAX_TURNS = 2  # Customer turns; provider replies after each.
PROVIDER_TEMPERATURE = 0.7
CUSTOMER_TEMPERATURE = 0.4


# ---------- Models ----------


Speaker = Literal["customer", "provider"]


class TranscriptLine(BaseModel):
    speaker: Speaker
    text: str


class Offer(BaseModel):
    provider_id: str
    will_come: bool = Field(description="Did the provider commit to coming?")
    eta_minutes: int | None = Field(default=None, description="ETA in minutes if quoted")
    quoted_price_pkr: int | None = Field(default=None, description="Specific PKR price quoted")
    proposed_time: str | None = Field(
        default=None,
        description="When provider says they can come, e.g. 'tomorrow morning'",
    )
    notes: str = Field(default="", description="Short observation about tone, caveats")


@dataclass
class ConversationResult:
    provider_id: str
    provider_name: str
    transcript: list[TranscriptLine]
    offer: Offer


class CoordinationResult(BaseModel):
    transcripts: list[ConversationResult]
    recommended_provider_id: str | None
    recommendation_reason: str

    class Config:
        arbitrary_types_allowed = True


# ---------- Helpers ----------


def _initial_customer_message(intent: Intent) -> str:
    """First customer-side message that opens each conversation.

    Mirrors the user's language and is concise.
    """
    service = intent.service_type.replace("_", " ")
    when = intent.time_hint or "as soon as possible"
    where = intent.location or "my place"

    if intent.language == "urdu":
        return f"Asalam o alaikum. Mujhe {when} ko {where} mein {service} chahiye. Aap a sakte hain?"
    if intent.language == "roman_urdu":
        return f"Asalam o alaikum bhai. Mujhe {when} ko {where} mein {service} chahiye. Aa sakte ho?"
    return f"Hi, I need a {service} at {where}, {when}. Are you available?"


def _fallback_transcript(intent: Intent, ranked: RankedProvider) -> ConversationResult:
    """Quota-exhausted fallback: synthesize a plausible transcript from provider data.

    Used when the real LLM cannot run. Clearly marked in the offer notes.
    """
    p = ranked.provider
    low, high = p.price_range_pkr
    quoted = (low + high) // 2
    service = intent.service_type.replace("_", " ")

    if p.availability_tomorrow:
        time_phrase = "kal subah, inshallah" if intent.language in ("urdu", "roman_urdu") else "tomorrow morning"
        will_come = True
    elif p.availability_today:
        time_phrase = "aaj sham tak" if intent.language in ("urdu", "roman_urdu") else "later today"
        will_come = True
    else:
        time_phrase = "parsoo" if intent.language in ("urdu", "roman_urdu") else "the day after"
        will_come = False

    transcript = [
        TranscriptLine(speaker="customer", text=_initial_customer_message(intent)),
        TranscriptLine(
            speaker="provider",
            text=(
                f"Walaikum assalam. Haan, aa sakta hoon {time_phrase}."
                if intent.language in ("urdu", "roman_urdu")
                else f"Hi, yes I can come {time_phrase}."
            ),
        ),
        TranscriptLine(
            speaker="customer",
            text=(
                "Kitne paise lagein ge aur kitne baje pohnchein ge?"
                if intent.language in ("urdu", "roman_urdu")
                else "What will it cost and when exactly will you arrive?"
            ),
        ),
        TranscriptLine(
            speaker="provider",
            text=(
                f"PKR {quoted} ka kharcha hoga. {p.typical_eta_minutes} minute mein pohnch jaonga."
                if intent.language in ("urdu", "roman_urdu")
                else f"It will be PKR {quoted}, and I can arrive in about {p.typical_eta_minutes} minutes."
            ),
        ),
    ]
    offer = Offer(
        provider_id=p.id,
        will_come=will_come,
        eta_minutes=p.typical_eta_minutes,
        quoted_price_pkr=quoted,
        proposed_time=time_phrase,
        notes="[fallback transcript — Gemini quota exhausted; using deterministic synthesis from provider data]",
    )
    return ConversationResult(
        provider_id=p.id,
        provider_name=p.name,
        transcript=transcript,
        offer=offer,
    )


async def _run_one_conversation(
    intent: Intent,
    ranked: RankedProvider,
) -> ConversationResult:
    """Run one Customer<->Provider conversation, then summarize into an Offer."""
    provider = ranked.provider
    provider_system = build_provider_system_prompt(provider, intent)

    transcript: list[TranscriptLine] = []

    # Turn 1: customer opens
    opening = _initial_customer_message(intent)
    transcript.append(TranscriptLine(speaker="customer", text=opening))

    # Build the dialogue accumulator that the provider sees on each turn.
    # We feed the full conversation as a single user message each time, so the
    # provider has full context. Cheaper than session-based chat for this scale.
    def render_for_provider() -> str:
        lines = []
        for tl in transcript:
            who = "Customer" if tl.speaker == "customer" else provider.name
            lines.append(f"{who}: {tl.text}")
        lines.append(f"{provider.name}:")
        return "\n".join(lines)

    def render_for_customer() -> str:
        lines = []
        for tl in transcript:
            who = "You" if tl.speaker == "customer" else provider.name
            lines.append(f"{who}: {tl.text}")
        lines.append("You:")
        return "\n".join(lines)

    try:
        for turn in range(MAX_TURNS):
            # Provider replies
            provider_reply = await agenerate_text(
                provider_system,
                render_for_provider(),
                model_name=settings.gemini_model_intake,
                temperature=PROVIDER_TEMPERATURE,
                max_output_tokens=80,
            )
            provider_reply = provider_reply.strip().split("\n")[0]  # one-liner
            transcript.append(TranscriptLine(speaker="provider", text=provider_reply))

            # Customer follow-up (skip after the last turn — we already have provider's final reply)
            if turn < MAX_TURNS - 1:
                customer_followup = await agenerate_text(
                    CUSTOMER_AGENT_SYSTEM_PROMPT,
                    render_for_customer(),
                    model_name=settings.gemini_model_intake,
                    temperature=CUSTOMER_TEMPERATURE,
                    max_output_tokens=80,
                )
                customer_followup = customer_followup.strip().split("\n")[0]
                transcript.append(TranscriptLine(speaker="customer", text=customer_followup))
    except QuotaExhausted as exc:
        logger.warning("coordinator: quota exhausted for %s, using fallback", provider.id)
        return _fallback_transcript(intent, ranked)
    except Exception as exc:
        logger.warning("coordinator: conversation with %s failed: %s", provider.id, exc)
        # Fall back to whatever we got so far
        if not transcript or transcript[-1].speaker == "customer":
            transcript.append(
                TranscriptLine(speaker="provider", text="(no response — line dropped)")
            )

    # Summarize the transcript into a structured Offer.
    offer = await _extract_offer(provider.id, transcript, ranked)
    return ConversationResult(
        provider_id=provider.id,
        provider_name=provider.name,
        transcript=transcript,
        offer=offer,
    )


async def _extract_offer(
    provider_id: str,
    transcript: list[TranscriptLine],
    ranked: RankedProvider,
) -> Offer:
    """One LLM call to extract structured offer from the transcript."""
    dialogue = "\n".join(
        f"{'Customer' if t.speaker == 'customer' else ranked.provider.name}: {t.text}"
        for t in transcript
    )
    prompt = f"""Read this short WhatsApp conversation between a customer's assistant and a service provider.
Extract the provider's final commitment.

Output ONLY valid JSON with this exact shape:
{{
  "provider_id": "{provider_id}",
  "will_come": true | false,
  "eta_minutes": integer or null,
  "quoted_price_pkr": integer or null,
  "proposed_time": string or null,
  "notes": "short observation about tone or caveats"
}}

Rules:
- will_come=true ONLY if the provider clearly agreed.
- If a price was quoted as a range, use the lower number.
- If ETA was given in hours, convert to minutes.
- proposed_time is whatever timing the PROVIDER offered (may differ from what the customer asked).

CONVERSATION:
{dialogue}
"""
    try:
        raw = await agenerate_structured_json(
            prompt,
            model_name=settings.gemini_model_intake,
            temperature=0.1,
        )
        raw["provider_id"] = provider_id  # safety
        return Offer.model_validate(raw)
    except QuotaExhausted:
        logger.warning("coordinator: offer extraction quota-exhausted for %s, using heuristic", provider_id)
        return _heuristic_offer_from_transcript(provider_id, transcript, ranked)
    except Exception as exc:
        logger.warning("coordinator: offer extraction for %s failed: %s", provider_id, exc)
        return _heuristic_offer_from_transcript(provider_id, transcript, ranked)


def _heuristic_offer_from_transcript(
    provider_id: str,
    transcript: list[TranscriptLine],
    ranked: RankedProvider,
) -> Offer:
    """Regex-based offer extraction when LLM is unavailable.

    Looks for 'PKR X' / numbers + 'minutes' patterns in provider lines.
    """
    import re

    p = ranked.provider
    provider_text = " ".join(
        t.text for t in transcript if t.speaker == "provider"
    ).lower()

    # Price: find a number near "pkr"/"rs"/"rupees"
    price = None
    m = re.search(r"(?:pkr|rs\.?|rupees?)\s*([0-9][0-9,]{2,6})", provider_text)
    if m:
        try:
            price = int(m.group(1).replace(",", ""))
        except ValueError:
            pass
    if price is None:
        # Any number in plausible range
        for m2 in re.finditer(r"\b([0-9][0-9,]{2,6})\b", provider_text):
            try:
                n = int(m2.group(1).replace(",", ""))
                if 100 <= n <= 100000:
                    price = n
                    break
            except ValueError:
                pass

    # ETA: "in X minutes/hours" or "X minute"
    eta = None
    m = re.search(r"(\d+)\s*(?:minute|min)", provider_text)
    if m:
        eta = int(m.group(1))
    else:
        m = re.search(r"(\d+)\s*(?:hour|hr|ghante|ghanta)", provider_text)
        if m:
            eta = int(m.group(1)) * 60

    # Will-come: heuristic on positive words
    positive = any(w in provider_text for w in ["yes", "haan", "ji ", "jee ", "sure", "ok", "okay", "sakta", "sakte"])
    negative = any(w in provider_text for w in ["sorry", "can't", "cannot", "nahi", "nahin"])
    will_come = positive and not negative

    return Offer(
        provider_id=provider_id,
        will_come=will_come,
        eta_minutes=eta or p.typical_eta_minutes,
        quoted_price_pkr=price,
        proposed_time=None,
        notes="[offer extracted by regex fallback — LLM quota unavailable]",
    )


def _pick_winner(results: list[ConversationResult], intent: Intent) -> tuple[str | None, str]:
    """Pick best offer. Heuristic: prefer will_come=True, then lower price, then lower ETA."""
    committed = [r for r in results if r.offer.will_come]
    if not committed:
        return None, "No provider committed to coming."

    def sort_key(r: ConversationResult) -> tuple[int, int]:
        price = r.offer.quoted_price_pkr or 10**9
        eta = r.offer.eta_minutes or 10**9
        return (price, eta)

    winner = min(committed, key=sort_key)
    reasons: list[str] = []
    if winner.offer.quoted_price_pkr:
        reasons.append(f"price PKR {winner.offer.quoted_price_pkr}")
    if winner.offer.eta_minutes:
        reasons.append(f"ETA {winner.offer.eta_minutes}m")
    if winner.offer.proposed_time:
        reasons.append(f"time {winner.offer.proposed_time}")
    detail = ", ".join(reasons) if reasons else "first to commit"
    return winner.provider_id, f"{winner.provider_name} committed with {detail}."


# ---------- Public entrypoint ----------


async def _run_with_delay(intent: Intent, ranked: RankedProvider, delay_s: float) -> ConversationResult:
    if delay_s > 0:
        await asyncio.sleep(delay_s)
    return await _run_one_conversation(intent, ranked)


async def coordinate(
    intent: Intent,
    ranked: list[RankedProvider],
    session_id: str | None = None,
) -> CoordinationResult:
    if not ranked:
        return CoordinationResult(
            transcripts=[],
            recommended_provider_id=None,
            recommendation_reason="No providers to coordinate with.",
        )

    logger.info("coordinator: starting parallel negotiations with %d providers", len(ranked))
    start = time.perf_counter()
    # Groq (default provider) handles 30 RPM easily; staggering was a Gemini-free-tier
    # accommodation. Fire all three negotiations concurrently — total wall-time is
    # bounded by the slowest single conversation, not their sum.
    results = await asyncio.gather(
        *(_run_one_conversation(intent, r) for r in ranked),
        return_exceptions=False,
    )
    winner_id, reason = _pick_winner(results, intent)
    latency_ms = int((time.perf_counter() - start) * 1000)
    logger.info("coordinator: winner=%s reason=%s", winner_id, reason)
    if session_id:
        fallback_count = sum(
            1 for r in results if "[fallback transcript" in (r.offer.notes or "")
        )
        trace_store.append(
            session_id,
            "coordinator",
            (
                f"3 parallel negotiations; winner: "
                f"{next((r.provider_name for r in results if r.provider_id == winner_id), 'none')}"
            ),
            inputs={"providers": [r.provider.name for r in ranked]},
            outputs={
                "winner_id": winner_id,
                "winner_reason": reason,
                "offers": [
                    {
                        "provider_id": r.provider_id,
                        "provider_name": r.provider_name,
                        "will_come": r.offer.will_come,
                        "price_pkr": r.offer.quoted_price_pkr,
                        "eta_minutes": r.offer.eta_minutes,
                    }
                    for r in results
                ],
                "fallback_transcripts_used": fallback_count,
            },
            latency_ms=latency_ms,
            reasoning=(
                "Spawned 3 parallel async conversations. Each: Customer Agent ↔ Provider Persona (in-character LLM). "
                "Extracted price/ETA/commit into structured offers. Picked cheapest committed offer."
            ),
        )
    return CoordinationResult(
        transcripts=results,
        recommended_provider_id=winner_id,
        recommendation_reason=reason,
    )
