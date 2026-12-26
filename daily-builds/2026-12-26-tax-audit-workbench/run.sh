#!/usr/bin/env bash
# LedgerGuard 실행 스크립트 (macOS / Linux)
# 사용법: ./run.sh [--port 8765] [--db data/ledgerguard.db]
set -euo pipefail
cd "$(dirname "$0")"

HOST="${LEDGERGUARD_HOST:-127.0.0.1}"
PORT="${LEDGERGUARD_PORT:-8765}"

if ! command -v python3 >/dev/null 2>&1; then
  echo "[오류] python3가 필요합니다 (Python 3.10 이상)." >&2
  exit 1
fi

exec python3 backend/server.py --host "$HOST" --port "$PORT" "$@"
