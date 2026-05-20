# Sahulat — 3-minute demo script

For the AI Seekho 2026 hackathon submission video. Target: 3:00 minutes.

## Pre-roll checklist (before recording)

- [ ] Backend running: `uvicorn app.main:app --host 0.0.0.0 --port 8001`
- [ ] Mobile running: `npx expo start` (on the same LAN as your phone)
- [ ] Expo Go on phone, scanned QR, Sahulat app loaded
- [ ] Backend status indicator shows **● up** (green) at top of the chat screen
- [ ] Phone screen-mirrored to laptop (use `scrcpy`: `sudo apt install scrcpy && scrcpy`)
- [ ] Optional: OBS open, recording the laptop screen + phone mirror
- [ ] Gemini quota has reset (run `python3 -c "import requests; print(requests.post('http://localhost:8001/intake', json={'text':'test'}).text)"` — if it returns 200 you're good)

## The script

### 0:00–0:15 — Hook (the problem)

> "In Pakistan, every plumber and electrician runs their business on WhatsApp. Finding the right one means calling five people, asking the same three questions five times. Sahulat is an AI agent that does that for you."

**Visual:** App splash / chat screen, idle.

### 0:15–0:45 — Intake + Discovery

Tap the first suggestion chip: **"Mujhe kal subah G-13 mein AC technician chahiye"**

> "I type in Roman Urdu — the Intake Agent extracts intent. Service: AC technician. Location: G-13. Time: tomorrow morning. Language detected: Roman Urdu."

**Visual:** Agent card with structured intent appears.

Tap **"Find providers →"**

> "The Discovery Agent filters our directory by service type and distance. The Ranking Agent scores each candidate on distance, rating, availability, and price — and gives a reasoning sentence for each."

**Visual:** ProvidersScreen with 3 ranked cards. Pause on the "Why this pick" boxes.

### 0:45–1:45 — Coordinator Agent (THE differentiator)

Tap **"Negotiate with all 3 →"**

> "Now the Coordinator Agent goes to work. It spawns three parallel conversations — one per provider. Each provider is a separate LLM persona, in character, with their own response style, price range, and availability."

**Visual:** Coordination screen loading, then transcripts populating.

> "It asks each one: can you come? what time? what's the price? — all in Roman Urdu, mirroring the user's language. This is the 30 minutes of phone calls we're replacing."

**Visual:** Pan through the 3 WhatsApp-style transcript bubbles. Settle on the green winner banner.

> "The Coordinator picks the best offer: cheapest provider that committed, given the time constraint. Khan Cool Air wins — PKR 2350, 60 minutes to arrive, available tomorrow morning."

### 1:45–2:15 — Booking + Follow-up

Tap **"Confirm booking with Khan Cool Air →"**

> "The Booking Agent persists the record and generates a confirmation message in the user's language. Notice it's Roman Urdu, not English."

**Visual:** BookingScreen. Read the confirmation message out loud.

> "Then the Follow-up Agent schedules three events: a reminder one hour before, a status check two hours after, and a review request the next day. All in the same language."

**Visual:** Scroll through the colored follow-up entries.

### 2:15–2:45 — Reasoning trace (proves it's agentic)

Tap **"View reasoning trace →"**

> "This isn't a fixed pipeline. The Manager Agent decided each step. Here's the full trace — every agent that ran, what it took as input, what it produced, how long it took."

**Visual:** Trace screen. Tap one of the manager entries to expand the JSON.

> "If the Intake had returned 'unknown', the Manager would have asked the user to clarify instead of charging into discovery. If no provider committed, it would have ended with a polite message. The behavior is decided at runtime, not hardcoded."

### 2:45–3:00 — Antigravity wrap

> "Sahulat was built using Google Antigravity. The Workplan, Tasks Plan, and reasoning logs from the build process are in our submission as the Antigravity Trace deliverable."

**Visual:** Quick cut to a screenshot of the Antigravity Manager Surface or the exported trace JSON.

> "Sahulat — replacing 30 minutes of WhatsApp calls with one agent."

End on app logo / GitHub URL.

## Common pitfalls during recording

- **Backend status shows red:** check WiFi, check the LAN IP in `mobile/src/services/api.ts`, check the backend is still running.
- **Coordinator takes 10+ seconds:** that's the LLM calls. Use this time to narrate. Don't cut it shorter than 6 seconds or judges won't see what's happening.
- **Gemini quota hits mid-demo:** the fallback transcripts still look correct — but the `[fallback transcript]` yellow text appears. Pre-record on the day quota is fresh.
- **Phone screen rotates:** lock orientation on the phone before recording.

## Alternative demo prompts (in case the AC one doesn't land)

| Prompt | Expected behavior |
|---|---|
| `Urgent! Water leak in kitchen, DHA Karachi` | service=plumber, urgency=emergency. Karachi Pipe Masters wins. |
| `Need math tutor for my son in Gulberg Lahore, budget 5000` | service=tutor, budget=5000. Sir Hassan Maths wins. |
| `بجلی کا کام G-9 میں چاہیے` | Pure Urdu input, language=urdu. Hamid Electric Works wins. |
