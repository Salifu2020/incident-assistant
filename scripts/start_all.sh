#!/usr/bin/env bash
# Run the FastAPI backend and the Streamlit UI in one container.
# Public port: $PORT (Railway) or 7860 (Hugging Face Spaces). The API stays on localhost.
set -uo pipefail

UI_PORT="${PORT:-7860}"
API_PORT="${API_PORT:-8000}"
if [ "$UI_PORT" = "$API_PORT" ]; then
  API_PORT=$((API_PORT + 1))
fi
export API_URL="http://127.0.0.1:${API_PORT}"

if [ -z "${JWT_SECRET_KEY:-}" ]; then
  echo "WARNING: JWT_SECRET_KEY is not set. Using a temporary key; users are signed out on every restart."
  JWT_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
  export JWT_SECRET_KEY
fi

echo "Starting API on 127.0.0.1:${API_PORT}"
PORT="$API_PORT" python run.py api &
API_PID=$!

# Give the API a head start so the first page load does not show "backend unreachable".
# The UI still starts if this times out; it reports the problem on screen.
for _ in $(seq 1 90); do
  if python -c "import urllib.request; urllib.request.urlopen('${API_URL}/healthz', timeout=2)" 2>/dev/null; then
    echo "API is up."
    break
  fi
  if ! kill -0 "$API_PID" 2>/dev/null; then
    echo "API process exited during startup." >&2
    exit 1
  fi
  sleep 1
done

echo "Starting UI on 0.0.0.0:${UI_PORT}"
python -m streamlit run src/app.py \
  --server.port "$UI_PORT" \
  --server.address 0.0.0.0 \
  --server.headless true &
UI_PID=$!

trap 'kill "$API_PID" "$UI_PID" 2>/dev/null; exit 0' TERM INT

# If either service dies, stop the other and exit so the host restarts the container.
wait -n
STATUS=$?
echo "A service exited (status ${STATUS}); shutting down." >&2
kill "$API_PID" "$UI_PID" 2>/dev/null
exit "$STATUS"
