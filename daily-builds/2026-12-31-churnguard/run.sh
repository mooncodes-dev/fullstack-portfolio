#!/usr/bin/env bash
# ChurnGuard v1.0.0 — 루프백(127.0.0.1) 전용 로컬 리텐션 콘솔 실행 스크립트
set -euo pipefail
cd "$(dirname "$0")"
HOST="${CHURNGUARD_HOST:-127.0.0.1}"
PORT="${CHURNGUARD_PORT:-8797}"
DB="${CHURNGUARD_DB:-churnguard.db}"
exec python3 backend/server.py --host "$HOST" --port "$PORT" --db "$DB" "$@"
