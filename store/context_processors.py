"""Store context processor — exposes cart count to all templates."""
from store.models import Cart


def cart_context(request):
    """Lightweight cart summary available everywhere.

    One query for the cart id + ONE aggregate for count and total (the
    expression is shared with Cart._line_total_expr). The old version ran
    4-5 queries per page and hydrated every CartItem row into memory.
    """
    cart_count = 0
    cart_total = 0
    if hasattr(request, "session"):
        session_key = request.session.session_key
        user = request.user if request.user.is_authenticated else None
        cart_id = None
        try:
            if user:
                cart_id = (
                    Cart.objects.filter(user=user)
                    .values_list("id", flat=True)
                    .first()
                )
            elif session_key:
                cart_id = (
                    Cart.objects.filter(session_key=session_key)
                    .values_list("id", flat=True)
                    .first()
                )
        except Exception:
            cart_id = None
        if cart_id:
            cart = Cart(id=cart_id)
            cart_count = cart.item_count
            cart_total = float(cart.subtotal)
    return {"cart_count": cart_count, "cart_total": cart_total}
