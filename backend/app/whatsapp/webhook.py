"""WhatsApp Cloud API webhook adapter.

Two endpoints (mounted under /whatsapp):
  - GET  /webhook  — Meta verification handshake (?hub.mode=subscribe&hub.verify_token=...&hub.challenge=...)
  - POST /webhook  — incoming messages: route through run_agent, send reply via Cloud API.

Behaviour:
  - Only wires up if settings.whatsapp_enabled (all 3 env vars set).
  - Returns 200 immediately, processes the agent run in a background task so we
    stay under Meta's ~20s timeout.
  - Reply text comes from booking.confirmation_message when a booking is created,
    otherwise from state.final_message.
"""
from __future__ import annotations

import logging
import uuid
from typing import Any

import httpx
from fastapi import APIRouter, BackgroundTasks, HTTPException, Request
from fastapi.responses import PlainTextResponse

from app.agents.manager import run_agent
from app.config import settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/whatsapp", tags=["whatsapp"])

# In-memory mapping from wa-phone-number → our agent session_id, so multi-turn
# conversations from the same number share state (and trace timeline).
_wa_sessions: dict[str, str] = {}

WA_API_BASE = "https://graph.facebook.com/v21.0"


@router.get("/webhook")
async def verify(request: Request) -> PlainTextResponse:
    """Meta verification handshake.

    Meta sends ?hub.mode=subscribe&hub.verify_token=<TOKEN>&hub.challenge=<INT>
    We must echo the challenge as plain text when the verify_token matches.
    The dots in the param names mean we read them manually from query_params.
    """
    qp = request.query_params
    mode = qp.get("hub.mode")
    token = qp.get("hub.verify_token")
    challenge = qp.get("hub.challenge") or ""

    if mode == "subscribe" and token == settings.whatsapp_verify_token:
        return PlainTextResponse(content=challenge, status_code=200)
    raise HTTPException(status_code=403, detail="verification failed")


@router.post("/webhook")
async def receive(request: Request, background: BackgroundTasks) -> dict[str, str]:
    """Receive an incoming WhatsApp message; reply asynchronously."""
    payload = await request.json()
    logger.info("wa incoming: %s", payload)

    # Meta payload shape: { entry: [ { changes: [ { value: { messages: [ ... ] } } ] } ] }
    try:
        change = payload["entry"][0]["changes"][0]["value"]
        messages = change.get("messages") or []
    except (KeyError, IndexError, TypeError):
        return {"status": "ignored"}

    for msg in messages:
        from_phone = msg.get("from")
        if not from_phone:
            continue
        text = (msg.get("text") or {}).get("body")
        if not text:
            # We don't handle media yet — politely respond
            background.add_task(
                _send_reply,
                from_phone,
                "Voice / image messages aren't supported yet. Please send your request as text.",
            )
            continue

        session_id = _wa_sessions.setdefault(from_phone, str(uuid.uuid4()))
        background.add_task(_run_and_reply, from_phone, text, session_id)

    return {"status": "received"}


async def _run_and_reply(from_phone: str, text: str, session_id: str) -> None:
    try:
        state = await run_agent(text, session_id)
    except Exception as exc:
        logger.exception("wa: run_agent failed")
        await _send_reply(from_phone, f"Sorry, something went wrong. ({exc})")
        return

    reply = _compose_reply(state)
    await _send_reply(from_phone, reply)


def _compose_reply(state: Any) -> str:
    """Pick the best human-readable reply from the agent state."""
    if state.booking:
        b = state.booking
        followup_line = b.followups[0].message if b.followups else b.reminder_at_label
        return f"{b.confirmation_message}\n\n{followup_line}"
    if state.final_message:
        return state.final_message
    return "I couldn't process that request right now. Please try again."


async def _send_reply(to_phone: str, body: str) -> None:
    """Send a text message via the WhatsApp Cloud API."""
    if not settings.whatsapp_enabled:
        logger.warning("wa: not enabled, dropping outbound to=%s", to_phone)
        return

    url = f"{WA_API_BASE}/{settings.whatsapp_phone_number_id}/messages"
    headers = {
        "Authorization": f"Bearer {settings.whatsapp_access_token}",
        "Content-Type": "application/json",
    }
    payload = {
        "messaging_product": "whatsapp",
        "to": to_phone,
        "type": "text",
        "text": {"body": body[:4000]},  # Meta caps body length
    }
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            res = await client.post(url, headers=headers, json=payload)
            if res.status_code >= 400:
                logger.warning("wa send failed %d: %s", res.status_code, res.text)
            else:
                logger.info("wa sent to=%s status=%d", to_phone, res.status_code)
    except Exception as exc:
        logger.warning("wa send error: %s", exc)
