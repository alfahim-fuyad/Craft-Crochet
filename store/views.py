"""Store views: product listing, detail, search/filter, cart, checkout, orders, reviews.

Optimized for low RAM:
- paginate instead of loading all rows
- prefetch_related/select_related to avoid N+1 queries
- session-only guest carts (no DB writes for browse)
"""
import uuid
from decimal import Decimal

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import JsonResponse
from django.db.models import Q, Avg, Count
from django.core.cache import cache
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from django.views.decorators.http import require_http_methods, require_POST

from store.models import (
    Category, Product, ProductVariation,
    Cart, CartItem, Coupon, Order, OrderItem, Review,
)
from store.forms import ReviewForm, CouponForm, CheckoutForm


# ---------- Helpers ----------

def _get_cart(request):
    """Get or create a cart for the current user/session (1 query)."""
    session_key = request.session.session_key
    if not session_key:
        request.session.create()
        session_key = request.session.session_key

    user = request.user if request.user.is_authenticated else None
    cart = None
    if user:
        cart, _ = Cart.objects.get_or_create(user=user, defaults={"session_key": session_key})
    else:
        cart, _ = Cart.objects.get_or_create(session_key=session_key, defaults={"user": None})
    return cart


def _ensure_session(request):
    """Ensure a session exists for guest carts."""
    if not request.session.session_key:
        request.session.create()
    return request.session.session_key


# ---------- Product listing & detail ----------

def product_list(request):
    """All products with search, filter and sort — paginated."""
    qs = Product.objects.filter(is_active=True).select_related("category")

    # Search
    q = request.GET.get("q", "").strip()
    if q:
        qs = qs.filter(name__icontains=q)

    # Category filter
    cat_slug = request.GET.get("category", "").strip()
    if cat_slug:
        qs = qs.filter(category__slug=cat_slug)

    # Price filter
    price_min = request.GET.get("min", "").strip()
    price_max = request.GET.get("max", "").strip()
    if price_min:
        try:
            qs = qs.filter(price__gte=Decimal(price_min))
        except Exception:
            pass
    if price_max:
        try:
            qs = qs.filter(price__lte=Decimal(price_max))
        except Exception:
            pass

    # Availability
    in_stock_only = request.GET.get("in_stock") == "1"
    if in_stock_only:
        qs = qs.filter(stock__gt=0)

    # Badge filters
    if request.GET.get("best_sellers") == "1":
        qs = qs.filter(is_best_seller=True)
    if request.GET.get("new_arrivals") == "1":
        qs = qs.filter(is_new_arrival=True)
    if request.GET.get("trending") == "1":
        qs = qs.filter(is_trending=True)

    # Sort
    sort = request.GET.get("sort", "newest")
    if sort == "price_low":
        qs = qs.order_by("price")
    elif sort == "price_high":
        qs = qs.order_by("-price")
    elif sort == "popular":
        qs = qs.order_by("-sold_count")
    elif sort == "rating":
        qs = qs.order_by("-rating_avg")
    else:
        qs = qs.order_by("-created_at")

    # Paginate
    page = request.GET.get("page", 1)
    from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger
    paginator = Paginator(qs, settings.PRODUCTS_PER_PAGE)
    try:
        products = paginator.page(page)
    except (EmptyPage, PageNotAnInteger):
        products = paginator.page(1)

    categories = cache.get("nav_categories")
    if categories is None:
        categories = list(Category.objects.filter(is_active=True, parent__isnull=True))
        cache.set("nav_categories", categories, _NAV_CATEGORIES_TTL)
    context = {
        "products": products,
        "categories": categories,
        "current_sort": sort,
        "query": q,
        "selected_category": cat_slug,
        "total_count": paginator.count,
    }
    return render(request, "store/product_list.html", context)


