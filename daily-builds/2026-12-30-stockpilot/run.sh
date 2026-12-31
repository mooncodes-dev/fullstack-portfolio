#!/usr/bin/env bash
# StockPilot v1.0.0 — 루프백(127.0.0.1) 전용 로컬 서버 실행 스크립트
set -euo pipefail
cd "$(dirname "$0")"
HOST="${STOCKPILOT_HOST:-127.0.0.1}"
PORT="${STOCKPILOT_PORT:-8796}"
DB="${STOCKPILOT_DB:-stockpilot.db}"
exec python3 backend/server.py --host "$HOST" --port "$PORT" --db "$DB" "$@"
