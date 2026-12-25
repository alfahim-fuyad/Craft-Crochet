"""Custom template tags for the store app."""
from django import template

register = template.Library()


@register.filter
def split(value, delimiter=","):
    """Split a string into a list."""
    if not value:
        return []
    return [item.strip() for item in value.split(delimiter)]


@register.filter
def trim(value):
    return value.strip() if value else value


@register.filter
def smart_img(value, width=600):
    """Serve a right-sized image URL instead of the full original upload.

    With Cloudinary storage the URL gets f_auto (best format: WebP/AVIF for
    browsers that support it), q_auto (smart quality) and a width limit — so
    a 2 MB camera photo arrives as a ~40-80 KB responsive file.

    With local storage the same job is done by WebP siblings written by
    `python manage.py generate_webp` (e.g. products/foo.600w.webp next to
    products/foo.jpg): the closest variant at or below the requested width is
    served, and the original URL is returned unchanged when no variant exists
    yet — so pages never break before the command runs.
    """
    url = str(value or "")
    if "res.cloudinary.com" in url and "/upload/" in url:
        return url.replace("/upload/", f"/upload/f_auto,q_auto,w_{width}/", 1)
    return _local_media_webp(url, width) or url


# Widths generate_webp produces variants for. smart_img picks the largest
# variant at or below the requested width (never upscales) and falls back to
# the original file when no variant exists.
WEBP_WIDTHS = (200, 300, 600, 900, 1600)

_DIR_LISTING_TTL = 300  # seconds — new uploads appear in the filter within 5 min


def _dir_webp_variants(media_path):
    """WebP variant widths available for one media file, e.g. {600, 1000}.

    One directory listing per source directory per TTL (cached), then a cheap
    prefix match — no per-image filesystem stat on the hot path after warm-up.
    """
    from pathlib import Path

    from django.conf import settings
    from django.core.cache import cache

    key = f"webp_variants:{media_path}"
    variants = cache.get(key)
    if variants is not None:
        return variants

    variants = set()
    try:
        fs_path = Path(settings.MEDIA_ROOT) / media_path
        if fs_path.is_file():
            stem = fs_path.stem
            for sibling in fs_path.parent.iterdir():
                sib_name = sibling.name
                if sib_name.endswith(".webp") and sib_name[: len(stem) + 1] == stem + ".":
                    middle = sib_name[len(stem) + 1:-5]  # e.g. "600w" / "1000w"
                    if middle.endswith("w") and middle[:-1].isdigit():
                        variants.add(int(middle[:-1]))
    except (OSError, ValueError):
        variants = set()

    cache.set(key, variants, _DIR_LISTING_TTL)
    return variants


def _local_media_webp(url, width):
    """Width-appropriate WebP URL for a local /media/ file, or None.

    Only URLs under MEDIA_URL participate; external URLs (Cloudinary, CDN)
    and files with no generated variants return None so the original is used.
    """
    try:
        width = int(width)
    except (TypeError, ValueError):
        width = 600

    from django.conf import settings

    media_url = settings.MEDIA_URL
    if not media_url or not url.startswith(media_url):
        return None

    rel = url[len(media_url):]
    if not rel or rel.endswith((".svg", ".webp")) or ".." in rel:
        return None

    variants = _dir_webp_variants(rel)
    if not variants:
        return None

    candidates = [w for w in variants if w <= width]
    chosen = max(candidates) if candidates else min(variants)
    stem = rel.rsplit(".", 1)[0]
    return f"{media_url}{stem}.{chosen}w.webp"
