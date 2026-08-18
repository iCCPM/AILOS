#!/bin/sh
# Restore an archive into a target DSN (default: must be ailos_test_*).
set -eu
ROOT="$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)"
ENV_FILE="${AILOS_ENV_FILE:-/etc/ailos/ailos.env}"
ARCHIVE="${1:?usage: restore.sh /path/to/ailos-YYYYMMDDTHHMMSSZ}"
# shellcheck disable=SC1090
set -a
. "$ENV_FILE"
set +a
exec "$ROOT/.venv/bin/python" -m ailos_api.backup_restore restore --archive "$ARCHIVE"
