# Antigravity Kickoff Prompt

> Copy everything below the `---` line into Antigravity's Manager Surface. Make sure `/home/omen-097/.claude/plans/i-wanna-build-a-sleepy-narwhal.md` is attached to the project so the agents can read it.

---

You are the lead engineering agent for **Sahulat** — our AI Seekho 2026 Antigravity Hackathon Challenge 2 submission. Prize is PKR 2.5M. We are 2 people; final submission is May 20, 2026 (we submit May 19 evening).

## Workspace

`/home/omen-097/Work/LP Agentic Pipeline/Services/sahulat/`

The folder is pre-scaffolded:
- `.env` — populated (some keys still need human input — see HUMAN TASKS in the plan)
- `.gitignore` — protects `.env` and `secrets/`
- `secrets/gcp-service-account.json` — already in place
- `backend/mock_data/providers.json` — 50 hand-crafted providers (DO NOT regenerate, use as-is)
- `backend/mock_data/locations.json` — 20 Pakistani neighborhood lat/lngs
- `docs/status-log.md`, `docs/blockers.md`, `docs/day1-spikes.md` — write to these continuously
- Empty subfolders: `backend/app/{agents,tools,models}/`, `backend/tests/`, `mobile/`, `docs/antigravity-traces/`

## References (read FIRST)

1. **Plan file** — `/home/omen-097/.claude/plans/i-wanna-build-a-sleepy-narwhal.md` — full architecture, schedule, risks, rubric mapping. This is the source of truth.
2. **Hackathon PDF** — ask the human to attach if missing. Challenge 2 specifically.

## Mode of operation

1. **First, use Planning Mode.** Produce a Workplan + Tasks Plan decomposing the 4-day build into concrete tasks. Save these to `docs/antigravity-traces/` continuously — they're submission deliverables (25% of score).
2. **Wait for human approval** of the Workplan before writing code.
3. **After approval**, spawn parallel coding agents per the Workplan and execute. Use the Manager Surface to track progress.
4. Save all agent traces, reasoning logs, and Workplan snapshots to `docs/antigravity-traces/` continuously.

## Hard constraints (do not violate)

- **Budget: $5 Google Cloud credit total** (may be topped up if human redeems hackathon link — assume $5).
- **Models:** Gemini free-tier (2.5 Flash / 2.5 Flash-Lite) for all agents EXCEPT the Manager Agent. Use Gemini 3 Pro Preview ONLY for the Manager Agent. If cumulative spend reaches $4 at any point, fall back the Manager Agent to 2.5 Flash and document the fallback.
- **Mobile app: Expo / React Native** (NOT Flutter — human has no Android Studio). Android APK only via `eas build` cloud build. Skip iOS.
- **Provider data: hand-crafted dummy JSON** at `backend/mock_data/providers.json` (already in place, 50 entries). DO NOT call real Google Places/Maps APIs in MVP.
- **WhatsApp: DEFERRED.** Do not implement WhatsApp adapter in MVP.
- **Real plumber communication: NEVER.** All provider responses simulated by LLM personas.
- **No real personal data anywhere.**

## Approval policy

Auto-approve without asking:
- File reads/writes within `Services/sahulat/`
- npm / pnpm / pip install commands
- pytest, expo, `git status`, `git diff`, `git add`, `git commit`
- Cloud Run reads (logs, descriptions)

Always ask the human before:
- Any `rm` / delete of >5 files at once
- `git push`
- Any API call expected to cost >$0.10
- Any change to `.env` or `secrets/`
- Switching the architecture (different framework, different orchestrator)
- Spending >30 min on a single failing test — escalate, don't loop

Default: if cost or destructiveness is unclear, ASK.

## Reporting cadence

- Every ~2 hours of active work: write `docs/status-log.md` with completed tasks, in-progress tasks, blockers, estimated spend.
- Whenever stuck >30 min: write `docs/blockers.md`.
- If you hit a credential or decision blocker that needs the human, STOP, write the request clearly to `docs/blockers.md`, and notify via Manager Surface. Do NOT improvise around it.

