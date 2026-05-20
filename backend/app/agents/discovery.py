"""Discovery Agent — finds candidate providers matching intent.

Pure Python filter (no LLM call) to save credits. Filters by service_type,
sorts by distance from resolved intent location, returns top N candidates.
"""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass

from app.models.intent import Intent
from app.models.provider import Provider
from app.tools.directory import load_providers, resolve_location_to_latlng
from app.tools.distance import haversine_km
from app.tools.state import trace_store

logger = logging.getLogger(__name__)

MAX_RADIUS_KM = 25.0
MAX_CANDIDATES = 10
# Sentinel used when user gave no parsable location. Large finite value keeps
# semantics ("this is far / unknown") while staying JSON-serializable —
# float("inf") would crash json.dumps in the API layer. See ranking._numeric_score.
UNKNOWN_DISTANCE_KM = 999.0


@dataclass
class DiscoveredProvider:
    provider: Provider
    distance_km: float


def discover_candidates(
    intent: Intent, session_id: str | None = None
) -> list[DiscoveredProvider]:
    """Return up to MAX_CANDIDATES providers matching intent.service_type, sorted by distance."""
    start = time.perf_counter()
    providers = load_providers()

    # Filter by service
    candidates = [p for p in providers if p.service == intent.service_type]
    if not candidates:
        logger.info("discovery: no providers for service=%s", intent.service_type)
        return []

    # Resolve user location to centroid; fall back to all candidates with distance=inf
    origin = resolve_location_to_latlng(intent.location) if intent.location else None
    if origin is None:
        logger.info(
            "discovery: could not resolve location=%r; returning by rating",
            intent.location,
        )
        scored = [
            DiscoveredProvider(provider=p, distance_km=UNKNOWN_DISTANCE_KM)
            for p in candidates
        ]
        scored.sort(key=lambda x: -x.provider.rating)
        return scored[:MAX_CANDIDATES]

    # Compute distances and filter by radius
    scored: list[DiscoveredProvider] = []
    for p in candidates:
        d = haversine_km(origin[0], origin[1], p.lat, p.lng)
        if d <= MAX_RADIUS_KM:
            scored.append(DiscoveredProvider(provider=p, distance_km=d))

    # If nothing within radius, relax: return all candidates by distance
    if not scored:
        logger.info(
            "discovery: no providers within %.1fkm; relaxing radius",
            MAX_RADIUS_KM,
        )
        for p in candidates:
            d = haversine_km(origin[0], origin[1], p.lat, p.lng)
            scored.append(DiscoveredProvider(provider=p, distance_km=d))

    scored.sort(key=lambda x: x.distance_km)
    out = scored[:MAX_CANDIDATES]
    latency_ms = int((time.perf_counter() - start) * 1000)
    logger.info(
        "discovery: service=%s location=%s found=%d top=%s",
        intent.service_type,
        intent.location,
        len(out),
        [(s.provider.id, round(s.distance_km, 2)) for s in out[:3]],
    )
    if session_id:
        trace_store.append(
            session_id,
            "discovery",
            f"Found {len(out)} candidates within {MAX_RADIUS_KM}km of {intent.location or 'origin'}",
            inputs={"service_type": intent.service_type, "location": intent.location},
            outputs={
                "candidates_count": len(out),
                "top": [
                    {"id": s.provider.id, "name": s.provider.name, "distance_km": round(s.distance_km, 2)}
                    for s in out[:5]
                ],
            },
            latency_ms=latency_ms,
            reasoning="Pure Python filter (no LLM): match service_type + haversine distance from resolved location.",
        )
    return out
