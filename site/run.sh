#!/usr/bin/env bash
# Local run. For the public server use the gunicorn command in site/README.md.
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONPATH="$PWD:$PWD/site${PYTHONPATH:+:$PYTHONPATH}"
export ADMIN_PASSWORD="${ADMIN_PASSWORD:-change-me}"
export PORT="${PORT:-8099}"
exec python3 site/app.py
