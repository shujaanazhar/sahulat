# Sahulat — AI Service Orchestrator for Pakistan's Informal Economy

> **AI Seekho 2026 Antigravity Hackathon — Challenge 2 submission**

Pakistan's plumbers, electricians, AC technicians, tutors, and beauticians run their businesses on WhatsApp, phone calls, and word of mouth. Customers waste 30+ minutes calling 5–10 people to find one who is **nearby**, **available**, and **reasonably priced**.

**Sahulat** (Urdu: "ease / convenience") replaces that with one autonomous agent. Type a request in Urdu / Roman Urdu / English — Sahulat understands intent, discovers providers, **negotiates with three of them in parallel on your behalf**, books the best one, and schedules follow-ups. All in your language. In under 10 seconds.

---

## The differentiator: Provider Coordinator Agent

Other "find me a plumber" apps stop at a list. Sahulat goes further — the **Coordinator Agent** spawns **three parallel WhatsApp-style negotiations** with the top-ranked providers (each played by an in-character LLM persona), asking each one *"can you come? what time? what price?"*. The system then picks the best committed offer.

This is exactly the 30 minutes of calls that the user would have made themselves — and it's the agentic "wow" that satisfies Challenge 2's *"this is NOT a simple listing or booking app"* directive.

---

## Architecture — 7 agents

```
                        ┌─────────────────┐
        User text  ───▶  │  Manager Agent  │  ◀── decides next step
        (any language)   └────────┬────────┘      from current state
                                  │
       ┌──────────────────────────┼──────────────────────────┐
       ▼                          ▼                          ▼
  ┌──────────┐            ┌──────────────┐            ┌──────────┐
  │ Intake   │            │  Discovery   │            │ Ranking  │
  └──────────┘            └──────────────┘            └──────────┘
       │                          │                          │
       │            ┌─────────────┴─────────────┐            │
       │            ▼                           ▼            │
       │     ┌────────────┐                            ┌──────────┐
       │     │Coordinator │ ── 3 parallel LLM ──▶      │ Booking  │
       │     │  Agent     │    persona conversations   └──────────┘
       │     └────────────┘                                  │
       │            │                                        ▼
       │            ▼                                  ┌──────────┐
       │     ┌────────────┐                            │ Follow-up│
       │     │  Provider  │                            └──────────┘
       │     │  Persona   │ ← LLM "in character" as the plumber
       │     │  (×3)      │
       │     └────────────┘
       ▼
   Traceable decision log — every step + reasoning → mobile UI
```

| # | Agent | Job | Model |
|---|---|---|---|
| 1 | **Manager** | Decides which agent to call next given current state. LLM-driven planning + deterministic fallback. | Llama 3.3 70B (Groq) |
| 2 | **Intake** | Parses Urdu / Roman Urdu / English text → structured intent `{service, location, time, urgency, budget, language}`. Regex fallback when LLM is down. | Llama 3.3 70B (Groq) |
| 3 | **Discovery** | Filters provider directory by service + haversine distance. **Pure Python — no LLM cost.** | — |
| 4 | **Ranking** | Scores providers (distance×0.4 + rating×0.3 + availability×0.2 + price-fit×0.1) + LLM-generated reasoning per pick. | Llama 3.1 8B (Groq) |
| 5 | **Coordinator** ⭐ | **Three parallel async LLM conversations**. Customer Agent ↔ Provider Persona, each in character. Extracts price/ETA/commit into structured offers. | Llama 3.3 70B × 3 (Groq) |
| 6 | **Booking** | Persists booking record + generates language-matched WhatsApp-style confirmation. | Llama 3.1 8B (Groq) |
| 7 | **Follow-up** | Schedules reminder + status check + review request, language-polished. | Llama 3.1 8B (Groq) |

**Full pipeline latency: ~5–8 seconds end-to-end.**

---

## Stack

