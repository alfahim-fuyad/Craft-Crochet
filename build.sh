#!/usr/bin/env bash
# Build command for PaaS hosting (hostless.app / Render / Railway).
# Run with:  bash build.sh
set -e
pip install -r requirements.txt
python manage.py migrate --no-input
python manage.py ensure_superuser
python manage.py collectstatic --no-input
