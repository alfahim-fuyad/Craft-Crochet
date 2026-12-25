#!/usr/bin/env bash
# Start command for PaaS hosting (hostless.app / Render / Railway).
# Run with:  bash start.sh
#
# Same tuned configuration as the Procfile:
#   --preload                load the app ONCE and share it between workers via
#                            copy-on-write (big RAM saving with 2 workers —
#                            before, each worker loaded Django separately)
#   --workers (default 2)    override with WEB_CONCURRENCY=1 on tiny free tiers
#   --threads 2              requests in parallel without extra worker RAM
#   --max-requests (+jitter) workers recycle periodically, capping leaks
# If the platform injects $PORT we bind to it, otherwise 8000.
set -e
WORKERS="${WEB_CONCURRENCY:-2}"
exec gunicorn craft_crochet.wsgi:application \
  --bind "0.0.0.0:${PORT:-8000}" \
  --workers "$WORKERS" --threads 2 \
  --preload --max-requests 1000 --max-requests-jitter 50 \
  --timeout 60 --log-level warn "$@"
