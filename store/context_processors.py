"""Store context processor — exposes cart count to all templates."""
from store.models import Cart


def cart_context(request):
    """Lightweight cart summary available everywhere. Single query."""
    cart_count = 0
    cart_total = 0
    if hasattr(request, "session"):
        session_key = request.session.session_key
        user = request.user if request.user.is_authenticated else None
        cart = None
        try:
            if user:
                cart = Cart.objects.filter(user=user).first()
            elif session_key:
                cart = Cart.objects.filter(session_key=session_key).first()
        except Exception:
            cart = None
        if cart:
            cart_count = cart.item_count
            cart_total = float(cart.total)
    return {"cart_count": cart_count, "cart_total": cart_total}
