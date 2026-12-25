"""Context processor for the admin dashboard shell — sidebar badges.

Cheap counts, computed only while browsing /dashboard/* so the storefront
never pays for them. The four COUNT queries are cached for 30 seconds —
with a remote database every query costs a network round trip, and the
badges are an at-a-glance indicator where half a minute of staleness is
invisible in practice.
"""
from django.core.cache import cache

_BADGES_TTL = 30  # seconds


def dashboard_badges(request):
    if not request.path.startswith("/dashboard"):
        return {}
    from store.models import Order
    from core.models import ContactMessage
    from blog.models import Comment
    from store.models import Review

    try:
        badges = cache.get("dash_badges")
        if badges is None:
            badges = {
                "dash_pending_orders": Order.objects.filter(status="pending").count(),
                "dash_unread_messages": ContactMessage.objects.filter(is_read=False).count(),
                "dash_pending_reviews": Review.objects.filter(is_approved=False).count(),
                "dash_pending_comments": Comment.objects.filter(is_approved=False).count(),
            }
            cache.set("dash_badges", badges, _BADGES_TTL)
        return badges
    except Exception:
        # Fresh database before migrate — never break the page.
        return {}
