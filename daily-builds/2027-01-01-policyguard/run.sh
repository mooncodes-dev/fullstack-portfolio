#!/usr/bin/env bash
# PolicyGuard v1.0.0 실행 래퍼
set -euo pipefail
cd "$(dirname "$0")"
export POLICYGUARD_HOST="${POLICYGUARD_HOST:-127.0.0.1}"
export POLICYGUARD_PORT="${POLICYGUARD_PORT:-8798}"
export POLICYGUARD_DB="${POLICYGUARD_DB:-policyguard.db}"
exec python3 backend/server.py "$@"
