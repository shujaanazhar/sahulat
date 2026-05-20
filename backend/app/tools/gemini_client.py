"""LLM client with provider dispatch.

Despite the module name (kept for backward-compat with existing agent imports),
this dispatches between **Groq** and **Gemini** based on `settings.llm_provider`.

Provider abstraction:
- Both backends expose the same public surface: `generate_text`,
  `generate_structured_json`, async wrappers, `QuotaExhausted` exception.
- Agents pass Gemini model names (e.g. `gemini-2.5-flash`); when the active
  provider is Groq, we map those names to the equivalent Groq model.

Why keep the old module name?
- Touching every agent import is unnecessary risk on submission day.
- The semantics are identical from the caller's perspective.
"""
from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

from app.config import settings

logger = logging.getLogger(__name__)


# --------------------------------------------------------------------------- #
# Public exception
# --------------------------------------------------------------------------- #


class QuotaExhausted(Exception):
    """Raised when the active provider's quota cannot be retried within budget."""


# --------------------------------------------------------------------------- #
# Lazy SDK initialisation
# --------------------------------------------------------------------------- #


_genai = None
_groq_client = None


def _get_gemini():
    global _genai
    if _genai is None:
        import google.generativeai as genai

        genai.configure(api_key=settings.gemini_api_key)
        _genai = genai
    return _genai


def _get_groq():
    global _groq_client
    if _groq_client is None:
        from groq import Groq

        if not settings.groq_api_key:
            raise RuntimeError("GROQ_API_KEY is empty but llm_provider=groq")
        _groq_client = Groq(api_key=settings.groq_api_key)
    return _groq_client


# --------------------------------------------------------------------------- #
# Model name translation (Gemini → Groq)
# --------------------------------------------------------------------------- #


# Gemini model names that agents pass in → role they represent.
# We resolve each to the equivalent Groq model from settings.
_GEMINI_TO_ROLE = {
    "gemini-2.5-flash": "intake",  # multimodal-capable; main role is intake
    "gemini-2.5-flash-lite": "discovery",  # cheap structured-output role
    "gemini-3-pro-preview": "manager",  # planning role
}


def _resolve_groq_model(gemini_model_name: str | None) -> str:
    if not gemini_model_name:
        return settings.groq_model_intake
    role = _GEMINI_TO_ROLE.get(gemini_model_name)
    if role is None:
        return settings.groq_model_intake
    return {
        "intake": settings.groq_model_intake,
        "discovery": settings.groq_model_discovery,
        "ranking": settings.groq_model_ranking,
        "coordinator": settings.groq_model_coordinator,
        "booking": settings.groq_model_booking,
        "followup": settings.groq_model_followup,
        "manager": settings.groq_model_manager,
    }[role]


# --------------------------------------------------------------------------- #
# Retry helper (shared)
# --------------------------------------------------------------------------- #


def _is_quota_error(exc: Exception) -> bool:
    msg = str(exc)
    type_name = type(exc).__name__
    if "429" in msg:
        return True
    if "ResourceExhausted" in type_name or "RateLimitError" in type_name:
        return True
    if "rate_limit" in msg.lower() or "quota" in msg.lower():
        return True
    return False


def _retry_on_quota(call, *, max_retries: int = 2, max_total_wait_s: float = 6.0) -> Any:
    """Call a zero-arg function; on 429/rate-limit, retry briefly then give up."""
    import time as _time

    waited = 0.0
    for attempt in range(max_retries):
        try:
            return call()
        except Exception as exc:
            if not _is_quota_error(exc):
                raise
            delay = min(max_total_wait_s - waited, 3.0 * (attempt + 1))
            if delay <= 0:
                raise QuotaExhausted(str(exc)) from exc
            logger.warning(
                "rate-limit, retry %d/%d after %.1fs (waited %.1fs)",
                attempt + 1, max_retries, delay, waited,
            )
            _time.sleep(delay)
            waited += delay
    try:
        return call()
    except Exception as exc:
        if _is_quota_error(exc):
            raise QuotaExhausted(str(exc)) from exc
        raise


# --------------------------------------------------------------------------- #
# Gemini implementation
# --------------------------------------------------------------------------- #


def _gemini_generate_structured_json(
    prompt: str,
    *,
    model_name: str | None,
    response_schema: dict[str, Any] | None,
    temperature: float,
) -> dict[str, Any]:
    genai = _get_gemini()
    model = genai.GenerativeModel(model_name or settings.gemini_model_intake)
    generation_config: dict[str, Any] = {
        "temperature": temperature,
        "response_mime_type": "application/json",
    }
    if response_schema is not None:
        generation_config["response_schema"] = response_schema

    def _call():
        r = model.generate_content(prompt, generation_config=generation_config)
        return (r.text or "").strip()

    text = _retry_on_quota(_call)
    return _parse_json(text)


