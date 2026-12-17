"""ASGI config for Crochet with Ema."""
import os
from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "craft_crochet.settings")
application = get_asgi_application()