def product_detail(request, slug):
    """Product detail with gallery, variations, related, reviews."""
    product = get_object_or_404(
        Product.objects.select_related("category"), slug=slug, is_active=True
    )
    images = product.images.all()
    variations = list(product.variations.all())
    related = (
        Product.objects.filter(category=product.category, is_active=True)
        .exclude(pk=product.pk)
        .select_related("category")[:4]
    )
    reviews = product.reviews.filter(is_approved=True).select_related("user")

    # Summary numbers + rating distribution + verified-buyer ids are pure
    # functions of the product's reviews/orders — cache the three aggregate
    # queries for 60s so repeat visits (and catalog crawls) skip them. The
    # summary key embeds the denormalized rating fields, which are recomputed
    # every time a review is submitted or approved, so the bars stay in sync
    # immediately after a review change; the reviews list itself stays live.
    summary_avg = summary_count = 0
    rating_dist = {}
    dist_rows = [(star, 0) for star in (5, 4, 3, 2, 1)]
    agg_key = f"pd_agg_{product.pk}_{product.rating_count}_{product.rating_avg}"
    agg = cache.get(agg_key)
    if agg is None:
        # Live numbers — the bars are computed from the same queryset,
        # so average/count must come from it too (the denormalized fields
        # update on submit; direct ORM/db edits would otherwise contradict
        # the bars).
        summary_agg = reviews.aggregate(avg=Avg("rating"), count=Count("pk"))
        summary_avg = summary_agg["avg"] or 0
        summary_count = summary_agg["count"] or 0

        # Rating distribution for the summary bars — one grouped query, rows
        # pre-built (5→1) because templates can't look dict keys up dynamically.
        rating_dist = dict(
            reviews.values_list("rating").annotate(n=Count("pk")).values_list("rating", "n")
        )
        dist_rows = [(star, rating_dist.get(star, 0)) for star in (5, 4, 3, 2, 1)]
        agg = (summary_avg, summary_count, rating_dist, dist_rows)
        cache.set(agg_key, agg, _PRODUCT_DETAIL_TTL)
    else:
        summary_avg, summary_count, rating_dist, dist_rows = agg

    # "Verified buyer" = reviewer has a delivered order containing this product.
    verified_key = f"pd_verified_{product.pk}"
    verified_ids = cache.get(verified_key)
    if verified_ids is None:
        verified_ids = set(
            OrderItem.objects.filter(
                product=product,
                order__status="delivered",
                order__user__isnull=False,
            ).values_list("order__user_id", flat=True)
        )
        cache.set(verified_key, verified_ids, _PRODUCT_DETAIL_TTL)

    # Review form (for authed users)
    review_form = None
    user_reviewed = False
    if request.user.is_authenticated:
        user_reviewed = product.reviews.filter(user=request.user).exists()
        if not user_reviewed:
            review_form = ReviewForm()

    context = {
        "product": product,
        "images": images,
        "variations": variations,
        "related": related,
        "reviews": reviews,
        "review_form": review_form,
        "user_reviewed": user_reviewed,
        "summary_avg": summary_avg,
        "summary_count": summary_count,
        "rating_dist": rating_dist,
        "dist_rows": dist_rows,
        "verified_ids": verified_ids,
    }
    return render(request, "store/product_detail.html", context)


def category_detail(request, slug):
    """Products within a category — paginated."""
    from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger

    category = get_object_or_404(Category, slug=slug, is_active=True)
    qs = Product.objects.filter(category=category, is_active=True).select_related("category")
    paginator = Paginator(qs, settings.PRODUCTS_PER_PAGE)
    try:
        products = paginator.page(request.GET.get("page"))
    except (PageNotAnInteger, EmptyPage):
        products = paginator.page(1)
    sub_categories = category.children.filter(is_active=True)
    context = {
        "category": category,
        "products": products,
        "sub_categories": sub_categories,
    }
    return render(request, "store/category_detail.html", context)


# Best Sellers / New Arrivals rows only change when the admin edits products —
# cache the evaluated list for 60s so a warm hit runs ZERO queries (the
# paginator counts the cached list via len(), so even the COUNT query
# disappears). With a remote DB (Neon) every query costs a network round trip.
_LIST_PAGE_TTL = 60  # seconds
# Product-detail aggregates (summary/distribution/verified-buyers) change
# only when reviews or delivered orders change — 60s cache, invalidated
# instantly for ratings via the denormalized fields embedded in the key.
_PRODUCT_DETAIL_TTL = 60  # seconds
# Shop sidebar categories change when the admin edits categories — cache the
# evaluated list so /shop/ skips one more query per request when warm.
_NAV_CATEGORIES_TTL = 300  # seconds


def _cached_list_page(request, key, queryset):
    """Paginate a rarely-changing product list from a short-lived cache."""
    products_list = cache.get(key)
    if products_list is None:
        products_list = list(queryset)
        cache.set(key, products_list, _LIST_PAGE_TTL)
    from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger

    paginator = Paginator(products_list, settings.PRODUCTS_PER_PAGE)
    try:
        return paginator.page(request.GET.get("page"))
    except (PageNotAnInteger, EmptyPage):
        return paginator.page(1)


