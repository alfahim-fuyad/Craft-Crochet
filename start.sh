#!/usr/bin/env bash
# Start command for PaaS hosting (hostless.app / Render / Railway).
# Run with:  bash start.sh
# Uses gunicorn defaults (1 worker — lowest RAM, fits free tiers).
# If the platform injects $PORT we bind to it, otherwise 8000.
set -e
exec gunicorn craft_crochet.wsgi:application --bind "0.0.0.0:${PORT:-8000}" "$@"
