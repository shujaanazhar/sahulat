# Sahulat Architecture

## One-page picture

```
                    ┌─────────────────────────────┐
                    │   Expo / React Native app   │
                    │  (5 screens, Android APK)   │
                    └──────────────┬──────────────┘
                                   │
                                   │  HTTPS / JSON
                                   ▼
        ┌──────────────────────────────────────────────────┐
        │   FastAPI on Cloud Run                            │
        │                                                   │
        │   POST /run-agent  ────────────►  Manager Agent   │
        │                                                   │
        │     ┌──────────────────────────────────────┐      │
        │     │  Manager Agent (LLM, Gemini)          │      │
        │     │  ────────────────────────────         │      │
        │     │  Decides next action from state:      │      │
        │     │  parse_intent | find_providers |      │      │
        │     │  coordinate | book | ask_user | done  │      │
        │     │  Deterministic fallback when LLM down │      │
        │     └──────┬───────────────────────────────┘      │
        │            ▼                                       │
        │     ┌─────────────────────────────────────────┐    │
        │     │  Worker agents (sequential, via Manager) │    │
        │     │                                          │    │
        │     │  1. Intake       (Gemini multimodal)     │    │
        │     │       └─► regex fallback                  │    │
        │     │  2. Discovery    (pure Python)            │    │
        │     │  3. Ranking      (numeric + LLM reasons)  │    │
        │     │  4. Coordinator  (3 parallel personas)    │    │
        │     │       └─► templated fallback              │    │
        │     │  5. Booking      (LLM confirmation msg)   │    │
        │     │       └─► templated fallback              │    │
        │     │  6. Follow-up    (templates + LLM polish) │    │
        │     └─────────────────────────────────────────┘    │
        │                                                   │
        │   In-memory stores:                                │
        │     • providers (50 mock entries, JSON)            │
        │     • locations (20 Pakistani neighborhoods)       │
        │     • bookings (process-lifetime)                  │
        │     • traces (per session_id, all agent steps)    │
        │                                                   │
        │   Optional inbound channel:                        │
        │     /whatsapp/webhook → routes through Manager     │
        └──────────────────────────────────────────────────┘
                                   │
                                   ▼
                  ┌──────────────────────────────┐
                  │  Google Gemini (free tier)    │
                  │  2.5 Flash-Lite (default)     │
                  │  2.5 Flash (multimodal)       │
                  │  3 Pro Preview (reserved for  │
                  │   Manager when paid creds)    │
                  └──────────────────────────────┘
```

## Mobile screen flow

```
   ChatScreen ──┬─► (intake) ──► [agent card] ──► "Find providers"
                │
                ▼
       ProvidersScreen (3 ranked cards w/ reasons)
                │
                ├─► "Negotiate with all 3"
                ▼
       CoordinationScreen (3 parallel WhatsApp-style transcripts,
                           winner highlighted)
                │
                ├─► "Confirm booking with X"
                ▼
       BookingScreen (confirmation, price/ETA, follow-up schedule)
                │
                ├─► "View reasoning trace" (any screen)
                ▼
       TraceScreen (timeline of every agent step + JSON inputs/outputs)
```

## Agent contracts

### 1. Manager Agent

- **Input:** raw user text, current state (intent, ranked, transcripts, recommended_provider_id, booking)
- **Output:** `{action, reasoning, message_to_user}` — picks the next action.
- **Model:** Gemini 2.5 Flash-Lite (will swap to 3 Pro Preview when paid quota is added).
- **Fallback:** deterministic state machine (`parse_intent → find_providers → coordinate → book → done`).
- **Safety cap:** 8 steps max, prevents infinite loops.

### 2. Intake Agent

- **Input:** raw user text
- **Output:** `Intent` Pydantic model
- **Model:** Gemini 2.5 Flash (multimodal capable for voice notes)
- **Fallback:** regex extraction of service keywords + neighborhood pattern + language detection.

### 3. Discovery Agent

- **Input:** `Intent`
- **Output:** up to 10 `DiscoveredProvider` (provider + distance_km)
- **Model:** NONE — pure Python. Filters by service, sorts by haversine. Saves credits.
- **Edge cases:** unknown location → return by rating; no providers within 25 km → relax the radius.

### 4. Ranking Agent

- **Input:** `Intent` + candidates
- **Output:** top 3 `RankedProvider` (provider, distance, score, reason)
- **Score:** `distance × 0.4 + rating × 0.3 + availability × 0.2 + price-fit × 0.1`
- **Model:** Gemini 2.5 Flash-Lite for per-pick reasons (one LLM call, all 3 reasons at once).
- **Fallback:** numeric reason like "Rated X, Ykm away".

### 5. Coordinator Agent (differentiator)

- **Input:** `Intent` + top 3 ranked providers
- **Output:** 3 `ConversationResult` + winner pick
- **Model:** 3 parallel `asyncio.gather` calls, each running 2 customer turns + 2 provider replies + 1 offer-extraction. ~7 LLM calls per provider.
- **Stagger:** 1.5s between conversation starts to spread out the per-minute rate limit.
- **Fallback (when LLM quota dead):** synthesized Roman Urdu transcript from provider data, marked clearly as `[fallback transcript]`.

### 6. Booking Agent

- **Input:** winning provider's `Offer` + `Intent`
- **Output:** `Booking` record with language-matched confirmation message
- **Persistence:** in-memory `booking_store`, available via `GET /bookings`.
- **Side effect:** runs Follow-up Agent inline, embeds 3 events on the booking.

### 7. Follow-up Agent

- **Input:** `Booking` + `Intent`
- **Output:** 3 `FollowUpEvent` (reminder, status_check, review_request)
- **Model:** templates + single LLM call to language-polish all 3.
- **Fallback:** clean templated Roman Urdu / English.

## Trace store

Every agent step writes a `TraceEntry`:

```python
TraceEntry(
    seq=int,                 # 1-indexed within the session
    timestamp=datetime,
    agent="manager"|"intake"|"discovery"|"ranking"|"coordinator"|"booking"|"followup",
    summary=str,             # one-line human description
    inputs={...},            # what the agent received
    outputs={...},           # what the agent produced
    latency_ms=int,
    reasoning=str | None,    # why the agent did what it did
)
```

Stored in-memory keyed by `session_id`. Retrieve via:
- `GET /trace/{session_id}` — for the mobile reasoning trace screen
- `GET /dump-session/{session_id}` — bundle with bookings for submission artifact
- `python scripts/dump_trace.py <session_id>` — CLI dump for `docs/antigravity-traces/`

## Cost discipline

- **Free tier**: Gemini 2.5 Flash-Lite = 1,500 requests/day. We use this for everything.
- **Reserved for paid**: Manager Agent with 3.1 Pro Preview (better planning) — only switched on when paid credit is added. Currently uses Flash-Lite.
- **No real calls**: provider personas are simulated. Maps API is dummy data. No PII anywhere.
- **Cost cap**: `COST_CAP_USD` env var; if exceeded, the Manager Agent falls back to deterministic policy.

## What's intentionally NOT here

- Real Google Places API (using dummy data — swap is a one-flag change)
- Real WhatsApp Business API (using the Cloud API Sandbox)
- Real outbound communication to real plumbers (always simulated)
- iOS build (Android APK only)
- Auth / accounts (anonymous bookings)
- Payment integration
- Supabase persistence (in-memory only; swap is contained in `app/tools/state.py`)
