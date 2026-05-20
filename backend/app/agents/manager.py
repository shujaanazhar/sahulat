"""Manager Agent — autonomous orchestrator.

Given a user request, the Manager Agent decides which worker agent to call next.
It receives the full conversation state and outputs a Decision {action, reasoning}.
The orchestrator (`run_agent`) loops: ask Manager → execute action → append result → ask Manager again.

Safety cap: MAX_STEPS prevents infinite loops.
Fallback: when LLM quota is dead, falls back to a deterministic state-machine
that runs intake → find_providers → coordinate → book → followup → done.

This is the piece that makes the system feel genuinely agentic vs hardcoded:
the Manager can decide to skip steps (e.g. if intake yields service_type=unknown,
ask the user to clarify instead of charging into discovery).
"""
from __future__ import annotations

import json
import logging
import time
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.agents.booking import create_booking
from app.agents.coordinator import ConversationResult, coordinate
from app.agents.discovery import discover_candidates
from app.agents.intake import parse_intent
from app.agents.ranking import RankedProvider, rank_providers
from app.config import settings
from app.models.booking import Booking
from app.models.intent import Intent
from app.tools.gemini_client import QuotaExhausted, generate_text
from app.tools.state import trace_store

logger = logging.getLogger(__name__)

MAX_STEPS = 8

ActionName = Literal[
    "parse_intent",
    "find_providers",
    "coordinate",
    "book",
    "ask_user",
    "done",
]


class ManagerDecision(BaseModel):
    """One planning step from the Manager."""

    action: ActionName
    reasoning: str = Field(description="Why this action was chosen, given current state.")
    message_to_user: str | None = Field(
        default=None,
        description="When action='ask_user' or 'done', the message to show the user.",
    )


class AgentRunResult(BaseModel):
    """Final state after the Manager loop ends."""

    session_id: str
    intent: Intent | None
    ranked: list[RankedProvider] = Field(default_factory=list)
    transcripts: list[ConversationResult] = Field(default_factory=list)
    recommended_provider_id: str | None = None
    booking: Booking | None = None
    final_message: str | None = None
    steps_taken: int = 0

    class Config:
        arbitrary_types_allowed = True


_MANAGER_SYSTEM_PROMPT = """You are the Manager Agent in Sahulat — a Pakistani service marketplace.
You decide which worker agent to call next, given the current pipeline state.

The pipeline progresses through these EXCLUSIVE states. Pick the action matching the CURRENT state, then output JSON. Do not repeat any action.

STATE → REQUIRED ACTION
1. has_intent=false                            → "parse_intent"
2. has_intent=true AND service_type="unknown"  → "ask_user" (with message to clarify)
3. has_intent=true AND ranked_count=0          → "find_providers"
4. ranked_count>0 AND transcripts_count=0      → "coordinate"
5. transcripts_count>0 AND recommended_provider_id is null → "done" (no provider committed)
6. recommended_provider_id is not null AND has_booking=false → "book"
7. has_booking=true                            → "done"

Output ONLY valid JSON, no markdown:
{
  "action": "parse_intent" | "find_providers" | "coordinate" | "book" | "ask_user" | "done",
  "reasoning": "short sentence referencing the state flag that triggered this action",
  "message_to_user": "only when action is ask_user or done, otherwise null"
}
"""


def _state_summary(state: AgentRunResult, user_text: str) -> str:
    """Compact, JSON-style state summary the Manager sees each step."""
    return json.dumps(
        {
            "user_text": user_text[:200],
            "has_intent": state.intent is not None,
            "intent": (
                {
                    "service_type": state.intent.service_type,
                    "location": state.intent.location,
                    "time_hint": state.intent.time_hint,
                    "language": state.intent.language,
                }
                if state.intent
                else None
            ),
            "ranked_count": len(state.ranked),
            "transcripts_count": len(state.transcripts),
            "recommended_provider_id": state.recommended_provider_id,
            "has_booking": state.booking is not None,
        },
        indent=2,
    )


def _deterministic_decision(state: AgentRunResult) -> ManagerDecision:
    """Fallback policy when LLM quota is dead — runs the obvious pipeline order."""
    if state.intent is None:
        return ManagerDecision(action="parse_intent", reasoning="No intent yet; run Intake Agent.")
    if state.intent.service_type == "unknown":
        return ManagerDecision(
            action="ask_user",
            reasoning="Intake could not classify the service.",
            message_to_user="I couldn't tell what service you need. Could you say it more specifically?",
        )
    if not state.ranked:
        return ManagerDecision(
            action="find_providers", reasoning="Have intent; need providers."
        )
    if len(state.ranked) == 0:
        return ManagerDecision(
            action="ask_user",
            reasoning="No providers matched.",
            message_to_user="No providers found nearby. Try a different location or service?",
        )
    if not state.transcripts:
        return ManagerDecision(
            action="coordinate",
            reasoning="Have ranked providers; negotiate with them.",
        )
    if not state.booking and state.recommended_provider_id:
        return ManagerDecision(
            action="book",
            reasoning="A provider committed; book it.",
        )
    if not state.booking and not state.recommended_provider_id:
        return ManagerDecision(
            action="done",
            reasoning="Coordinator found no commitment.",
            message_to_user="No provider could commit. Please try a different time or service.",
        )
    return ManagerDecision(
        action="done",
        reasoning="Booking is created; pipeline complete.",
        message_to_user="Done — your booking is confirmed.",
    )


