"""
Django settings for Crochet with Ema — Handmade E-commerce.

Optimized for low RAM, minimum storage and fast performance.
Environment-driven: SQLite + local media in dev; Neon PostgreSQL +
Cloudinary image storage in production (DATABASE_URL / CLOUDINARY_URL).
"""
from pathlib import Path
import os

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
except ImportError:
    pass

BASE_DIR = Path(__file__).resolve().parent.parent

# --- Core ---
SECRET_KEY = os.environ.get(
    "DJANGO_SECRET_KEY", "dev-insecure-craft-crochet-secret-change-in-prod-32chars"
)
DEBUG = os.environ.get("DJANGO_DEBUG", "True").lower() in ("1", "true", "yes")
ALLOWED_HOSTS = os.environ.get(
    "DJANGO_ALLOWED_HOSTS",
    "localhost,127.0.0.1,0.0.0.0,.onrender.com,.replit.dev,.hostless.app",
).split(",")

RENDER_EXTERNAL_HOSTNAME = os.environ.get("RENDER_EXTERNAL_HOSTNAME")
if RENDER_EXTERNAL_HOSTNAME:
    ALLOWED_HOSTS += [RENDER_EXTERNAL_HOSTNAME]

CSRF_TRUSTED_ORIGINS = [
    origin.strip()
    for origin in os.environ.get(
        "DJANGO_CSRF_TRUSTED_ORIGINS",
        "https://*.hostless.app,https://*.onrender.com,https://*.replit.dev",
    ).split(",")
    if origin.strip()
]

# --- Applications ---
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Local apps
    "core",
    "store",
    "accounts",
    "blog",
    "dashboard",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.gzip.GZipMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "craft_crochet.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "core.context_processors.site_context",
                "store.context_processors.cart_context",
                "dashboard.context_processors.dashboard_badges",
            ],
        },
    },
]

WSGI_APPLICATION = "craft_crochet.wsgi.application"
ASGI_APPLICATION = "craft_crochet.asgi.application"

# --- Database ---
# Neon PostgreSQL: set DATABASE_URL in .env / environment, e.g.
#   DATABASE_URL=postgresql://user:pass@ep-name-pooler.eu-central-1.aws.neon.tech/neondb?sslmode=require
# Leave unset to use local SQLite (development).
DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()
if DATABASE_URL:
    import dj_database_url

    DATABASES = {"default": dj_database_url.parse(DATABASE_URL, conn_max_age=60)}
    if DATABASES["default"]["ENGINE"].endswith("postgresql"):
        # Neon requires TLS; allow overriding via PG_SSLMODE (disable/require/verify-full)
        DATABASES["default"].setdefault("OPTIONS", {})
        DATABASES["default"]["OPTIONS"]["sslmode"] = os.environ.get("PG_SSLMODE", "require")
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }

# --- Password validation ---
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
     "OPTIONS": {"min_length": 8}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# --- Internationalization ---
LANGUAGE_CODE = "en-us"
TIME_ZONE = "Asia/Dhaka"
USE_I18N = True
USE_TZ = True

# --- Static & Media ---
# CDN (optional): set CDN_URL to the base URL of a pull-zone CDN in front of
# the site (e.g. CDN_URL=https://cdn.example.com) and every {% static %} /
# /media/ URL is served from the CDN edge automatically — zero code changes
# needed. The CDN must proxy to this app (Hostless sits behind it as origin).
# Leave unset to serve everything from the app itself, exactly as before.
CDN_URL = os.environ.get("CDN_URL", "").strip().rstrip("/")

STATIC_URL = f"{CDN_URL}/static/" if CDN_URL else "/static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"

_WHITENOISE_BACKEND = (
    "whitenoise.storage.CompressedManifestStaticFilesStorage"
    if not DEBUG
    else "whitenoise.storage.CompressedStaticFilesStorage"
)

# In production, Whitenoise serves only the hashed files listed in the
# manifest — dropping source copies from memory/disk at boot (lower RAM).
# Safe here because every static reference in templates/CSS goes through
# {% static %} (verified: no hardcoded /static/ URLs).
WHITENOISE_KEEP_ONLY_FILES = not DEBUG

# --- Media storage ---
# Cloudinary: set CLOUDINARY_URL in .env / environment, e.g.
#   CLOUDINARY_URL=cloudinary://<api_key>:<api_secret>@<cloud_name>
# All ImageField uploads (products, categories, blog covers, reviews) then go
# straight to Cloudinary; text/data lives in Neon Postgres (DATABASE_URL).
# NOTE: the plain `cloudinary` pip package ships NO Django storage backend —
# "cloudinary.storage.CloudinaryMediaStorage" (used before) does not exist in
# any release, which made every product upload 500. The working backend comes
# from the `django-cloudinary-storage` package (see requirements.txt).
CLOUDINARY_URL = os.environ.get("CLOUDINARY_URL", "").strip()
if CLOUDINARY_URL:
    INSTALLED_APPS += ["cloudinary_storage"]
    STORAGES = {
        "default": {"BACKEND": "cloudinary_storage.storage.MediaCloudinaryStorage"},
        "staticfiles": {"BACKEND": _WHITENOISE_BACKEND},
    }
else:
    STORAGES = {
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {"BACKEND": _WHITENOISE_BACKEND},
    }

MEDIA_URL = f"{CDN_URL}/media/" if CDN_URL else "/media/"
MEDIA_ROOT = BASE_DIR / "media"