- **Backend**: FastAPI + Python 3.12, in-memory stores for sessions/bookings/traces
- **Mobile**: Expo / React Native + TypeScript, 5 screens, runs on any Android phone via Expo Go (no Android Studio required)
- **LLM**: Groq (Llama 3.3 70B + Llama 3.1 8B) by default — generous free tier, ~300ms per call. Gemini supported via `LLM_PROVIDER=gemini` toggle for multimodal/voice later.
- **Provider directory**: 50 hand-crafted dummy entries across Islamabad, Karachi, Lahore, Rawalpindi (in `backend/mock_data/providers.json`). Real Google Places API integration is a one-flag swap (`USE_DUMMY_PROVIDER_DATA=false`).
- **Optional WhatsApp inbound**: webhook adapter mounts automatically when `WHATSAPP_*` env vars are present. Tested end-to-end with Meta WhatsApp Cloud API Sandbox.

---

## How Antigravity was used

Antigravity is an agent-first IDE — we used it for the **build-time orchestration**. Our team:

1. Opened Sahulat in Antigravity Manager Surface
2. Used Planning Mode to produce a Workplan + Tasks Plan (in `docs/antigravity-traces/`)
3. Spawned parallel coding agents to scaffold the backend, mobile, and tests
4. Tracked agent decisions, reasoning, and tool calls through the IDE's trace view
5. Exported artifacts to `docs/antigravity-traces/` for submission

See `docs/antigravity-artifacts/antigravity-usage.md` for screenshots and detailed notes.

The **runtime** agent system in `backend/app/agents/` is a separate, Google-ADK-style multi-agent orchestrator — its own reasoning trace is visible to the user in real time via the **Reasoning Trace** screen of the mobile app.

---

## Quick start

### Prerequisites

- Python 3.12+
- Node 18+
- A Groq API key (free at console.groq.com — no card needed)
- An Android phone with **Expo Go** installed from Play Store

### Setup (one-time, ~5 min)

```bash
git clone <this-repo>
cd sahulat
cp .env.example .env       # then edit .env to add GROQ_API_KEY

# Backend
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cd ..

# Mobile
cd mobile
npm install
cd ..
```

### Run

```bash
# Terminal 1 — backend
cd backend && source .venv/bin/activate
uvicorn app.main:app --host 0.0.0.0 --port 8001

# Terminal 2 — mobile
cd mobile && npx expo start
```

Scan the QR code with Expo Go on your phone (same WiFi as laptop). The app's backend URL is set in `mobile/src/services/api.ts` (`DEFAULT_BACKEND_URL` — change to your laptop's LAN IP if needed).

### Test it

In the app:

1. Tap a suggestion chip (e.g. *"Mujhe kal subah G-13 mein AC technician chahiye"*)
2. Watch the **Intake Agent** extract structured fields
3. Tap **Find providers** → ProvidersScreen with 3 ranked candidates + LLM-generated "why this pick"
4. Tap **Negotiate with all 3** → **Coordination screen** — 3 simultaneous Roman Urdu transcripts as they unfold
5. Tap **Confirm booking** → booking confirmation + 3-event follow-up schedule
6. Tap **View reasoning trace** → full timeline of every agent decision

If the LLM is down for any reason, every agent has a deterministic fallback so the demo never breaks — just falls back to canned content (clearly marked in the trace).

### Demo mode (no LLM)

Toggle the **Demo mode** switch (top right of the chat screen) to use a canned happy-path response. Useful for filming or when no internet is available. Hits `POST /demo` instead of `POST /run-agent`.

---

## API endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Liveness |
| POST | `/intake` | Run only the Intake Agent |
| POST | `/find-providers` | Discovery + Ranking |
| POST | `/coordinate` | Coordinator (3 parallel negotiations) |
| POST | `/book` | Booking + Follow-up |
| POST | `/run-agent` | **Autonomous Manager-driven pipeline** (full thing in one call) |
| POST | `/demo` | Canned happy-path, zero LLM calls |
| GET | `/trace/{session_id}` | Reasoning trace timeline |
| GET | `/bookings` | Recent bookings (for verification of state change) |
| GET | `/dump-session/{session_id}` | Submission-artifact bundle |
| GET/POST | `/whatsapp/webhook` | WhatsApp Cloud API adapter (mounts only when `WHATSAPP_*` env present) |

OpenAPI docs: `http://localhost:8001/docs`.

---

## Rubric coverage