def _llm_decide(state: AgentRunResult, user_text: str) -> ManagerDecision:
    """Ask Gemini to pick the next action. Falls back on QuotaExhausted/parse-error."""
    prompt = (
        f"CURRENT STATE:\n{_state_summary(state, user_text)}\n\n"
        f"What is the next action?"
    )
    try:
        raw = generate_text(
            _MANAGER_SYSTEM_PROMPT,
            prompt,
            model_name=settings.gemini_model_intake,
            temperature=0.1,
            max_output_tokens=200,
        )
    except QuotaExhausted:
        logger.warning("manager: quota exhausted, using deterministic policy")
        return _deterministic_decision(state)
    except Exception as exc:
        logger.warning("manager: LLM failed (%s), using deterministic policy", exc)
        return _deterministic_decision(state)

    text = raw.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.lower().startswith("json"):
            text = text[4:].strip()
    try:
        parsed = json.loads(text)
        return ManagerDecision.model_validate(parsed)
    except Exception as exc:
        logger.warning(
            "manager: could not parse decision (%s); raw=%r; falling back", exc, text[:200]
        )
        return _deterministic_decision(state)


# ---------- Action handlers ----------


async def _do_parse_intent(state: AgentRunResult, user_text: str) -> None:
    state.intent = parse_intent(user_text, session_id=state.session_id)


async def _do_find_providers(state: AgentRunResult) -> None:
    assert state.intent is not None
    candidates = discover_candidates(state.intent, session_id=state.session_id)
    state.ranked = rank_providers(state.intent, candidates, session_id=state.session_id)


async def _do_coordinate(state: AgentRunResult) -> None:
    assert state.intent is not None
    result = await coordinate(state.intent, state.ranked, session_id=state.session_id)
    state.transcripts = result.transcripts
    state.recommended_provider_id = result.recommended_provider_id


async def _do_book(state: AgentRunResult) -> None:
    assert state.intent is not None
    state.booking = create_booking(
        session_id=state.session_id,
        intent=state.intent,
        ranked=state.ranked,
        coordinator_result_transcripts=state.transcripts,
        recommended_provider_id=state.recommended_provider_id,
    )


# ---------- Public entrypoint ----------


def _is_redundant(action: str, state: AgentRunResult) -> bool:
    """Return True if `action` would be a no-op or step backwards from current state."""
    if action == "parse_intent" and state.intent is not None:
        return True
    if action == "find_providers" and state.ranked:
        return True
    if action == "coordinate" and state.transcripts:
        return True
    if action == "book" and state.booking is not None:
        return True
    return False


async def run_agent(user_text: str, session_id: str) -> AgentRunResult:
    """Top-level autonomous loop.

    Calls the Manager Agent to pick each next step; executes; repeats until 'done'
    or 'ask_user' or MAX_STEPS reached.
    """
    state = AgentRunResult(session_id=session_id, intent=None)
    steps = 0

    while steps < MAX_STEPS:
        steps += 1
        step_start = time.perf_counter()
        decision = _llm_decide(state, user_text)
        latency_ms = int((time.perf_counter() - step_start) * 1000)

        # Defensive guard: if the Manager LLM picks an action that's already been
        # accomplished given the current state (e.g. find_providers when ranked
        # is non-empty), override with the deterministic state-machine. Prevents
        # infinite loops if the LLM ignores the state→action mapping in its prompt.
        if _is_redundant(decision.action, state):
            corrected = _deterministic_decision(state)
            logger.warning(
                "manager: LLM picked redundant action %s; overriding with %s",
                decision.action, corrected.action,
            )
            decision = corrected

        trace_store.append(
            session_id,
            "manager",
            f"Decision #{steps}: {decision.action}",
            inputs={"state_summary": json.loads(_state_summary(state, user_text))},
            outputs={
                "action": decision.action,
                "message_to_user": decision.message_to_user,
            },
            latency_ms=latency_ms,
            reasoning=decision.reasoning,
        )

        action = decision.action
        if action == "parse_intent":
            await _do_parse_intent(state, user_text)
        elif action == "find_providers":
            await _do_find_providers(state)
        elif action == "coordinate":
            await _do_coordinate(state)
        elif action == "book":
            await _do_book(state)
        elif action == "ask_user":
            state.final_message = decision.message_to_user
            break
        elif action == "done":
            state.final_message = decision.message_to_user
            break

    state.steps_taken = steps
    logger.info(
        "manager.run_agent: completed session=%s steps=%d booking=%s",
        session_id[:8],
        steps,
        bool(state.booking),
    )
    return state
