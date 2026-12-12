web: gunicorn craft_crochet.wsgi:application --workers 2 --threads 2 --max-requests 1000 --max-requests-jitter 50 --log-level warn
release: python manage.py migrate --no-input && python manage.py ensure_superuser && python manage.py collectstatic --no-input
