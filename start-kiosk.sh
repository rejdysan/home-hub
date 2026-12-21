#!/bin/sh
# Launch from the logged-in desktop so Chromium inherits its Wayland or X session.
set -eu
cd "$(dirname "$0")"
port=${PORT:-}
if [ -z "$port" ] && [ -f .env ]; then
    port=$(sed -nE 's/^[[:space:]]*PORT[[:space:]]*=[[:space:]]*([0-9]+).*/\1/p' .env | tail -n 1)
fi
origin="http://127.0.0.1:${port:-8000}"
browser=$(command -v chromium || command -v chromium-browser) || {
    echo 'Chromium is required' >&2
    exit 1
}
# The page works even if MQTT is down. Check for HTTP readiness independently.
until curl -fs --max-time 3 "$origin/api/config" >/dev/null; do
    sleep 3
done
exec "$browser" --kiosk --no-first-run --no-default-browser-check \
    --user-data-dir="$HOME/.config/homehub-kiosk" "$origin/?kiosk=1"