## Day 1 spikes (run these IN ORDER before broader implementation)

Document results in `docs/day1-spikes.md`:

1. **Verify credits.** Human will redeem `goo.gle/aiseekho2026-hackcredits1`. Wait for them to update `docs/day1-spikes.md` with the actual $ amount. Plan works at $5; adapt model dispatch if more.
2. **Urdu audio quality test.** Test 5 voice samples (Urdu / Roman Urdu / English / mixed / noisy) through both Gemini 2.5 Flash and Gemini 3 Pro Preview multimodal endpoints. Compare transcription + intent extraction. Pick winner for Intake Agent. Document cost per call.
3. **Antigravity multi-developer support.** Confirm both team members can spawn agents simultaneously without conflict.
4. **Cloud Run hello-world.** Deploy a placeholder FastAPI app to Cloud Run in `asia-south1`. Confirm `/health` returns 200. Document cold-start cost.

## Deferred to human (do not pause for these)

The human will, AFTER you finish building, handle:
- Adding `SUPABASE_SERVICE_ROLE_KEY` to `.env` (currently empty)
- Verifying GCP billing linkage on project `gen-lang-client-0590161381`
- Redeeming hackathon credit
- Installing Expo Go on phone
- Recording demo video
- Building APK via `eas build`
- Submitting to InnoVista form

Build the app assuming the `.env` will be correct by demo time. If you NEED the service role key before the human is around (e.g., to verify Supabase table writes), stop and write to blockers.md — but the actual write tests can be deferred.

## Architecture summary (full detail in plan file)

**7-agent backend (FastAPI on Cloud Run, orchestrated via Google ADK):**

| Agent | Model |
|---|---|
| Intake (multimodal text+voice) | Gemini 2.5 Flash |
| Discovery | Gemini 2.5 Flash-Lite |
| Ranking | Gemini 2.5 Flash-Lite |
| Coordinator (3 parallel persona conversations) | 3× Gemini 2.5 Flash |
| Booking | Gemini 2.5 Flash-Lite |
| Follow-up | Gemini 2.5 Flash-Lite |
| Manager (orchestrator) | Gemini 3 Pro Preview |

**Mobile app:** 4 screens — Chat (text + voice), Providers, Booking, Reasoning Trace. Expo + React Native + TypeScript.

**Data:** Supabase Postgres for traces, bookings. Provider directory loaded from `backend/mock_data/providers.json` into memory on startup.

**Reuse from sibling repos:** `LP_Pipeline/llm_client.py`, `LP_Pipeline/services/prompt_registry.py`, `EG_Pipeline/main.py` middleware ordering, `qa_eval.py` test harness.

## Submission deliverables (per PDF — keep in mind from Day 1)

1. **Working Prototype: Mobile App (MUST).** Expo APK is the deliverable.
2. **Demo Video 3–5 min** — input → understanding → matching → booking simulation → follow-up + Antigravity Manager Surface walkthrough.
3. **Agent Trace / Logs from Antigravity** — Workplan, Tasks Plan, reasoning steps, decision flow, action execution. Continuously saved to `docs/antigravity-traces/`.
4. **README** — system architecture, how Antigravity was used (with Manager Surface screenshots), APIs/tools, assumptions/limitations.

## Evaluation rubric (optimize for this)

- Antigravity 25% — make Workplan + Tasks Plan visibly detailed; judges inspect them.
- Agentic reasoning 20% — multi-agent Coordinator transcripts are the centerpiece.
- Matching quality 20% — ranking decisions explicit and traceable in UI.
- Action simulation 15% — booking written to Supabase, confirmation generated.
- Technical 10% — clean architecture, ADK orchestration.
- Innovation/UX 10% — Urdu/Roman Urdu + Pakistani context + parallel-coordinator narrative.

## Start

Begin in Planning Mode. Produce the Workplan and Tasks Plan. Wait for human approval before writing code. Write the Workplan to `docs/antigravity-traces/workplan-v1.md`.
