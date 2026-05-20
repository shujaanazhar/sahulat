#!/usr/bin/env bash
#
# Expose the local Sahulat backend to the public internet so Meta can reach
# the WhatsApp webhook. Tries cloudflared first (no signup required), falls
# back to ngrok if installed.
#
# Usage:
#   ./scripts/start-tunnel.sh           # tunnel to default port 8001
#   ./scripts/start-tunnel.sh 9000      # tunnel to a custom port
#
# Once running, the script prints the public URL. Paste it into Meta:
#   developers.facebook.com → your app → WhatsApp → Configuration → Webhook
#   Callback URL: <public-url>/whatsapp/webhook
#   Verify token: same value as WHATSAPP_VERIFY_TOKEN in .env
#   Subscribe to: "messages" event
#
# Then send a WhatsApp message from your Pakistani number (added as tester)
# to the Meta test number. The full 7-agent pipeline runs and replies.
#
# Stop the tunnel with Ctrl+C.

set -euo pipefail

PORT="${1:-8001}"
LOCAL_URL="http://localhost:${PORT}"

echo "===================================================================="
echo " Sahulat tunnel — exposing ${LOCAL_URL} to the public internet"
echo "===================================================================="

# Sanity: is the backend actually listening?
if ! curl -fsS "${LOCAL_URL}/health" >/dev/null 2>&1; then
  echo
  echo "WARNING: backend not responding at ${LOCAL_URL}/health"
  echo "Start it first in another terminal:"
  echo "  cd backend && source .venv/bin/activate && uvicorn app.main:app --host 0.0.0.0 --port ${PORT}"
  echo
fi

# Prefer cloudflared (no signup, instant public URL).
if command -v cloudflared >/dev/null 2>&1; then
  echo "Using cloudflared tunnel..."
  echo
  echo "After it boots, look for a line like:"
  echo "  https://<random>.trycloudflare.com"
  echo
  echo "Your webhook URL for Meta will be:"
  echo "  https://<random>.trycloudflare.com/whatsapp/webhook"
  echo
  exec cloudflared tunnel --url "${LOCAL_URL}"
fi

# Fall back to ngrok if available.
if command -v ngrok >/dev/null 2>&1; then
  echo "cloudflared not found; using ngrok..."
  echo "(If you haven't run 'ngrok config add-authtoken <token>' yet,"
  echo " sign up free at https://ngrok.com first.)"
  echo
  echo "After it boots, look for a line like:"
  echo "  Forwarding   https://<random>.ngrok-free.app -> http://localhost:${PORT}"
  echo
  echo "Your webhook URL for Meta will be:"
  echo "  https://<random>.ngrok-free.app/whatsapp/webhook"
  echo
  exec ngrok http "${PORT}"
fi

# Nothing installed — give clear install hints.
cat <<'EOF'
ERROR: neither cloudflared nor ngrok is installed.

Install ONE of these (pick whichever is faster):

  cloudflared (recommended, no signup):
    Linux:
      curl -L --output cloudflared.deb https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64.deb
      sudo dpkg -i cloudflared.deb
    macOS:
      brew install cloudflared

  ngrok:
    Linux:
      sudo snap install ngrok
      ngrok config add-authtoken <free token from ngrok.com>
    macOS:
      brew install ngrok

Then re-run this script.
EOF
exit 1
