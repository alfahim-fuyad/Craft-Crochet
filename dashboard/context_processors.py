"""Context processor for the admin dashboard shell — sidebar badges.

Cheap counts, computed only while browsing /dashboard/* so the storefront
never pays for them.
"""


def dashboard_badges(request):
    if not request.path.startswith("/dashboard"):
        return {}
    from store.models import Order
    from core.models import ContactMessage
    from blog.models import Comment
    from store.models import Review

    try:
        return {
            "dash_pending_orders": Order.objects.filter(status="pending").count(),
            "dash_unread_messages": ContactMessage.objects.filter(is_read=False).count(),
            "dash_pending_reviews": Review.objects.filter(is_approved=False).count(),
            "dash_pending_comments": Comment.objects.filter(is_approved=False).count(),
        }
    except Exception:
        # Fresh database before migrate — never break the page.
        return {}
