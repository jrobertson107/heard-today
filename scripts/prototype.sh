#!/usr/bin/env bash
#
# Launch the Heard Today prototype: web viewer + microphone listener + a fast
# refresh loop, all together. Ctrl-C stops all three cleanly.
#
# Usage:
#   ./scripts/prototype.sh              # real BirdNET mic detection
#   ./scripts/prototype.sh --replay     # fake garden birds (no BirdNET needed)
#
# Options via env:
#   PORT=8000        web viewer port
#   INTERVAL=60      seconds between poster refreshes (prototype cadence)
#   HEARD_MIN_CONFIDENCE=0.5   lower to catch more (noisier) detections

set -euo pipefail
cd "$(dirname "$0")/.."

PORT="${PORT:-8000}"
INTERVAL="${INTERVAL:-60}"
VENV=".venv/bin"
MODE="mic"
LISTEN_FLAGS=()

if [[ "${1:-}" == "--replay" ]]; then
  MODE="replay"
  LISTEN_FLAGS=(--replay)
fi

# Keep all runtime data in one obvious place inside the repo for prototyping.
export HEARD_DATA_DIR="${HEARD_DATA_DIR:-$PWD/var}"
mkdir -p "$HEARD_DATA_DIR"

# Work out a LAN IP for the phone URL (best-effort).
LAN_IP="$(ipconfig getifaddr en0 2>/dev/null || ipconfig getifaddr en1 2>/dev/null || echo 127.0.0.1)"

pids=()
cleanup() {
  echo ""
  echo "Stopping prototype…"
  for pid in "${pids[@]}"; do
    kill "$pid" 2>/dev/null || true
  done
  wait 2>/dev/null || true
  echo "Done."
}
trap cleanup INT TERM EXIT

echo "──────────────────────────────────────────────────────────"
echo "  Heard Today — prototype ($MODE)"
echo "  Data:      $HEARD_DATA_DIR"
echo "  Viewer:    http://localhost:$PORT/"
echo "  On phone:  http://$LAN_IP:$PORT/   (same Wi-Fi)"
echo "  Refresh:   every ${INTERVAL}s"
echo "  Ctrl-C to stop everything."
echo "──────────────────────────────────────────────────────────"

# 1. Web viewer
"$VENV/heard" serve --port "$PORT" &
pids+=($!)

# 2. Listener (mic or replay) — records detections continuously.
# Note: "${arr[@]}" on an empty array trips `set -u` on bash 3.2 (macOS), so we
# expand defensively.
"$VENV/heard" listen ${LISTEN_FLAGS[@]+"${LISTEN_FLAGS[@]}"} &
pids+=($!)

# 3. Refresh loop — composes + renders + publishes to the viewer
"$VENV/heard" run --web --interval "$INTERVAL" &
pids+=($!)

# Wait on all background jobs; Ctrl-C triggers cleanup.
wait
