# How to test Sahulat (MVP — Intake Agent only)

This is the bare minimum end-to-end: type a service request on your phone, send it to the backend, see the parsed intent come back.

What's in this MVP:
- **Backend**: `/health` + `/intake` (1 agent — Intake)
- **Mobile app**: 1 screen (chat) — text input, send, response card

NOT in this MVP yet (will be added later): voice notes, Discovery / Ranking / Coordinator / Booking agents, map, reasoning trace screen, Supabase persistence.

---

## One-time prerequisites

### 1. Phone setup
- Android phone (or iPhone — works the same)
- Install **Expo Go** from Play Store / App Store

### 2. Same WiFi
- Phone and laptop **must be on the same WiFi network**
- If your laptop is on Ethernet and phone is on WiFi → use the WiFi adapter's IP, or move laptop to WiFi

### 3. Laptop tools (one-time)
```bash
# Python 3.10+ already required (you have it)
python3 --version

# Node + npm — Expo needs these
node --version    # need v18+
npm --version
```

If Node is missing:
```bash
sudo apt install nodejs npm
# Or use nvm — preferred for keeping versions current
```

---

## Step 1 — Start the backend (laptop, terminal 1)

```bash
cd "/home/omen-097/Work/LP Agentic Pipeline/Services/sahulat/backend"
source .venv/bin/activate
uvicorn app.main:app --host 0.0.0.0 --port 8001
```

You should see something like:
```
INFO:     Uvicorn running on http://0.0.0.0:8001
INFO:     Application startup complete.
```

**Important:** `--host 0.0.0.0` (not `127.0.0.1`) so your phone can reach it over the LAN.

### Verify the backend is up (terminal 2, optional)

```bash
curl http://localhost:8001/health
```
Expected: `{"status":"ok","service":"sahulat-backend",...}`

Test the intake:
```bash
curl -X POST http://localhost:8001/intake \
  -H "Content-Type: application/json" \
  -d '{"text": "Mujhe kal subah G-13 mein AC technician chahiye"}'
```
Expected: JSON with `service_type=ac_technician`, `location=G-13`, etc. Latency ~1.5–2.5s (real Gemini call).

---

## Step 2 — Find your laptop's LAN IP

```bash
hostname -I | awk '{print $1}'
```

Currently scaffolded as `192.168.100.93`. If yours is different, edit:
`mobile/src/services/api.ts` → change `DEFAULT_BACKEND_URL`

Or set an env var when starting Expo (no code change needed):
```bash
export EXPO_PUBLIC_BACKEND_URL=http://<your-ip>:8001
```

---

## Step 3 — Start Expo (laptop, terminal 2)

```bash
cd "/home/omen-097/Work/LP Agentic Pipeline/Services/sahulat/mobile"
npx expo start
```

A QR code appears in the terminal. Two important options shown:
- **Tunnel mode** (press `t` in the Expo terminal) — works over the internet without same-WiFi requirement, but slower
- **LAN mode** (default) — fastest, requires same WiFi

If you can't use the same WiFi or LAN mode fails:
```bash
npx expo start --tunnel
```

---

## Step 4 — Open the app on your phone

1. Open **Expo Go** on the phone
2. Tap **"Scan QR code"**
3. Point at the QR in the laptop terminal
4. Wait 10–30 seconds for first bundle
5. The Sahulat app opens

### Sanity check on first open

Top of the screen shows the backend URL + status indicator:
- **● up** (green) — backend reachable
- **● down** (red) — backend unreachable. Check: same WiFi? Backend running? Right IP?

---

## Step 5 — Try a request

Three suggestion chips show on the empty state. Tap one, or type your own:

| Try this | What you should see in response |
|---|---|
| `Mujhe kal subah G-13 mein AC technician chahiye` | service=ac_technician, location=G-13, language=roman_urdu |
| `urgent! water leak in kitchen DHA Karachi` | service=plumber, urgency=emergency, language=english |
| `need math tutor for my son in Gulberg, budget 5000` | service=tutor, location=Gulberg, budget=5000 |

Each round-trip is ~1.5–2.5s (real Gemini API call).

---

## Common issues

### "● down" on the backend status

- Phone not on same WiFi as laptop → fix WiFi or use `--tunnel`
- Backend not running → restart with `uvicorn app.main:app --host 0.0.0.0 --port 8001`
- Wrong IP in `api.ts` → run `hostname -I` again and update
- Linux firewall blocking port 8001:
  ```bash
  sudo ufw allow 8001/tcp
  ```

### "Backend error 502: Intake agent failed"

The Gemini call failed. Check:
- `.env` has a valid `GEMINI_API_KEY`
- Backend terminal shows the full traceback — usually a quota / API key issue

### Expo Go shows "Network response timed out"

Either backend is down or IP is wrong. Same as "● down" fixes.

### Hot reload not working

Save the file → if no reload: press `r` in the Expo terminal to manually reload.

---

## Stopping everything

- **Backend**: `Ctrl-C` in the uvicorn terminal
- **Expo**: `Ctrl-C` in the Expo terminal
- **Expo Go app on phone**: close normally, it doesn't keep anything running

---

## What's next (not in this MVP)

When you (or Antigravity in the other folder) implement more, the same setup works:
- Voice notes → adds `expo-av` + `/intake-voice` endpoint
- More agents → adds `/discover`, `/coordinate`, `/book` endpoints + new screens
- Supabase persistence → backend writes traces to DB (no UX change)
- APK build → `eas build --platform android --profile preview` (cloud build, no Android Studio)
