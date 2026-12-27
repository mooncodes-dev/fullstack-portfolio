#!/usr/bin/env bash
# SiteLedger v1.0.0 — 루프백(127.0.0.1) 전용 로컬 서버 실행 스크립트
set -euo pipefail
cd "$(dirname "$0")"

HOST="${SITELEDGER_HOST:-127.0.0.1}"
PORT="${SITELEDGER_PORT:-8795}"
DB="${SITELEDGER_DB:-siteledger.db}"

exec python3 backend/server.py --host "$HOST" --port "$PORT" --db "$DB" "$@"