def best_sellers(request):
    products = _cached_list_page(
        request,
        "list_best_sellers",
        Product.objects.filter(is_best_seller=True, is_active=True).select_related("category"),
    )
    return render(request, "store/product_list.html", {"products": products, "title": "Best Sellers"})


def new_arrivals(request):
    products = _cached_list_page(
        request,
        "list_new_arrivals",
        Product.objects.filter(is_new_arrival=True, is_active=True).select_related("category"),
    )
    return render(request, "store/product_list.html", {"products": products, "title": "New Arrivals"})


def search_suggestions(request):
    """AJAX search suggestions — returns JSON, limited rows."""
    q = request.GET.get("q", "").strip()
    if len(q) < 2:
        return JsonResponse({"results": []})
    qs = Product.objects.filter(name__icontains=q, is_active=True)
    cat_slug = request.GET.get("category", "").strip()
    if cat_slug:
        cat_ids = Category.objects.filter(
            Q(slug=cat_slug) | Q(parent__slug=cat_slug)
        ).values_list("id", flat=True)
        qs = qs.filter(category_id__in=cat_ids)
    qs = qs.values("name", "slug", "price", "discount_price")[:6]
    results = [
        {
            "name": p["name"],
            "url": reverse("store:product_detail", args=[p["slug"]]),
            "price": str(p["discount_price"] or p["price"]),
        }
        for p in qs
    ]
    return JsonResponse({"results": results})


# ---------- Cart ----------

@require_POST
def add_to_cart(request, product_id):
    """Add product to cart — supports variation and quantity."""
    product = get_object_or_404(Product, pk=product_id, is_active=True)
    quantity = int(request.POST.get("quantity", 1) or 1)
    variation_id = request.POST.get("variation_id")

    if quantity < 1:
        quantity = 1
    if quantity > product.stock:
        note = f"Only {product.stock} in stock."
        messages.error(request, note)
        if request.headers.get("x-requested-with") == "XMLHttpRequest":
            return JsonResponse({"ok": False, "message": note, "count": None})
        return redirect("store:product_detail", slug=product.slug)

    variation = None
    if variation_id:
        variation = get_object_or_404(ProductVariation, pk=variation_id, product=product)

    cart = _get_cart(request)
    item, created = CartItem.objects.get_or_create(
        cart=cart, product=product, variation=variation,
        defaults={"quantity": quantity},
    )
    if not created:
        item.quantity += quantity
        if item.quantity > product.stock:
            item.quantity = product.stock
        item.save()

    messages.success(request, f"{product.name} added to cart.")
    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        return JsonResponse({
            "ok": True,
            "count": cart.item_count,
            "total": float(cart.subtotal),
            "message": f"{product.name} added to cart.",
        })
    return redirect("store:cart_detail")


@require_POST
def order_now(request, product_id):
    """Express purchase from a product card: add to cart, go straight to checkout."""
    product = get_object_or_404(Product, pk=product_id, is_active=True)
    if not product.in_stock:
        messages.error(request, "This item is out of stock right now.")
        return redirect("store:product_detail", slug=product.slug)
    try:
        quantity = int(request.POST.get("quantity", 1) or 1)
    except (TypeError, ValueError):
        quantity = 1
    quantity = max(1, min(quantity, max(product.stock, 1)))
    variation = None
    variation_id = request.POST.get("variation_id")
    if variation_id:
        variation = get_object_or_404(ProductVariation, pk=variation_id, product=product)
    cart = _get_cart(request)
    item, created = CartItem.objects.get_or_create(
        cart=cart, product=product, variation=variation,
        defaults={"quantity": quantity},
    )
    if not created:
        item.quantity = min(item.quantity + quantity, max(product.stock, 1))
        item.save()
    messages.success(request, "Added to your cart — complete your order below.")
    return redirect("store:checkout")


def cart_detail(request):
    """View cart contents."""
    cart = _get_cart(request)
    items = cart.items.select_related("product", "variation", "product__category")
    coupon_form = CouponForm()

    # Shipping calc
    from django.conf import settings as dj_settings
    subtotal = cart.subtotal
    free_threshold = dj_settings.FREE_SHIPPING_THRESHOLD
    if subtotal >= free_threshold or subtotal == 0:
        shipping = 0
    else:
        shipping = dj_settings.DEFAULT_SHIPPING_CHARGE

    total_with_shipping = cart.total + shipping

    context = {
        "cart": cart,
        "items": items,
        "coupon_form": coupon_form,
        "shipping": shipping,
        "free_threshold": free_threshold,
        "remaining_for_free": max(0, free_threshold - subtotal),
        "grand_total": total_with_shipping,
    }
    return render(request, "store/cart_detail.html", context)


