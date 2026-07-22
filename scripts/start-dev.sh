#!/usr/bin/env sh
set -eu
trap 'kill 0' EXIT
. backend/.venv/bin/activate
(cd backend && uvicorn app.main:app --reload --host 0.0.0.0 --port 8000) &
(cd frontend && npm run dev -- --host 0.0.0.0) &
wait
