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
    a 2 MB camera photo arrives as a ~40-80 KB responsive file. With local
    storage the URL is returned unchanged.
    """
    url = str(value or "")
    if "res.cloudinary.com" in url and "/upload/" in url:
        return url.replace("/upload/", f"/upload/f_auto,q_auto,w_{width}/", 1)
    return url