@require_POST
def update_cart(request, item_id):
    """Update quantity or remove item."""
    cart = _get_cart(request)
    item = get_object_or_404(CartItem, pk=item_id, cart=cart)
    action = request.POST.get("action", "update")
    if action == "remove":
        item.delete()
        messages.success(request, "Item removed from cart.")
    else:
        quantity = int(request.POST.get("quantity", 1) or 1)
        if quantity < 1:
            item.delete()
        else:
            if quantity > item.product.stock:
                quantity = item.product.stock
                messages.warning(request, f"Only {quantity} in stock.")
            item.quantity = quantity
            item.save()
    return redirect("store:cart_detail")


@require_POST
def apply_coupon(request):
    """Apply coupon to cart."""
    cart = _get_cart(request)
    form = CouponForm(request.POST)
    if form.is_valid():
        code = form.cleaned_data["code"].strip().upper()
        try:
            coupon = Coupon.objects.get(code=code, is_active=True)
        except Coupon.DoesNotExist:
            messages.error(request, "Invalid coupon code.")
            return redirect("store:cart_detail")

        if cart.subtotal < coupon.min_order:
            messages.error(request, f"Minimum order ৳{coupon.min_order} required for this coupon.")
            return redirect("store:cart_detail")

        if coupon.used_count >= coupon.max_uses:
            messages.error(request, "This coupon has reached its usage limit.")
            return redirect("store:cart_detail")

        cart.coupon = coupon
        cart.save()
        messages.success(request, f"Coupon {code} applied — {coupon.discount_percent}% off!")
    return redirect("store:cart_detail")


@require_POST
def remove_coupon(request):
    cart = _get_cart(request)
    cart.coupon = None
    cart.save()
    messages.success(request, "Coupon removed.")
    return redirect("store:cart_detail")


# ---------- Checkout & Orders ----------

def checkout(request):
    """Checkout page with order summary."""
    cart = _get_cart(request)
    if cart.item_count == 0:
        messages.info(request, "Your cart is empty.")
        return redirect("store:product_list")

    items = cart.items.select_related("product", "variation")
    from django.conf import settings as dj_settings
    subtotal = cart.subtotal
    free_threshold = dj_settings.FREE_SHIPPING_THRESHOLD
    shipping = 0 if subtotal >= free_threshold else dj_settings.DEFAULT_SHIPPING_CHARGE
    grand_total = cart.total + shipping

    initial = {}
    if request.user.is_authenticated:
        u = request.user
        initial = {
            "full_name": u.get_full_name() or u.username,
            "email": u.email,
            "phone": getattr(u, "phone", "") or "",
        }
        # Prefill last order address if any
        last = u.orders.order_by("-created_at").first()
        if last:
            initial.update({
                "address": last.address,
                "city": last.city,
                "district": last.district,
                "postal_code": last.postal_code,
            })
    form = CheckoutForm(initial=initial)

    context = {
        "cart": cart,
        "items": items,
        "form": form,
        "shipping": shipping,
        "grand_total": grand_total,
    }
    return render(request, "store/checkout.html", context)


