# Blockers & Human Input Required

**Date:** May 16, 2026

Before we can proceed past Day 1 or run certain spikes, the following inputs are required from the human developer:

## 1. Credentials (Urgent)
Please fill out the `.env` file (copied from `.env.example`).
We need the following to proceed with spikes:
- `[x]` `GEMINI_API_KEY`: For all agent logic.
- `[x]` `GOOGLE_MAPS_API_KEY`: For location-based discovery. (Note: Using dummy data for now)
- `[x]` `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY`: For mock data and trace logging.
- `[ ]` `WHATSAPP_VERIFY_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_ACCESS_TOKEN`: For WhatsApp Cloud API Sandbox.
- `[x]` `GCP_PROJECT_ID` and Cloud Run service account JSON: For Cloud Run deployments.

## 2. Spikes Validations
1. **Redeem Credits:** Please redeem `goo.gle/aiseekho2026-hackcredits1`. Let me know the total available credits (assuming $5 budget).
2. **WhatsApp Number Registration:** Please confirm once you have a test number registered and have sent/received a message from a Pakistani WhatsApp account to confirm it's not geo-blocked.
3. **Multi-Developer Support:** Please confirm the second developer is added and you can both spawn agents in the Manager Surface.
