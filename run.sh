#!/usr/bin/env bash
# Starts the sandbox (port 9000) and the hub (port 8000). Needs PostgreSQL; see README.
set -euo pipefail
cd "$(dirname "$0")"
[ -f .env ] && { set -a; . ./.env; set +a; }
python -m uvicorn sandbox.app:app --port 9000 --log-level warning & A=$!
python -m uvicorn hub.app:app --port 8000 --log-level warning & B=$!
trap 'kill $A $B 2>/dev/null' EXIT
echo "Sandbox: http://127.0.0.1:9000   Console: http://127.0.0.1:8000 (admin / handoff-demo)"
wait