# Default primary key field type
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Auth
LOGIN_URL = "accounts:login"
LOGIN_REDIRECT_URL = "accounts:profile"
LOGOUT_REDIRECT_URL = "core:home"

# --- Email (SMTP) — every value comes from the environment (.env / hosting) ---
# unset EMAIL_BACKEND → console output in DEBUG, real SMTP in production.
_EMAIL_BACKEND_ENV = os.environ.get("EMAIL_BACKEND", "").strip()
EMAIL_BACKEND = _EMAIL_BACKEND_ENV or (
    "django.core.mail.backends.console.EmailBackend" if DEBUG
    else "django.core.mail.backends.smtp.EmailBackend"
)
EMAIL_HOST = os.environ.get("EMAIL_HOST", "smtp.gmail.com")
EMAIL_PORT = int(os.environ.get("EMAIL_PORT", "587"))
EMAIL_USE_TLS = os.environ.get("EMAIL_USE_TLS", "True").lower() in ("1", "true", "yes")
EMAIL_USE_SSL = os.environ.get("EMAIL_USE_SSL", "False").lower() in ("1", "true", "yes")
EMAIL_HOST_USER = os.environ.get("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD", "")
DEFAULT_FROM_EMAIL = os.environ.get("DEFAULT_FROM_EMAIL", EMAIL_HOST_USER or "Crochet with Ema <no-reply@craftswithemma.com>")

# --- Google Sign-In (OAuth 2.0) ---
# Create credentials at https://console.cloud.google.com/apis/credentials
# (type: Web application, authorized redirect URI: https://<domain>/accounts/google/callback/).
# Leave GOOGLE_CLIENT_ID empty to hide the Google button everywhere.
GOOGLE_CLIENT_ID = os.environ.get("GOOGLE_CLIENT_ID", "").strip()
GOOGLE_CLIENT_SECRET = os.environ.get("GOOGLE_CLIENT_SECRET", "").strip()

# Password-reset links are single-use and expire after 2 hours
# (Django also invalidates the token the moment the password changes).
PASSWORD_RESET_TIMEOUT = 60 * 60 * 2

# --- Site identity ---
SITE_NAME = "Crochet with Ema"
SITE_TAGLINE = "Handmade Goods, Made with Love"
SITE_EMAIL = "md.alfahim.fuyad@gmail.com"
SITE_PHONE = "+880 1338136424"
SITE_WHATSAPP = "8801338136424"
SITE_FACEBOOK = "https://www.facebook.com/profile.php?id=61586488530262"
FREE_SHIPPING_THRESHOLD = 1000  # ৳1,000+ orders: FREE delivery (rewards program)
DEFAULT_SHIPPING_CHARGE = 80
CURRENCY = "৳"

# Behind TLS-terminating reverse proxies (hostless.app, Render, etc.) the edge
# forwards requests to Django as plain HTTP and sets X-Forwarded-Proto.
# Trusting this header makes request.is_secure() return True for HTTPS traffic,
# which prevents the SECURE_SSL_REDIRECT 301 -> HTTP -> 301 redirect loop
# (ERR_TOO_MANY_REDIRECTS). Harmless locally: without a proxy the header is
# absent and is_secure() falls back to normal detection.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# --- Performance tuning (low RAM) ---
DATA_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024  # 5 MB
FILE_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024

# Efficient image handling
# 1600px cap keeps uploaded photos sharp on high-DPR phone screens: the
# product page renders the main image ~900 CSS px wide (~1800 physical px on
# a 2x display), so an 800px source looked blurry there. RAM stays safe — a
# 1600×1600 bitmap is ~7.7 MB and inputs above ~40 MP are skipped anyway.
IMAGE_MAX_SIZE = (1600, 1600)
IMAGE_THUMB_SIZE = (400, 400)
IMAGE_QUALITY = 82

# Caching (memory-light: local memory only)
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "craft-crochet-cache",
        "TIMEOUT": 300,
        "OPTIONS": {"MAX_ENTRIES": 500},
    }
}

# Session tuning — low RAM
SESSION_COOKIE_AGE = 7 * 24 * 60 * 60  # 7 days
SESSION_SAVE_EVERY_REQUEST = False
# cached_db: session reads are served from the local cache (0 DB round trips
# on a warm hit) and fall back to the database only on a miss, with DB writes
# unchanged. With a remote database (Neon) plain db sessions cost one full
# network round trip on EVERY request; cached_db removes that latency while
# keeping sessions durable in the DB exactly as before.
SESSION_ENGINE = "django.contrib.sessions.backends.cached_db"

# Security (production only)
if not DEBUG:
    SECURE_SSL_REDIRECT = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_BROWSER_XSS_FILTER = True
    SECURE_CONTENT_TYPE_NOSNIFF = True
    X_FRAME_OPTIONS = "DENY"
    SECURE_HSTS_SECONDS = 60 * 60 * 24 * 365
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True

# Pagination
PRODUCTS_PER_PAGE = 12
BLOG_POSTS_PER_PAGE = 6
DASHBOARD_PER_PAGE = 20

# Logging — minimal, file-free in dev
LOGGING = {
    "version": 1,
    "disable_existing_loggers": True,
    "handlers": {
        "null": {"class": "logging.NullHandler"},
    },
    "root": {"handlers": ["null"], "level": "WARNING"},
}
