#!/usr/bin/env bash
# Build command for PaaS hosting (hostless.app / Render / Railway).
# Run with:  bash build.sh
set -e
pip install -r requirements.txt
python manage.py migrate --no-input
# --reset-password: if the superuser already exists, sync its password from
# DJANGO_SUPERUSER_PASSWORD so the Render env stays the source of truth.
python manage.py ensure_superuser --reset-password
python manage.py collectstatic --no-input
# Idempotent: creates 3 demo products with images only if they don't exist yet.
python manage.py seed_demo_products
# Idempotent: WebP variants for every local media image so smart_img serves
# right-sized, fast-loading images (no-op when Cloudinary storage is active).
python manage.py generate_webp
