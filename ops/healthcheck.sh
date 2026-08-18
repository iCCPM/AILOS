#!/bin/sh
# TP-43 healthcheck — API loopback + Postgres ping. Secrets stay in env file.
set -eu
ENV_FILE="${AILOS_ENV_FILE:-/etc/ailos/ailos.env}"
if [ -f "$ENV_FILE" ]; then
  # shellcheck disable=SC1090
  set -a
  . "$ENV_FILE"
  set +a
fi
BASE="${AILOS_HEALTH_URL:-http://127.0.0.1:8000}"
body="$(curl -fsS "$BASE/health")"
printf '%s\n' "$body"
echo "$body" | grep -Eq '"status": ?"ok"'
echo "$body" | grep -Eq '"postgres": ?"ok"'
ROOT="$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)"
exec "$ROOT/.venv/bin/python" -m ailos_api.backup_restore ping-db
