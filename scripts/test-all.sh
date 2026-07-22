#!/usr/bin/env sh
set -eu
(cd backend && pytest -q)
(cd frontend && npm ci && npm run build)
