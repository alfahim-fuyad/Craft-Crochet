"""Per-request current language for template filters.

Django filters never receive the context, so the context processor stores
the active language here (thread-local) and the `tr` / `tr_html` filters
read it back. Requests on different threads never see each other's value.
"""
import threading

_local = threading.local()


def set_lang(lang):
    _local.lang = "bn" if lang == "bn" else "en"


def get_lang():
    return getattr(_local, "lang", "en")