def _gemini_generate_text(
    system_instruction: str,
    user_message: str,
    *,
    model_name: str | None,
    temperature: float,
    max_output_tokens: int,
) -> str:
    genai = _get_gemini()
    model = genai.GenerativeModel(
        model_name or settings.gemini_model_intake,
        system_instruction=system_instruction,
    )

    def _call():
        response = model.generate_content(
            user_message,
            generation_config={
                "temperature": temperature,
                "max_output_tokens": max_output_tokens,
            },
        )
        return (response.text or "").strip()

    return _retry_on_quota(_call)


# --------------------------------------------------------------------------- #
# Groq implementation
# --------------------------------------------------------------------------- #


def _groq_generate_structured_json(
    prompt: str,
    *,
    model_name: str | None,
    response_schema: dict[str, Any] | None,
    temperature: float,
) -> dict[str, Any]:
    client = _get_groq()
    groq_model = _resolve_groq_model(model_name)

    # Groq doesn't have Gemini's response_schema feature. Instead, append a
    # strict JSON-only instruction and use the response_format json_object.
    system = (
        "You output ONLY valid JSON. No prose, no markdown fences, no comments."
    )
    user = prompt
    if response_schema is not None:
        user = (
            f"{prompt}\n\nResponse MUST be valid JSON matching this schema:\n"
            f"{json.dumps(response_schema)}"
        )

    def _call():
        resp = client.chat.completions.create(
            model=groq_model,
            temperature=temperature,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        )
        return (resp.choices[0].message.content or "").strip()

    text = _retry_on_quota(_call)
    return _parse_json(text)


def _groq_generate_text(
    system_instruction: str,
    user_message: str,
    *,
    model_name: str | None,
    temperature: float,
    max_output_tokens: int,
) -> str:
    client = _get_groq()
    groq_model = _resolve_groq_model(model_name)

    def _call():
        resp = client.chat.completions.create(
            model=groq_model,
            temperature=temperature,
            max_tokens=max_output_tokens,
            messages=[
                {"role": "system", "content": system_instruction},
                {"role": "user", "content": user_message},
            ],
        )
        return (resp.choices[0].message.content or "").strip()

    return _retry_on_quota(_call)


# --------------------------------------------------------------------------- #
# Shared JSON parser
# --------------------------------------------------------------------------- #


def _parse_json(text: str) -> dict[str, Any]:
    text = text.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.lower().startswith("json"):
            text = text[4:].strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        logger.error("Failed to parse JSON response: %s\nRaw: %s", exc, text[:500])
        raise


# --------------------------------------------------------------------------- #
# Public API — provider dispatch
# --------------------------------------------------------------------------- #


def _provider() -> str:
    return (settings.llm_provider or "gemini").lower()


def generate_structured_json(
    prompt: str,
    *,
    model_name: str | None = None,
    response_schema: dict[str, Any] | None = None,
    temperature: float = 0.2,
) -> dict[str, Any]:
    if _provider() == "groq":
        return _groq_generate_structured_json(
            prompt, model_name=model_name,
            response_schema=response_schema, temperature=temperature,
        )
    return _gemini_generate_structured_json(
        prompt, model_name=model_name,
        response_schema=response_schema, temperature=temperature,
    )


def generate_text(
    system_instruction: str,
    user_message: str,
    *,
    model_name: str | None = None,
    temperature: float = 0.7,
    max_output_tokens: int = 120,
) -> str:
    if _provider() == "groq":
        return _groq_generate_text(
            system_instruction, user_message,
            model_name=model_name, temperature=temperature,
            max_output_tokens=max_output_tokens,
        )
    return _gemini_generate_text(
        system_instruction, user_message,
        model_name=model_name, temperature=temperature,
        max_output_tokens=max_output_tokens,
    )


# --------------------------------------------------------------------------- #
# Async wrappers (both SDKs are sync; offload to thread)
# --------------------------------------------------------------------------- #


async def agenerate_text(*args: Any, **kwargs: Any) -> str:
    return await asyncio.to_thread(generate_text, *args, **kwargs)


async def agenerate_structured_json(*args: Any, **kwargs: Any) -> dict[str, Any]:
    return await asyncio.to_thread(generate_structured_json, *args, **kwargs)
