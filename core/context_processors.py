"""Context processor exposing site settings globally to templates."""
from django.conf import settings
from django.core.cache import cache

from core.models import SiteSettings

# Store settings + navbar categories change rarely — cache them so every
# page skip two DB round trips (was: 1 SiteSettings query + 1 categories
# query on EVERY request, plus a row hydration for each category).
SITE_CONTEXT_TTL = 300  # seconds

# Default rotating announcement messages — admin can override/edit them by
# putting pipe-separated ("|") messages in SiteSettings → announcement_text.
DEFAULT_ANNOUNCEMENTS = [
    "Free Shipping on Orders Over ৳1000!",
    "Handmade Goods, Made with Love",
    "Cash on Delivery Available All Over Bangladesh",
    "New Handmade Arrivals Every Week",
    "Use code CRAFT15 for 15% OFF",
]


def _build_announcements(announcement):
    """Split the announcement text into a list of rotating messages.

    Pipe-separated ("|") messages rotate. The legacy single default message
    is treated as unconfigured and replaced by the full default set, so the
    bar rotates out of the box.
    """
    text = (announcement or "").strip()
    if text == "Free Shipping on Orders Over ৳1000!":
        return DEFAULT_ANNOUNCEMENTS
    parts = [m.strip() for m in text.split("|") if m.strip()]
    return parts or DEFAULT_ANNOUNCEMENTS


def _build_messenger_url(facebook_url):
    """Derive a m.me deep link from the configured Facebook page URL."""
    fb = (facebook_url or "").strip()
    if not fb:
        return ""
    if "profile.php?id=" in fb:
        return "https://m.me/" + fb.split("profile.php?id=")[-1].split("&")[0]
    if "facebook.com/" in fb:
        return "https://m.me/" + fb.rstrip("/").split("facebook.com/")[-1]
    return fb


def _get_site_config():
    """SiteSettings singleton from cache (5 min TTL)."""
    cfg = cache.get("site_settings")
    if cfg is None:
        try:
            cfg = SiteSettings.load()
        except Exception:
            cfg = None
        cache.set("site_settings", cfg, SITE_CONTEXT_TTL)
    return cfg


def _get_popular_categories():
    """Top-level active categories (cached model instances, 6 rows max)."""
    cats = cache.get("popular_categories")
    if cats is None:
        from store.models import Category as StoreCategory

        cats = list(
            StoreCategory.objects.filter(is_active=True, parent__isnull=True)[:6]
        )
        cache.set("popular_categories", cats, SITE_CONTEXT_TTL)
    return cats


def site_context(request):
    """Lightweight global context — cached on SiteSettings singleton."""
    cfg = _get_site_config()

    if cfg:
        store_name = cfg.store_name
        tagline = cfg.tagline
        phone = cfg.phone
        email = cfg.email
        facebook_url = cfg.facebook_url
        free_shipping_threshold = cfg.free_shipping_threshold
        announcement = cfg.announcement_text
    else:
        store_name = settings.SITE_NAME
        tagline = settings.SITE_TAGLINE
        phone = settings.SITE_PHONE
        email = settings.SITE_EMAIL
        facebook_url = settings.SITE_FACEBOOK
        free_shipping_threshold = settings.FREE_SHIPPING_THRESHOLD
        announcement = "Free Shipping on Orders Over ৳1000!"

    popular_categories = _get_popular_categories()

    return {
        "store_name": store_name,
        "tagline": tagline,
        "site_phone": phone,
        "site_email": email,
        "facebook_url": facebook_url,
        "currency": settings.CURRENCY,
        "free_shipping_threshold": free_shipping_threshold,
        "announcement_text": announcement,
        "announcement_messages": _build_announcements(announcement),
        "messenger_url": _build_messenger_url(facebook_url),
        "popular_categories": popular_categories,
        "whatsapp_number": settings.SITE_WHATSAPP,
    }
