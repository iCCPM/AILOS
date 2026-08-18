#!/bin/sh
# Daily backup: timestamped dir + SHA256SUMS. Requires /etc/ailos/ailos.env.
set -eu
umask 077
ROOT="$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)"
ENV_FILE="${AILOS_ENV_FILE:-/etc/ailos/ailos.env}"
# shellcheck disable=SC1090
set -a
. "$ENV_FILE"
set +a
OUT="${AILOS_BACKUP_ROOT:-/var/backups/ailos}"
mkdir -p "$OUT"
exec "$ROOT/.venv/bin/python" -m ailos_api.backup_restore backup --out "$OUT"
