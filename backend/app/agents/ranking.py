"""Ranking Agent — scores discovered providers and returns top 3 with reasons.

Two phases:
1. Deterministic numeric score (distance/rating/availability/price-fit)
2. One LLM call to generate brief human-readable reason per pick
"""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass

from pydantic import BaseModel, Field

from app.agents.discovery import UNKNOWN_DISTANCE_KM, DiscoveredProvider
from app.config import settings
from app.models.intent import Intent
from app.models.provider import Provider
from app.tools.gemini_client import generate_structured_json
from app.tools.state import trace_store

logger = logging.getLogger(__name__)

TOP_N = 3
MAX_PLAUSIBLE_DISTANCE_KM = 25.0


class RankedReason(BaseModel):
    provider_id: str
    reason: str = Field(description="One-sentence reason this provider is a good pick")


@dataclass
class RankedProvider:
    provider: Provider
    distance_km: float
    score: float
    reason: str


def _availability_score(p: Provider, time_hint: str | None) -> float:
    """0.0..1.0 — higher if provider is available when user wants service."""
    if time_hint is None:
        # Default: prefer today, then tomorrow
        if p.availability_today:
            return 1.0
        if p.availability_tomorrow:
            return 0.6
        return 0.0

    hint = time_hint.lower()
    wants_today = any(t in hint for t in ["today", "abhi", "now", "urgent", "asap", "right now"])
    wants_tomorrow = any(t in hint for t in ["tomorrow", "kal"])

    if wants_today:
        return 1.0 if p.availability_today else (0.3 if p.availability_tomorrow else 0.0)
    if wants_tomorrow:
        return 1.0 if p.availability_tomorrow else (0.3 if p.availability_today else 0.0)
    # Unspecified -> default
    if p.availability_today:
        return 1.0
    if p.availability_tomorrow:
        return 0.6
    return 0.0


def _price_fit_score(p: Provider, budget_hint_pkr: int | None) -> float:
    """0.0..1.0 — higher if provider's price range fits user budget."""
    low, high = p.price_range_pkr
    midpoint = (low + high) / 2.0
    if budget_hint_pkr is None:
        # Without a budget, cheaper is mildly preferred but not dominant
        # Normalize midpoint vs typical 1500 PKR -> score in [0.2, 1.0]
        return max(0.2, min(1.0, 1500.0 / max(midpoint, 500.0)))
    # With budget: full credit if low <= budget; degrade if low > budget
    if low <= budget_hint_pkr:
        return 1.0
    overshoot = (low - budget_hint_pkr) / max(budget_hint_pkr, 1)
    return max(0.0, 1.0 - overshoot)


def _numeric_score(dp: DiscoveredProvider, intent: Intent) -> float:
    p = dp.provider
    # Distance: 1.0 at 0km, 0.0 at MAX_PLAUSIBLE_DISTANCE_KM.
    # Discovery uses UNKNOWN_DISTANCE_KM (999.0) as a JSON-safe sentinel when the
    # user gave no parsable location — treat that as zero distance-credit so we
    # fall back to rating/availability/price for ordering.
    if dp.distance_km >= UNKNOWN_DISTANCE_KM:
        dist_score = 0.0
    else:
        dist_score = max(0.0, 1.0 - dp.distance_km / MAX_PLAUSIBLE_DISTANCE_KM)
    rating_score = p.rating / 5.0
    avail = _availability_score(p, intent.time_hint)
    price = _price_fit_score(p, intent.budget_hint_pkr)

    # Weights from plan: distance 0.4, rating 0.3, availability 0.2, price 0.1
    return 0.4 * dist_score + 0.3 * rating_score + 0.2 * avail + 0.1 * price


def _build_reason_prompt(intent: Intent, top3: list[DiscoveredProvider]) -> str:
    lines = [
        "You are the Ranking Agent for Sahulat (Pakistani service marketplace).",
        "Given the user's request and the top 3 candidate providers, write ONE short reason per provider",
        "(max 18 words) explaining why this provider is a good pick for THIS user.",
        "Mention concrete facts (distance, rating, availability, language match, price).",
        "Output ONLY valid JSON with this exact shape:",
        '{"reasons": [{"provider_id": "P001", "reason": "..."}, ...]}',
        "",
        f"USER REQUEST: {intent.raw_text!r}",
        f"  service: {intent.service_type}, location: {intent.location}, "
        f"time: {intent.time_hint}, urgency: {intent.urgency}, "
        f"budget_pkr: {intent.budget_hint_pkr}, language: {intent.language}",
        "",
        "CANDIDATES:",
    ]
    for dp in top3:
        p = dp.provider
        lines.append(
            f"- {p.id}: {p.name} | {p.service} | rating={p.rating} | "
            f"distance={dp.distance_km:.1f}km | price_pkr={p.price_range_pkr[0]}-{p.price_range_pkr[1]} | "
            f"available_today={p.availability_today} | available_tomorrow={p.availability_tomorrow} | "
            f"languages={','.join(p.languages_spoken)} | eta_min={p.typical_eta_minutes} | "
            f"experience={p.years_experience}y"
        )
    return "\n".join(lines)


def rank_providers(
    intent: Intent,
    candidates: list[DiscoveredProvider],
    session_id: str | None = None,
) -> list[RankedProvider]:
    if not candidates:
        if session_id:
            trace_store.append(
                session_id,
                "ranking",
                "Nothing to rank — no candidates",
                inputs={"candidates_count": 0},
                outputs={"ranked_count": 0},
                latency_ms=0,
            )
        return []

    start = time.perf_counter()
    # Phase 1: numeric scoring + take top N
    scored = sorted(candidates, key=lambda c: -_numeric_score(c, intent))
    top = scored[:TOP_N]
    score_map = {c.provider.id: _numeric_score(c, intent) for c in top}

    # Phase 2: single LLM call for reasons (saves credits vs N calls)
    prompt = _build_reason_prompt(intent, top)
    reasons_by_id: dict[str, str] = {}
    try:
        raw = generate_structured_json(
            prompt,
            model_name=settings.gemini_model_intake,  # 2.5 flash; could swap to flash-lite later
            temperature=0.3,
        )
        for r in raw.get("reasons", []):
            if isinstance(r, dict) and "provider_id" in r and "reason" in r:
                reasons_by_id[r["provider_id"]] = r["reason"].strip()
    except Exception as exc:
        logger.warning("ranking: LLM reason generation failed: %s", exc)

    out = [
        RankedProvider(
            provider=dp.provider,
            distance_km=dp.distance_km,
            score=score_map[dp.provider.id],
            reason=reasons_by_id.get(
                dp.provider.id,
                f"Rated {dp.provider.rating}, {dp.distance_km:.1f}km away.",
            ),
        )
        for dp in top
    ]
    latency_ms = int((time.perf_counter() - start) * 1000)
    logger.info(
        "ranking: top picks: %s",
        [(r.provider.id, round(r.score, 3)) for r in out],
    )
    if session_id:
        trace_store.append(
            session_id,
            "ranking",
            f"Ranked top {len(out)}: {', '.join(r.provider.name for r in out)}",
            inputs={"candidates_count": len(candidates)},
            outputs={
                "ranked": [
                    {
                        "id": r.provider.id,
                        "name": r.provider.name,
                        "score": round(r.score, 3),
                        "distance_km": round(r.distance_km, 2),
                        "reason": r.reason,
                    }
                    for r in out
                ],
            },
            latency_ms=latency_ms,
            reasoning=(
                "Weights: distance×0.4 + rating×0.3 + availability×0.2 + price-fit×0.1. "
                "One LLM call generates per-pick reasons."
            ),
        )
    return out
