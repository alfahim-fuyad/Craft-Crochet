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
