"""Intake Agent — parses raw user request into structured Intent.

Handles Urdu / Roman Urdu / English text. Returns Pydantic-validated Intent.
Voice support deferred (would accept audio bytes and use Gemini multimodal).
"""
from __future__ import annotations

import logging
import re
import time
from typing import Literal

from app.models.intent import Intent
from app.tools.gemini_client import QuotaExhausted, generate_structured_json
from app.tools.state import trace_store

logger = logging.getLogger(__name__)


SYSTEM_PROMPT = """You are the Intake Agent for Sahulat, a Pakistani service marketplace.

Your job: parse a customer's raw service request into structured fields.
The user writes in Urdu (Nastaliq), Roman Urdu (Urdu words in English letters, e.g. "mujhe plumber chahiye"), English, or a mix.
This is Urdu spoken/written in Pakistan — not Hindi. Pakistani neighborhoods (G-13, DHA, Gulberg, etc.) and prices in PKR.

Extract these fields and return ONLY valid JSON with this exact shape:

{
  "service_type": one of: "plumber" | "electrician" | "ac_technician" | "tutor" | "beautician" | "unknown",
  "location": string or null,        // neighborhood / city mentioned, e.g. "G-13" or "DHA Karachi"
  "time_hint": string or null,        // when, e.g. "tomorrow morning", "today", "urgent"
  "urgency": one of: "low" | "normal" | "high" | "emergency",
  "budget_hint_pkr": integer or null, // budget if mentioned, in PKR
  "language": one of: "urdu" | "roman_urdu" | "english" | "mixed",
  "raw_text": string                  // copy of the user's original message
}

Rules:
- If the user mentions "AC", "air conditioner", "AC technician", classify as ac_technician
- If user mentions "plumber", "nalka", "pipe", "leak", classify as plumber
- If user mentions "electrician", "bijli", "wiring", classify as electrician
- If user mentions "tutor", "teacher", "ustad", "academy", classify as tutor
- If user mentions "salon", "beautician", "makeup", "bridal", classify as beautician
- If unsure, use "unknown"
- Treat "kal" / "tomorrow" / "صبح" as time_hint
- Treat "jaldi" / "urgent" / "abhi" / "emergency" / "leak" → high or emergency urgency

USER MESSAGE:
"""


_URDU_RE = re.compile(r"[؀-ۿ]")
_ROMAN_URDU_HINTS = re.compile(
    r"\b(mujhe|chahiye|kal|aaj|abhi|bhai|nalka|pani|bijli|wala|wali|hai|kaam|paani|ghar|inshallah|jaldi|theek)\b",
    re.IGNORECASE,
)

_SERVICE_KEYWORDS: dict[str, list[str]] = {
    "ac_technician": ["ac ", "air condition", "a.c.", "split", "cooling"],
    "plumber": ["plumb", "leak", "pipe", "nalka", "paani", "pani", "tap", "faucet", "drain"],
    "electrician": ["electric", "bijli", "wiring", "fuse", "switch", "circuit"],
    "tutor": ["tutor", "teacher", "ustad", "academy", "math", "physics", "chem", "quran"],
    "beautician": ["salon", "beautic", "bridal", "makeup", "haircut", "facial"],
}

_LOCATION_RE = re.compile(
    r"(G-\d{1,2}|F-\d{1,2}|DHA|Gulberg|Gulshan|Clifton|North Nazimabad|Johar Town|Model Town|Saddar|Bahria Town|Blue Area|Satellite Town)",
    re.IGNORECASE,
)
_BUDGET_RE = re.compile(r"\b(?:budget|under|max)?\s*(?:pkr|rs\.?|rupees?)?\s*([0-9][0-9,]{2,5})", re.IGNORECASE)


def _heuristic_parse_intent(user_text: str) -> Intent:
    """Regex-based intent extraction. Used when Gemini quota is dead."""
    lower = user_text.lower()

    service: Literal[
        "plumber", "electrician", "ac_technician", "tutor", "beautician", "unknown"
    ] = "unknown"
    for svc, keys in _SERVICE_KEYWORDS.items():
        if any(k in lower for k in keys):
            service = svc  # type: ignore[assignment]
            break

    location_match = _LOCATION_RE.search(user_text)
    location = location_match.group(1) if location_match else None

    time_hint = None
    for hint in ("kal subah", "kal sham", "tomorrow morning", "tomorrow", "today", "abhi", "now", "kal"):
        if hint in lower:
            time_hint = hint
            break

    urgency: Literal["low", "normal", "high", "emergency"] = "normal"
    if any(w in lower for w in ("urgent", "emergency", "leak", "abhi", "jaldi", "asap")):
        urgency = "emergency" if "emergency" in lower or "leak" in lower else "high"

    budget = None
    bm = _BUDGET_RE.search(user_text)
    if bm:
        try:
            n = int(bm.group(1).replace(",", ""))
            if 100 <= n <= 100000:
                budget = n
        except ValueError:
            pass

    if _URDU_RE.search(user_text):
        lang: Literal["urdu", "roman_urdu", "english", "mixed"] = "urdu"
    elif _ROMAN_URDU_HINTS.search(user_text):
        lang = "roman_urdu"
    else:
        lang = "english"

    return Intent(
        service_type=service,
        location=location,
        time_hint=time_hint,
        urgency=urgency,
        budget_hint_pkr=budget,
        language=lang,
        raw_text=user_text,
    )


def parse_intent(user_text: str, session_id: str | None = None) -> Intent:
    """Extract structured Intent from raw user text.

    Tries Gemini first; falls back to regex when quota is dead.
    """
    prompt = SYSTEM_PROMPT + user_text.strip()
    logger.info("intake.parse_intent: input=%r", user_text[:200])

    start = time.perf_counter()
    used_fallback = False
    try:
        raw = generate_structured_json(prompt, temperature=0.1)
        raw.setdefault("raw_text", user_text)
        intent = Intent.model_validate(raw)
    except QuotaExhausted:
        logger.warning("intake: quota exhausted, using heuristic parse")
        intent = _heuristic_parse_intent(user_text)
        used_fallback = True
    except Exception as exc:
        logger.warning("intake: LLM failed (%s), using heuristic parse", exc)
        intent = _heuristic_parse_intent(user_text)
        used_fallback = True
    latency_ms = int((time.perf_counter() - start) * 1000)
    logger.info(
        "intake.parse_intent: parsed service=%s location=%s urgency=%s lang=%s",
        intent.service_type,
        intent.location,
        intent.urgency,
        intent.language,
    )
    if session_id:
        trace_store.append(
            session_id,
            "intake",
            f"Parsed: {intent.service_type} @ {intent.location or 'unspecified'}",
            inputs={"raw_text": user_text[:200]},
            outputs={
                "service_type": intent.service_type,
                "location": intent.location,
                "time_hint": intent.time_hint,
                "urgency": intent.urgency,
                "budget_hint_pkr": intent.budget_hint_pkr,
                "language": intent.language,
            },
            latency_ms=latency_ms,
            reasoning=(
                "Heuristic regex parse (Gemini quota exhausted)."
                if used_fallback
                else "Multimodal Gemini call with structured-output schema; mirrors user's language."
            ),
        )
    return intent
