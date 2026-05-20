# Sahulat Workplan & Tasks Plan

Sahulat is an agentic AI system for Pakistan's informal service economy, developed for the AI Seekho 2026 Antigravity Hackathon (Challenge 2). It transforms natural-language requests into provider discovery, ranking, booking, and follow-up, orchestrated entirely via an Antigravity-built multi-agent backend. 

This Workplan decomposes the 4-day build into concrete tasks for two developers working in parallel, aligning with the hackathon deliverables and evaluation rubric.

## User Review Required

> [!WARNING]
> Please review and approve this Workplan so we can begin coding!
> - The `$5` credit limit is our hard ceiling. If cumulative spend reaches `$4` during development, we will automatically disable the Manager Agent (Gemini 3.1 Pro) and fall back to plain routing on 2.5 Flash.
> - Please confirm you have reviewed the `.env.example` file and populated the real `.env` file with the required API keys (Gemini, Google Maps, Supabase, WhatsApp, GCP).
> - We will use **Google ADK** for orchestration and **FastAPI** on **Cloud Run** for the backend, with **Flutter** for the mobile app and **WhatsApp Cloud API Sandbox** for the secondary channel.

## Open Questions

> [!IMPORTANT]
> 1. Did you redeem the `goo.gle/aiseekho2026-hackcredits1` credit code? Is the total budget strictly `$5`, or did it increase?
> 2. ~~Have you populated the `.env` file with the required keys?~~ (Partially resolved: You've added all keys except WhatsApp. We will proceed with the rest.)
> 3. Are you and the second developer successfully connected in the Antigravity Manager Surface?

---

## 4-Day Workplan

### Day 1: Foundations, Backend Skeleton & Spikes (May 16)
**Goal:** Establish project structure, prove critical technical assumptions, and deploy a minimal hello-world service.

* **Spikes (To be run sequentially immediately after approval):**
  1. **Credit Validation:** Confirm actual credit amounts.
  2. **Urdu Audio Quality:** Test 5 voice samples (Urdu/Roman Urdu/English) on both Gemini 2.5 Flash and 3.1 Pro. Determine winner for Intake Agent.
  3. **WhatsApp Sandbox:** Smoke test message sending/receiving from a Pakistani number.
  4. **Multi-Developer Support:** Validate concurrent Antigravity agent usage.
  5. **Cloud Run Deployment:** Deploy a basic FastAPI `/health` endpoint.

* **Backend (Person A):**
  - Initialize FastAPI project structure (`app/main.py`, `app/agents/`, `app/models/`, `app/tools/`).
  - Configure Google ADK and Gemini API clients.
  - Implement Intake Agent logic.
  - Generate the 50-entry mock provider dataset and seed Supabase.

* **Frontend & Infra (Person B):**
  - Initialize Flutter project (Android target) with Riverpod.
  - Create Supabase tables (`request_logs`, `bookings`, `agent_traces`, `providers`).
  - Deploy FastAPI skeleton to Cloud Run.
  - Setup WhatsApp Webhook structure.

### Day 2: Discovery, Ranking, and Coordinator Agents (May 17)
**Goal:** Implement the core differentiation—the multi-agent orchestration for discovering, ranking, and coordinating with simulated providers.

* **Backend (Person A):**
  - Implement **Discovery Agent** (Using **dummy data / mock dataset** exclusively for now as requested, deferring Google Places API).
  - Implement **Ranking Agent** (Scoring based on distance, rating, availability, price).
  - Implement **Coordinator Agent**: Build the provider persona system (spawns 3 parallel interactions via Gemini 2.5 Flash to negotiate with selected providers).

* **Frontend (Person B):**
  - Build Map Screen showing top 3 providers as pins (`google_maps_flutter`).
  - Build Booking Confirmation Screen.
  - Integrate voice-note recording flow to hit backend transcription.
  - Finalize WhatsApp webhook logic.

### Day 3: Booking, Follow-up, Edge Cases & Polish (May 18)
**Goal:** Complete the action simulation lifecycle, handle edge cases gracefully, and finalize traceability for judges.

* **Backend (Person A):**
  - Implement **Booking Agent** (Write to Supabase, generate confirmation).
  - Implement **Follow-up Agent** (Schedule reminders).
  - Ensure all agent traces write correctly to Supabase `agent_traces`.
  - Handle edge cases (no providers found, ambiguous locations, unintelligible audio).

* **Frontend (Person B):**
  - Wire WhatsApp Sandbox to backend fully.
  - Build the **Reasoning Trace** screen in Flutter.
  - Polish UI/UX (loading states, toasts, clean aesthetics).
  - Build final Android APK and smoke test.

### Day 4: Demo, Documentation & Submission (May 19)
**Goal:** Prepare deliverables and submit 1 day before the deadline.

* **Morning:**
  - Record the 3–5 min demo video (show Flutter app, WhatsApp, parallel conversations, ranking trace, booking confirmation, and Antigravity IDE Manager Surface).
* **Afternoon:**
  - Finalize README (architecture, API list, Antigravity usage).
  - Export all Antigravity traces to `docs/antigravity-traces/`.
  - Draw architecture diagrams.
* **Evening:**
  - Final validation and form submission.

---

## Verification Plan

### Automated Tests
- Run unit tests on individual agents using a localized Pytest suite with 5 representative inputs.
- Execute an end-to-end `qa_eval.py` harness simulating a full request (intent extraction -> provider discovery -> transcripts -> booking).

### Manual Verification
- Golden Path execution: Use the Flutter app to request: *"Mujhe kal subah G-13 mein AC technician chahiye"*.
- Verify intent parsing, 3 candidate providers found, transcripts simulated, top pick selected, and booking confirmed.
- Verify identical flow works via a voice note on the WhatsApp Sandbox.
- Validate Supabase `agent_traces` table captures every decision.
