#!/usr/bin/env bash
set -euo pipefail
backend="$(cd "$(dirname "$0")" && pwd)"
frontend="$(cd "$backend/../sv_frontend" && pwd)"

case "${1:-}" in
  --env)
    export SANTA_DEMO_ENV_FILE="$frontend/.env"
    if [[ ! -r "$SANTA_DEMO_ENV_FILE" ]]; then
      echo "Missing sv_frontend/.env (ELEVEN_LABS_API)." >&2
      exit 1
    fi
    if [[ -z "${ELEVENLABS_AGENT_ID:-}" ]]; then
      if [[ ! -s "$backend/.env.demo-agent" ]]; then
        echo "Set ELEVENLABS_AGENT_ID to your private Santa agent ID." >&2
        exit 1
      fi
      ELEVENLABS_AGENT_ID="$(<"$backend/.env.demo-agent")"
    fi
    export ELEVENLABS_AGENT_ID
    ;;
  "") unset SANTA_DEMO_ENV_FILE ;;
  *) echo "Usage: $0 [--env]" >&2; exit 2 ;;
esac

cd "$backend"
uv sync --locked
# Pre-set the dotenv variable so Bun and Next.js cannot import its value into
# the frontend process. Only the backend's explicit file reader needs it.
(cd "$frontend" && ELEVEN_LABS_API='' bun install --frozen-lockfile)

api_pid=""
web_pid=""
cleanup() {
  for pid in "$web_pid" "$api_pid"; do
    if [[ -n "$pid" ]]; then kill "$pid" 2>/dev/null || true; fi
  done
  for ((i=0; i<50; i++)); do
    if ! kill -0 "${api_pid:-0}" 2>/dev/null && ! kill -0 "${web_pid:-0}" 2>/dev/null; then break; fi
    sleep 0.1
  done
  for pid in "$web_pid" "$api_pid"; do
    if [[ -n "$pid" ]]; then kill -KILL "$pid" 2>/dev/null || true; fi
  done
  wait || true
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000 --timeout-graceful-shutdown 3 &
api_pid=$!
(cd "$frontend" && exec env -u SANTA_DEMO_ENV_FILE -u ELEVENLABS_AGENT_ID \
  ELEVEN_LABS_API='' node node_modules/next/dist/bin/next dev --hostname 127.0.0.1 --port 3000) &
web_pid=$!
echo "Open http://localhost:3000 when Next.js reports Ready. Press Ctrl+C here to stop both servers."
# macOS ships Bash 3, which does not have wait -n.
while kill -0 "$api_pid" 2>/dev/null && kill -0 "$web_pid" 2>/dev/null; do sleep 1; done
exit 1
