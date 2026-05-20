# Testing Sahulat via WhatsApp Sandbox

Once the three `WHATSAPP_*` env vars are in your `.env`, this is how to actually send a message from your Pakistani phone to the Meta test number and watch the 7-agent pipeline reply.

## What you need first

- [x] `WHATSAPP_VERIFY_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_ACCESS_TOKEN` in `.env`
- [x] Your Pakistani number added as a tester in Meta's "To" list (the WhatsApp Sandbox can only message numbers you've explicitly added)
- [x] Either `cloudflared` or `ngrok` installed on your laptop
- [x] Backend running (`uvicorn app.main:app --host 0.0.0.0 --port 8001`)

## Step 1 — Verify the adapter is mounted

After updating `.env`, restart the backend. You should see in the startup logs:
```
INFO     app.main: whatsapp adapter enabled at /whatsapp/webhook
```
If you see "disabled", at least one env var is still empty.

## Step 2 — Expose your backend to the internet

Meta can't reach `localhost:8001`. Run the tunnel helper:

```bash
./scripts/start-tunnel.sh
```

It'll print a public HTTPS URL like:
```
https://shaped-ranged-mr-bonds.trycloudflare.com
```

Keep that terminal open — closing it kills the tunnel.

## Step 3 — Point Meta at your webhook

1. https://developers.facebook.com/apps → your Sahulat app
2. Left sidebar → **WhatsApp** → **Configuration**
3. Find the **Webhook** card → **Edit**
4. Fill in:
   - **Callback URL**: `<your-tunnel-url>/whatsapp/webhook`
     e.g. `https://shaped-ranged-mr-bonds.trycloudflare.com/whatsapp/webhook`
   - **Verify token**: the exact string in your `WHATSAPP_VERIFY_TOKEN` env var
5. Click **Verify and Save**

If it fails:
- Token mismatch — re-check `.env` matches what you typed into Meta
- Tunnel dead — re-check the URL in your terminal still resolves
- Backend not running — `curl <tunnel-url>/health` should return ok

When successful, Meta shows the webhook URL with a green check.

## Step 4 — Subscribe to the "messages" event

Same Configuration page → in the **Webhook fields** section, find **messages** → click **Subscribe**.

## Step 5 — Send a test message from your phone

1. On WhatsApp, find the chat with the Meta test number (you should already have it from when you joined the sandbox)
2. Send: `Mujhe kal subah G-13 mein AC technician chahiye`
3. Watch the backend logs — you'll see:
   - `wa incoming: {...}` — Meta forwarded the message
   - `manager: Decision #1: parse_intent` etc. — agent pipeline running
   - `wa sent to=+923... status=200` — reply sent
4. On WhatsApp you receive a confirmation message in Roman Urdu

If the reply doesn't come:
- Backend logs — see if `_run_and_reply` errored out
- Token expired? Meta tokens last 24h on the Sandbox; regenerate from API Setup
- Quota exhausted? Look for 429 — the fallback path still replies but takes a few seconds

## How the flow works (debug map)

```
WhatsApp app → Meta servers → POST <tunnel>/whatsapp/webhook
                                       │
                                       ▼
                            FastAPI returns 200 immediately
                            (background task: process the message)
                                       │
                                       ▼
                            run_agent(text, session_id_for_this_phone)
                                       │
                                       ▼
                            Manager → Intake → Discovery → Ranking
                                  → Coordinator → Booking → Followup
                                       │
                                       ▼
                            Compose reply text from booking.confirmation_message
                                       │
                                       ▼
                            POST https://graph.facebook.com/.../messages
                            (Bearer = WHATSAPP_ACCESS_TOKEN)
                                       │
                                       ▼
                            Meta delivers to your phone via WhatsApp
```

The full reasoning trace is at `GET /trace/<session_id>` — but for WhatsApp the session_id is hidden inside `_wa_sessions` (keyed by phone number). The backend logs print it as `wa session=<id>`.

## Common pitfalls

| Symptom | Likely cause | Fix |
|---|---|---|
| "Verify and Save" 401s | verify token mismatch | Re-copy from `.env`, paste again |
| Webhook accepts but no reply ever | access token expired | Regenerate on Meta API Setup, paste new value into `.env`, restart backend |
| Reply takes 15+ seconds | Gemini quota — fallback path engaged | Either wait for daily reset or accept the latency for now |
| Meta says "Cannot deliver to this number" | Recipient not added as tester | Add your number to Meta's "To" list and re-verify it |
| Tunnel URL changes | cloudflared/ngrok URLs are ephemeral | If you stop & restart the tunnel, re-update Meta's webhook URL |

## When you're ready to record the demo

The WhatsApp adapter is impressive but **fragile** (depends on tunnel + token freshness + Meta uptime). For the official video, also have the mobile app open with **Demo Mode ON** as a guaranteed-working backup. The script in `docs/demo-script.md` already covers the mobile path; you can show WhatsApp as the "and the same agent answers WhatsApp too" final 15-second bonus.