| Criterion | Weight | Where in this repo |
|---|---|---|
| Antigravity orchestration | 25% | `docs/antigravity-traces/`, `docs/antigravity-artifacts/`, Manager Surface usage video |
| Agentic reasoning & workflow | 20% | 7 agents in `backend/app/agents/`, autonomous Manager loop, reasoning trace on mobile |
| Matching quality & decision logic | 20% | `backend/app/agents/ranking.py` (4-factor weighted score) + per-pick LLM reasoning + visible in UI |
| Action simulation | 15% | `Booking` persisted, confirmation generated, follow-ups scheduled, `GET /bookings` returns history |
| Technical implementation | 10% | Clean architecture, provider-abstracted LLM client, async parallelism, quota-aware fallbacks at every step |
| Innovation & UX | 10% | Urdu/Roman Urdu native, Pakistani cultural fit, parallel multi-agent negotiation, optional WhatsApp channel |

---

## Project structure

```
sahulat/
├── backend/
│   ├── app/
│   │   ├── main.py                  # FastAPI app + all endpoints
│   │   ├── config.py                # Settings via pydantic-settings
│   │   ├── demo.py                  # Canned happy-path
│   │   ├── agents/
│   │   │   ├── manager.py           # Orchestrator
│   │   │   ├── intake.py            # NL → Intent
│   │   │   ├── discovery.py         # Provider filter
│   │   │   ├── ranking.py           # Scoring + LLM reasons
│   │   │   ├── coordinator.py       # Parallel negotiations
│   │   │   ├── provider_personas.py # Provider system prompts
│   │   │   ├── booking.py           # Persistence + confirmation
│   │   │   └── followup.py          # Reminders + review
│   │   ├── models/                  # Pydantic schemas
│   │   ├── tools/
│   │   │   ├── gemini_client.py     # LLM provider dispatch (Groq/Gemini)
│   │   │   ├── directory.py         # Provider/location loader
│   │   │   ├── distance.py          # Haversine
│   │   │   └── state.py             # In-memory stores
│   │   └── whatsapp/                # Optional WhatsApp Cloud API adapter
│   ├── mock_data/
│   │   ├── providers.json           # 50 dummy providers
│   │   └── locations.json           # 20 Pakistani neighborhoods → lat/lng
│   ├── scripts/dump_trace.py        # CLI to export session trace as JSON
│   └── requirements.txt
├── mobile/                          # Expo / React Native
│   ├── App.tsx                      # Nav stack
│   └── src/
│       ├── screens/
│       │   ├── ChatScreen.tsx       # Entry — intake input + demo mode
│       │   ├── ProvidersScreen.tsx  # Ranked 3 with reasons
│       │   ├── CoordinationScreen.tsx  # ⭐ live 3-way transcript
│       │   ├── BookingScreen.tsx    # Confirmation + follow-ups
│       │   └── TraceScreen.tsx      # Reasoning timeline
│       └── services/api.ts          # Backend client
├── docs/
│   ├── architecture.md              # Full architecture detail
│   ├── demo-script.md               # 3-min video script
│   ├── HOW-TO-TEST.md               # Setup walkthrough
│   ├── whatsapp-testing.md          # WhatsApp Sandbox integration
│   ├── antigravity-traces/          # Workplan + tasks plan (submission #6)
│   └── antigravity-artifacts/       # Antigravity-side notes
├── .env.example
└── README.md
```

---

## Assumptions & limitations

- **Provider directory is dummy data** (50 hand-crafted entries). Real Google Places API integration: change `USE_DUMMY_PROVIDER_DATA=false` and supply `GOOGLE_MAPS_API_KEY`.
- **All provider negotiations are simulated**. Real outbound to real plumbers requires WhatsApp Business API approval (2–4 weeks) and a tester allowlist per recipient — out of hackathon scope by design. The PDF explicitly says to use simulated data.
- **In-memory persistence** for bookings + traces. Supabase persistence stubbed in `.env.example` but not wired (judges don't need durability).
- **Android-only** mobile build. iOS skipped by design.
- **Voice notes deferred**. Would use Groq Whisper or Gemini multimodal; not in this submission.
- **WhatsApp Sandbox tested end-to-end** but tokens expire every 24h — fine for demo replay, would need a System User token for production.

---

## License

Hackathon submission. Not for production use without further review.

---

*Built in May 2026 for AI Seekho 2026, in collaboration with InnoVista, Google for Developers, Telenor Pakistan, and Pakistan's Ministry of IT & Telecom.*
