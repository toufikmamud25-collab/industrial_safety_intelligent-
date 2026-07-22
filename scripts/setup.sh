#!/usr/bin/env sh
set -eu
[ -f backend/.env ] || cp backend/.env.example backend/.env
python -m venv backend/.venv
. backend/.venv/bin/activate
pip install -r backend/requirements.txt
cd frontend && npm ci && cd ..
echo "Setup complete. Run scripts/start-dev.sh"