@require_POST
def place_order(request):
    """Place order: create order, snapshot items, decrement stock, clear cart."""
    cart = _get_cart(request)
    if cart.item_count == 0:
        return redirect("store:product_list")

    form = CheckoutForm(request.POST)
    if not form.is_valid():
        items = cart.items.select_related("product", "variation")
        context = {"cart": cart, "items": items, "form": form,
                   "shipping": 0, "grand_total": cart.total}
        return render(request, "store/checkout.html", context)

    data = form.cleaned_data
    from django.conf import settings as dj_settings
    from store.telegram_notify import notify_new_order
    subtotal = cart.subtotal
    shipping = 0 if subtotal >= dj_settings.FREE_SHIPPING_THRESHOLD else dj_settings.DEFAULT_SHIPPING_CHARGE
    discount = cart.discount

    with transaction.atomic():
        order = Order.objects.create(
            order_number=f"CC{uuid.uuid4().hex[:8].upper()}",
            user=request.user if request.user.is_authenticated else None,
            full_name=data["full_name"],
            email=data["email"],
            phone=data["phone"],
            address=data["address"],
            city=data["city"],
            district=data["district"],
            postal_code=data.get("postal_code", ""),
            notes=data.get("notes", ""),
            payment_method=data["payment_method"],
            subtotal=subtotal,
            discount=discount,
            shipping_charge=shipping,
            total=subtotal - discount + shipping,
            coupon_code=cart.coupon.code if cart.coupon else "",
        )

        for item in cart.items.select_related("product", "variation"):
            OrderItem.objects.create(
                order=order,
                product=item.product,
                variation=item.variation,
                product_name=item.product.name,
                quantity=item.quantity,
                unit_price=item.unit_price,
                line_total=item.line_total,
            )
            # Decrement stock & bump sold_count
            Product.objects.filter(pk=item.product.pk).update(
                stock=models_F_subtract("stock", item.quantity),
                sold_count=models_F_add("sold_count", item.quantity),
            )

        # Mark coupon used
        if cart.coupon:
            Coupon.objects.filter(pk=cart.coupon.pk).update(used_count=models_F_add("used_count", 1))

        # Clear cart items (keep cart shell)
        cart.items.all().delete()
        cart.coupon = None
        cart.save()

        # Optional Telegram alert (TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID env
        # vars) — fires only AFTER this transaction commits, i.e. after the
        # order was truly created. Any Telegram failure is swallowed there.
        transaction.on_commit(lambda: notify_new_order(order.pk))

    messages.success(request, f"Order {order.order_number} placed successfully!")
    return redirect("store:order_confirmation", order_number=order.order_number)


# Tiny helpers for F-expression increments (kept local to avoid import noise)
from django.db.models import F as _F
def models_F_subtract(field, amount):
    return _F(field) - amount
def models_F_add(field, amount):
    return _F(field) + amount


def order_confirmation(request, order_number):
    order = get_object_or_404(Order, order_number=order_number)
    return render(request, "store/order_confirmation.html", {"order": order})


@login_required
def my_orders(request):
    """User's order history — paginated (order rows carry address snapshots,
    so loading every order at once wastes RAM on long histories)."""
    from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger

    qs = (
        request.user.orders.select_related("user")
        .prefetch_related("items")
        .order_by("-created_at")
    )
    paginator = Paginator(qs, settings.DASHBOARD_PER_PAGE)
    try:
        orders = paginator.page(request.GET.get("page"))
    except (PageNotAnInteger, EmptyPage):
        orders = paginator.page(1)
    return render(request, "store/my_orders.html", {"orders": orders})


@login_required
def order_detail(request, order_number):
    order = get_object_or_404(Order, order_number=order_number, user=request.user)
    items = order.items.select_related("product")
    return render(request, "store/order_detail.html", {"order": order, "items": items})


# ---------- Reviews ----------

@login_required
@require_http_methods(["POST"])
def add_review(request, product_id):
    product = get_object_or_404(Product, pk=product_id, is_active=True)
    if product.reviews.filter(user=request.user).exists():
        messages.error(request, "You have already reviewed this product.")
        return redirect("store:product_detail", slug=product.slug)

    form = ReviewForm(request.POST, request.FILES)
    if form.is_valid():
        review = form.save(commit=False)
        review.product = product
        review.user = request.user
        review.save()
        # Resize the uploaded photo — a 5 MB phone camera shot would otherwise
        # be served full-size on the (mobile-heavy) product page.
        if review.image:
            from store.image_utils import resize_upload

            resize_upload(review.image)
        # Recompute rating avg/count — single aggregate query (the old code
        # loaded every review row into memory to average ratings in Python).
        stats = product.reviews.filter(is_approved=True).aggregate(
            avg=Avg("rating"), count=Count("pk")
        )
        count = stats["count"]
        if count:
            Product.objects.filter(pk=product.pk).update(
                rating_avg=round(stats["avg"], 2), rating_count=count
            )
        messages.success(request, "Thank you for your review!")
    else:
        messages.error(request, "Please correct the errors in your review.")
    return redirect("store:product_detail", slug=product.slug)


@login_required
def delete_review(request, review_id):
    review = get_object_or_404(Review, pk=review_id, user=request.user)
    product = review.product
    review.delete()
    stats = product.reviews.filter(is_approved=True).aggregate(
        avg=Avg("rating"), count=Count("pk")
    )
    count = stats["count"]
    avg = round(stats["avg"], 2) if count else 0
    Product.objects.filter(pk=product.pk).update(rating_avg=avg, rating_count=count)
    messages.success(request, "Review deleted.")
    return redirect("store:product_detail", slug=product.slug)
