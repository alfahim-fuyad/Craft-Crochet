"""Shared model utilities."""
import uuid

from django.utils.text import slugify


def unique_slug(model, text, slug_field="slug", max_length=150):
    """Generate a unique, non-empty slug for `model`.

    Fixes two product-posting bugs:
    1. Duplicate names used to raise IntegrityError (unique slug column) —
       now we append -2, -3, ... until the slug is free.
    2. Bengali/non-Latin names slugified to an EMPTY string, so the post
       crashed on a NOT NULL / unique violation. We fall back to a unicode
       slug (Bengali letters kept, URL-encoded in links) and finally to a
       random "item-xxxx" slug if nothing usable remains.
    """
    base = slugify(text)[:max_length]
    if not base:
        base = slugify(text, allow_unicode=True)[:max_length]
    if not base:
        base = f"item-{uuid.uuid4().hex[:6]}"

    slug = base
    i = 2
    while model.objects.filter(**{slug_field: slug}).exists():
        suffix = f"-{i}"
        slug = f"{base[: max_length - len(suffix)]}{suffix}"
        i += 1
    return slug
