"""WSGI config for Crochet with Ema."""
import os
from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "craft_crochet.settings")
application = get_wsgi_application()
