# Sahulat — Demo Video Script (3-5 Minutes)

**Pre-requisites:**
- Flutter App compiled and running on emulator/device.
- Backend running locally (or on Cloud Run) with Supabase connected.
- Antigravity IDE open on the `tasks_plan.md` and `workplan.md` artifacts.
- Screen recording software ready.

---

## 0:00 - 0:30 | Introduction & The Problem
**Visual:** Show the title slide "Sahulat - AI Service Orchestrator". Cut to a quick graphic of the informal economy (people calling 5 different plumbers).
**Audio (Voiceover):** "Welcome to Sahulat. Finding a reliable plumber or AC technician in Pakistan usually involves endless phone calls, WhatsApp messages, and bargaining. Sahulat solves this by automating the entire service discovery, negotiation, and booking lifecycle using a multi-agent AI system."

## 0:30 - 1:15 | The Flutter App (Intake & Discovery)
**Visual:** Screen recording of the Flutter Mobile App.
**Action:** Type (or voice record) the exact prompt: *"Mujhe kal subah G-13 mein AC technician chahiye"* into the chat interface.
**Audio:** "Our user simply tells the app what they need in natural language—whether in English, Urdu, or Roman Urdu. Behind the scenes, our **Intake Agent** uses Gemini 2.5 Flash to parse this intent. Then, our **Discovery Agent** finds available technicians in G-13, and our **Ranking Agent** scores the top 3 based on rating and availability."
**Visual:** The screen transitions to show a Map with 3 pins, and a list of the Top 3 Technicians below it.

## 1:15 - 2:30 | The Differentiator: Coordinator Agent 
**Visual:** Tap on "See Negotiation Log" or "Reasoning Trace" in the app. Show the parallel WhatsApp-style chat transcripts.
**Audio:** "Here is the core differentiator of Sahulat. Instead of just listing providers, our **Coordinator Agent** spawns three parallel LLMs, each adopting the persona and base pricing of a real provider. It simulates WhatsApp outreach to them on the user's behalf to confirm their ETA and exact quote. Notice how the LLMs use culturally accurate Pakistani WhatsApp vernacular, like 'Jee sir' and 'Inshallah'."

## 2:30 - 3:00 | Booking & Follow-up Simulation
**Visual:** User taps "Book Fatima AC Technician". A confirmation toast appears.
**Audio:** "Once the user selects their preferred provider, the **Booking Agent** logs the transaction and generates a personalized confirmation message. Finally, our **Follow-up Agent** automatically schedules a reminder for 1 hour before the service, and a completion check for 2 hours after."

## 3:00 - 4:00 | Under the Hood (Antigravity & WhatsApp Sandbox)
**Visual:** Switch screen share to the **Antigravity IDE Manager Surface**. Show the Workplan and the `docs/antigravity-traces/` folder.
**Audio:** "This entire architecture was planned and scaffolded using **Google Antigravity** as our build-time IDE. The Antigravity agent parsed the hackathon requirements, generated our tasks plan, and wrote the FastAPI orchestration code autonomously."
**Visual:** (Optional) Flash a quick view of the WhatsApp Sandbox webhook receiving a test message.
**Audio:** "Because our agentic backend is completely decoupled, we also integrated a WhatsApp Cloud API Sandbox, allowing users to interact with Sahulat entirely via WhatsApp voice notes."

## 4:00 - 4:15 | Conclusion
**Visual:** Final Title Card with Team Name.
**Audio:** "Sahulat: Making Pakistan's informal economy smart, seamless, and agent-driven. Thank you."
