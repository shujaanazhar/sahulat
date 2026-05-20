"""Sahulat FastAPI entry point.

Minimal MVP exposing /health and /intake. Other agents (Discovery, Ranking,
Coordinator, Booking, Follow-up, Manager) come in later iterations.
"""
from __future__ import annotations

import logging
import time
import traceback
import uuid

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from app.agents.booking import create_booking
from app.agents.coordinator import (
    ConversationResult,
    Offer,
    TranscriptLine,
    coordinate,
)
from app.agents.discovery import discover_candidates
from app.agents.intake import parse_intent
from app.agents.manager import run_agent
from app.agents.ranking import RankedProvider as RankedProviderInternal
from app.agents.ranking import rank_providers
from app.config import settings
from app.models.booking import Booking
from app.models.intent import Intent
from app.models.provider import Provider
from app.demo import build_demo_response
from app.tools.state import TraceEntry, booking_store, trace_store

logging.basicConfig(
    level=settings.log_level.upper(),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


app = FastAPI(title="Sahulat", version="0.1.0")

origins = [o.strip() for o in settings.cors_allowed_origins.split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins or ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount the WhatsApp webhook only when all three credentials are present.
if settings.whatsapp_enabled:
    from app.whatsapp.webhook import router as whatsapp_router  # noqa: E402

    app.include_router(whatsapp_router)
    logger.info("whatsapp adapter enabled at /whatsapp/webhook")
else:
    logger.info("whatsapp adapter disabled (WHATSAPP_* env vars not set)")


class HealthResponse(BaseModel):
    model_config = {"protected_namespaces": ()}

    status: str
    service: str
    version: str
    model_intake: str


class IntakeRequest(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    session_id: str | None = None


class IntakeResponse(BaseModel):
    session_id: str
    intent: Intent
    latency_ms: int


class FindProvidersRequest(BaseModel):
    intent: Intent
    session_id: str | None = None


class RankedProviderDTO(BaseModel):
    provider: Provider
    distance_km: float
    score: float
    reason: str


class FindProvidersResponse(BaseModel):
    session_id: str
    intent: Intent
    candidates_count: int
    ranked: list[RankedProviderDTO]
    latency_ms: int


class CoordinateRequest(BaseModel):
    intent: Intent
    ranked: list[RankedProviderDTO]
    session_id: str | None = None


class ConversationDTO(BaseModel):
    provider_id: str
    provider_name: str
    transcript: list[TranscriptLine]
    offer: Offer


class CoordinateResponse(BaseModel):
    session_id: str
    intent: Intent
    transcripts: list[ConversationDTO]
    recommended_provider_id: str | None
    recommendation_reason: str
    latency_ms: int


class BookRequest(BaseModel):
    intent: Intent
    ranked: list[RankedProviderDTO]
    transcripts: list[ConversationDTO]
    recommended_provider_id: str | None
    session_id: str | None = None


class BookResponse(BaseModel):
    session_id: str
    booking: Booking | None
    latency_ms: int


class TraceResponse(BaseModel):
    session_id: str
    entries: list[TraceEntry]


class BookingsResponse(BaseModel):
    bookings: list[Booking]


class RunAgentRequest(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    session_id: str | None = None


class RunAgentResponse(BaseModel):
    session_id: str
    intent: Intent | None
    ranked: list[RankedProviderDTO]
    transcripts: list[ConversationDTO]
    recommended_provider_id: str | None
    booking: Booking | None
    final_message: str | None
    steps_taken: int
    latency_ms: int


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(
        status="ok",
        service="sahulat-backend",
        version=app.version,
        model_intake=settings.gemini_model_intake,
    )


@app.post("/intake", response_model=IntakeResponse)
def intake(req: IntakeRequest) -> IntakeResponse:
    session_id = req.session_id or str(uuid.uuid4())
    start = time.perf_counter()
    try:
        intent = parse_intent(req.text, session_id=session_id)
    except Exception as exc:
        logger.error("intake failed: %s\n%s", exc, traceback.format_exc())
        raise HTTPException(status_code=502, detail=f"Intake agent failed: {exc}") from exc

    latency_ms = int((time.perf_counter() - start) * 1000)
    logger.info("intake ok session=%s latency_ms=%s", session_id, latency_ms)
    return IntakeResponse(session_id=session_id, intent=intent, latency_ms=latency_ms)


@app.post("/find-providers", response_model=FindProvidersResponse)
def find_providers(req: FindProvidersRequest) -> FindProvidersResponse:
    session_id = req.session_id or str(uuid.uuid4())
    start = time.perf_counter()
    try:
        candidates = discover_candidates(req.intent, session_id=session_id)
        ranked = rank_providers(req.intent, candidates, session_id=session_id)
    except Exception as exc:
        logger.error("find-providers failed: %s\n%s", exc, traceback.format_exc())
        raise HTTPException(
            status_code=502, detail=f"Provider matching failed: {exc}"
        ) from exc

    latency_ms = int((time.perf_counter() - start) * 1000)
    logger.info(
        "find-providers ok session=%s candidates=%d ranked=%d latency_ms=%s",
        session_id,
        len(candidates),
        len(ranked),
        latency_ms,
    )
    return FindProvidersResponse(
        session_id=session_id,
        intent=req.intent,
        candidates_count=len(candidates),
        ranked=[
            RankedProviderDTO(
                provider=r.provider,
                distance_km=r.distance_km,
                score=r.score,
                reason=r.reason,
            )
            for r in ranked
        ],
        latency_ms=latency_ms,
    )


@app.post("/coordinate", response_model=CoordinateResponse)
async def coordinate_endpoint(req: CoordinateRequest) -> CoordinateResponse:
    session_id = req.session_id or str(uuid.uuid4())
    start = time.perf_counter()
    try:
        ranked_internal = [
            RankedProviderInternal(
                provider=r.provider,
                distance_km=r.distance_km,
                score=r.score,
                reason=r.reason,
            )
            for r in req.ranked
        ]
        result = await coordinate(req.intent, ranked_internal, session_id=session_id)
    except Exception as exc:
        logger.error("coordinate failed: %s\n%s", exc, traceback.format_exc())
        raise HTTPException(
            status_code=502, detail=f"Coordination failed: {exc}"
        ) from exc

    latency_ms = int((time.perf_counter() - start) * 1000)
    logger.info(
        "coordinate ok session=%s transcripts=%d winner=%s latency_ms=%s",
        session_id,
        len(result.transcripts),
        result.recommended_provider_id,
        latency_ms,
    )
    return CoordinateResponse(
        session_id=session_id,
        intent=req.intent,
        transcripts=[
            ConversationDTO(
                provider_id=c.provider_id,
                provider_name=c.provider_name,
                transcript=c.transcript,
                offer=c.offer,
            )
            for c in result.transcripts
        ],
        recommended_provider_id=result.recommended_provider_id,
        recommendation_reason=result.recommendation_reason,
        latency_ms=latency_ms,
    )


@app.post("/book", response_model=BookResponse)
def book(req: BookRequest) -> BookResponse:
    session_id = req.session_id or str(uuid.uuid4())
    start = time.perf_counter()
    try:
        ranked_internal = [
            RankedProviderInternal(
                provider=r.provider,
                distance_km=r.distance_km,
                score=r.score,
                reason=r.reason,
            )
            for r in req.ranked
        ]
        transcripts_internal = [
            ConversationResult(
                provider_id=c.provider_id,
                provider_name=c.provider_name,
                transcript=c.transcript,
                offer=c.offer,
            )
            for c in req.transcripts
        ]
        booking = create_booking(
            session_id=session_id,
            intent=req.intent,
            ranked=ranked_internal,
            coordinator_result_transcripts=transcripts_internal,
            recommended_provider_id=req.recommended_provider_id,
        )
    except Exception as exc:
        logger.error("book failed: %s\n%s", exc, traceback.format_exc())
        raise HTTPException(status_code=502, detail=f"Booking failed: {exc}") from exc

    latency_ms = int((time.perf_counter() - start) * 1000)
    logger.info(
        "book ok session=%s booking_id=%s latency_ms=%s",
        session_id,
        booking.booking_id if booking else None,
        latency_ms,
    )
    return BookResponse(session_id=session_id, booking=booking, latency_ms=latency_ms)


@app.get("/trace/{session_id}", response_model=TraceResponse)
def get_trace(session_id: str) -> TraceResponse:
    entries = trace_store.get(session_id)
    return TraceResponse(session_id=session_id, entries=entries)


@app.get("/bookings", response_model=BookingsResponse)
def get_recent_bookings(limit: int = 20) -> BookingsResponse:
    return BookingsResponse(bookings=booking_store.recent(limit=limit))


@app.get("/dump-session/{session_id}")
def dump_session(session_id: str) -> dict[str, object]:
    """One-shot bundle of trace + bookings for a session.

    Used as the 'Agent Trace / Logs' submission artifact (downloadable JSON).
    """
    from datetime import datetime as _dt

    entries = trace_store.get(session_id)
    sess_bookings = [b for b in booking_store.recent(limit=200) if b.session_id == session_id]
    return {
        "_meta": {
            "session_id": session_id,
            "exported_at": _dt.utcnow().isoformat() + "Z",
            "schema_version": 1,
            "purpose": "Sahulat hackathon submission artifact.",
        },
        "trace": [e.model_dump() for e in entries],
        "bookings": [b.model_dump() for b in sess_bookings],
        "summary": {
            "trace_entries": len(entries),
            "agents_invoked": sorted({e.agent for e in entries}),
            "booking_count": len(sess_bookings),
        },
    }


@app.post("/demo", response_model=RunAgentResponse)
def demo_endpoint(req: RunAgentRequest) -> RunAgentResponse:
    """Canned happy-path response — zero LLM calls.

    Use this for the demo video when Gemini quota is exhausted.
    The mobile app's 'Demo mode' toggle hits this endpoint.
    """
    payload = build_demo_response(req.text, req.session_id)
    return RunAgentResponse(**payload)


@app.post("/run-agent", response_model=RunAgentResponse)
async def run_agent_endpoint(req: RunAgentRequest) -> RunAgentResponse:
    """Autonomous orchestration via Manager Agent.

    Takes raw user text, runs the full pipeline (Manager decides each next step),
    returns final state + everything the UI needs to render every artifact.
    """
    session_id = req.session_id or str(uuid.uuid4())
    start = time.perf_counter()
    try:
        state = await run_agent(req.text, session_id)
    except Exception as exc:
        logger.error("run-agent failed: %s\n%s", exc, traceback.format_exc())
        raise HTTPException(status_code=502, detail=f"Manager Agent failed: {exc}") from exc

    latency_ms = int((time.perf_counter() - start) * 1000)
    logger.info(
        "run-agent ok session=%s steps=%d booking=%s latency_ms=%s",
        session_id,
        state.steps_taken,
        bool(state.booking),
        latency_ms,
    )
    return RunAgentResponse(
        session_id=session_id,
        intent=state.intent,
        ranked=[
            RankedProviderDTO(
                provider=r.provider,
                distance_km=r.distance_km,
                score=r.score,
                reason=r.reason,
            )
            for r in state.ranked
        ],
        transcripts=[
            ConversationDTO(
                provider_id=c.provider_id,
                provider_name=c.provider_name,
                transcript=c.transcript,
                offer=c.offer,
            )
            for c in state.transcripts
        ],
        recommended_provider_id=state.recommended_provider_id,
        booking=state.booking,
        final_message=state.final_message,
        steps_taken=state.steps_taken,
        latency_ms=latency_ms,
    )
