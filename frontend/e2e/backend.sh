#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p .auth
auth="$PWD/.auth"
gitlab="$PWD/gitlab.py"
cd ../../backend
export KB_DATABASE_URL="${E2E_DATABASE_URL:-postgresql+psycopg://sdlc:sdlc@localhost:5432/sdlc_e2e}"
export KB_AUTH_MODE=password
export KB_COOKIE_SECURE=false
export KB_DEMO_REPLAY="../samples/synthetic/replay.json"
export KB_GUARD_CONFIG="../config/guard.yaml"
export KB_SECRET_KEY="e2e-secret-key-e2e-secret-key-1234"
export KB_RAW_STORE_DIR="$(mktemp -d)"
export KB_LOG_LEVEL=WARNING
uv run python - <<'PY'
import os

from sqlalchemy import create_engine, text

with create_engine(os.environ["KB_DATABASE_URL"]).begin() as conn:
    conn.execute(text("DROP SCHEMA public CASCADE"))
    conn.execute(text("CREATE SCHEMA public"))
PY
uv run alembic upgrade head
uv run kb create-admin qt01 --name "Quản Trị" > "$auth/admin.txt"
uv run python "$gitlab" &
gitlab_pid=$!
uv run python -m sdlc_brain worker &
worker=$!
trap 'kill "$worker" "$gitlab_pid"' EXIT
uv run python -m sdlc_brain api --host 127.0.0.1 --port 8000
