web: gunicorn craft_crochet.wsgi:application --workers 2 --threads 2 --preload --max-requests 1000 --max-requests-jitter 50 --timeout 60 --log-level warn
release: python manage.py migrate --no-input && python manage.py ensure_superuser && python manage.py collectstatic --no-input && python manage.py seed_demo_products && python manage.py generate_webp
