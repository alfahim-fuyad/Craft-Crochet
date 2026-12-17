"""Dashboard views — dedicated admin panel for Craft and Crochet.

Access: every view is @staff_member_required (is_active + is_staff).
Regular customers (is_staff=False) are redirected to the admin login page
and can never reach any management action.

Sections: overview & analytics, orders, products (incl. gallery/variation),
categories, inventory, customers, coupons, reviews, blog, home-page content
(banners / showcases / testimonials), messages, newsletter, site settings.

No new database models — everything manages the existing schema.
"""
import csv
from datetime import timedelta

from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth import get_user_model
from django.db.models import Count, Sum, Q, F
from django.db.models.functions import TruncDate
from django.http import HttpResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from blog.models import BlogCategory, BlogPost, Comment
from accounts.models import Wishlist
from core.models import (Banner, CategoryShowcase, ContactMessage,
                         NewsletterSubscriber, SiteSettings, Testimonial)
from store.models import (Category, Coupon, Order, OrderItem, Product,
                          ProductImage, ProductVariation, Review)
from store.image_utils import resize_upload, validate_image_upload

from .forms import (BannerForm, BlogCategoryForm, BlogPostForm, CategoryForm,
                    CouponForm, ProductForm, ProductVariationForm,
                    ShowcaseForm, SiteSettingsForm, TestimonialForm)

User = get_user_model()

# Revenue = value of all orders that were not cancelled (COD shop: pending
# and shipped orders are still real revenue-in-flight).
REVENUE_QS = Order.objects.exclude(status="cancelled")


# =====================================================================
# Helpers
# =====================================================================

def _paginate(request, qs, per_page=None):
    """Paginate a queryset from ?page=, keeping other GET params."""
    from django.core.paginator import Paginator

    per_page = per_page or 20
    paginator = Paginator(qs, per_page)
    page = paginator.get_page(request.GET.get("page") or 1)
    params = request.GET.copy()
    params.pop("page", None)
    page.querystring = params.urlencode()
    return page


def _search_qs(qs, term, fields):
    """Case-insensitive OR search across the given model fields."""
    if not term:
        return qs
    from django.db.models import Q as _Q

    cond = _Q()
    for f in fields:
        cond |= _Q(**{f"{f}__icontains": term})
    return qs.filter(cond)


def _days_filter(request, default=30):
    """Parse ?days= (7/30/90/365…) into (days, since_datetime)."""
    try:
        days = int(request.GET.get("days", default))
    except (TypeError, ValueError):
        days = default
    days = min(max(days, 1), 365)
    return days, timezone.now() - timedelta(days=days)


def _recompute_rating(product):
    """Recompute denormalized rating_avg / rating_count from approved reviews."""
    approved = product.reviews.filter(is_approved=True)
    count = approved.count()
    avg = (sum(r.rating for r in approved) / count) if count else 0
    Product.objects.filter(pk=product.pk).update(
        rating_avg=round(avg, 2), rating_count=count
    )


def _csv_response(rows, header, filename):
    """Build a CSV HttpResponse (UTF-8 BOM so Excel opens it cleanly)."""
    resp = HttpResponse(content_type="text/csv; charset=utf-8")
    resp["Content-Disposition"] = f'attachment; filename="{filename}"'
    writer = csv.writer(resp)
    writer.writerow(["\ufeff" + header[0]] + header[1:])
    for row in rows:
        writer.writerow(row)
    return resp


def _chart_series(days, model, value_field="total", date_field="created_at",
                  queryset=None):
    """Daily aggregated series for Chart.js — zero-filled for every day."""
    since = timezone.now() - timedelta(days=days)
    qs = (queryset if queryset is not None else model.objects.all()).filter(
        **{f"{date_field}__gte": since}
    )
    by_day = (
        qs.annotate(day=TruncDate(date_field))
        .values("day")
        .annotate(v=Sum(value_field))
        .order_by("day")
    )
    values = {row["day"]: float(row["v"] or 0) for row in by_day}
    out = []
    today = timezone.localdate()
    for i in range(days - 1, -1, -1):
        d = today - timedelta(days=i)
        out.append({"label": d.strftime("%b %d"), "value": values.get(d, 0)})
    return out


def _chart_counts(qs, field):
    """Grouped counts for doughnut/bar charts — [{label, value}]."""
    rows = qs.values(field).annotate(value=Count("id")).order_by("-value")
    return [{"label": (row[field] or "—").replace("_", " ").title(),
             "value": row["value"]} for row in rows]


# =====================================================================
# Overview + Analytics
# =====================================================================

@staff_member_required
def overview(request):
    """Admin home: KPI cards, revenue chart, order-status doughnut,
    top products, low-stock alerts, recent orders."""
    now = timezone.now()
    month_ago = now - timedelta(days=30)

    kpis = {
        "revenue": REVENUE_QS.aggregate(v=Sum("total"))["v"] or 0,
        "revenue_30": REVENUE_QS.filter(created_at__gte=month_ago)
                                .aggregate(v=Sum("total"))["v"] or 0,
        "orders": Order.objects.count(),
        "orders_30": Order.objects.filter(created_at__gte=month_ago).count(),
        "pending": Order.objects.filter(status="pending").count(),
        "customers": User.objects.filter(is_staff=False).count(),
        "products": Product.objects.count(),
        "active_products": Product.objects.filter(is_active=True).count(),
        "out_of_stock": Product.objects.filter(stock=0, is_active=True).count(),
        "low_stock": Product.objects.filter(stock__lt=5, stock__gt=0, is_active=True).count(),
        "reviews": Review.objects.count(),
        "pending_reviews": Review.objects.filter(is_approved=False).count(),
        "posts": BlogPost.objects.filter(status="published").count(),
        "unread_messages": ContactMessage.objects.filter(is_read=False).count(),
        "subscribers": NewsletterSubscriber.objects.filter(is_active=True).count(),
    }
    aov = (kpis["revenue"] / kpis["orders"]) if kpis["orders"] else 0

    revenue_30 = _chart_series(30, Order, queryset=REVENUE_QS)
    status_split = _chart_counts(Order.objects.all(), "status")
    top_products = (
        Product.objects.filter(sold_count__gt=0)
        .order_by("-sold_count")[:5]
        .values("name", "sold_count", "price")
    )
    low_stock_list = (
        Product.objects.filter(is_active=True, stock__lt=5)
        .select_related("category").order_by("stock")[:8]
    )
    recent_orders = Order.objects.select_related("user").order_by("-created_at")[:8]

    return render(request, "dashboard/overview.html", {
        "k": kpis, "aov": aov,
        "revenue_30": revenue_30,
        "status_split": status_split,
        "top_products": top_products,
        "low_stock_list": low_stock_list,
        "recent_orders": recent_orders,
        "page_title": "Dashboard Overview",
    })


@staff_member_required
def analytics(request):
    """Reports: revenue & order trends over a selectable range (7/30/90/365),
    status & payment breakdowns, top products by revenue, sales by category,
    new-customer growth. ?days= switches the range."""
    days, since = _days_filter(request)

    rev_series = _chart_series(days, Order, queryset=REVENUE_QS)
    order_series = _chart_series(days, Order, value_field="id",
                                 queryset=Order.objects.all())
    status_split = _chart_counts(Order.objects.filter(created_at__gte=since), "status")
    payment_split = _chart_counts(Order.objects.filter(created_at__gte=since), "payment_method")

    range_orders = REVENUE_QS.filter(created_at__gte=since)
    range_revenue = range_orders.aggregate(v=Sum("total"))["v"] or 0
    range_count = range_orders.count()
    aov = (range_revenue / range_count) if range_count else 0

    # Top products by realized revenue from OrderItem snapshots
    top_by_revenue = (
        OrderItem.objects.filter(order__created_at__gte=since)
        .values("product_name")
        .annotate(qty=Sum("quantity"), revenue=Sum("line_total"))
        .order_by("-revenue")[:10]
    )

    # Sales by category (through order items → product → category)
    by_category = (
        OrderItem.objects.filter(order__created_at__gte=since)
        .values("product__category__name")
        .annotate(qty=Sum("quantity"), revenue=Sum("line_total"))
        .order_by("-revenue")[:8]
    )

    new_users = User.objects.filter(is_staff=False, date_joined__gte=since).count()
    top_coupons = (Coupon.objects.filter(used_count__gt=0)
                   .order_by("-used_count")[:5])

    return render(request, "dashboard/analytics.html", {
        "days": days,
        "days_list": [7, 30, 90, 365],
        "rev_series": rev_series,
        "order_series": order_series,
        "status_split": status_split,
        "payment_split": payment_split,
        "range_revenue": range_revenue,
        "range_count": range_count,
        "aov": aov,
        "new_users": new_users,
        "top_by_revenue": top_by_revenue,
        "by_category": by_category,
        "top_coupons": top_coupons,
        "page_title": "Analytics & Reports",
    })


@staff_member_required
def export_orders_csv(request):
    """CSV export of orders, honoring the same status/search filters as the
    orders list (?status=&q=)."""
    qs = Order.objects.order_by("-created_at")
    status = request.GET.get("status", "")
    q = request.GET.get("q", "")
    if status:
        qs = qs.filter(status=status)
    qs = _search_qs(qs, q, ["order_number", "full_name", "email", "phone"])
    rows = [
        [o.order_number, o.created_at.strftime("%Y-%m-%d %H:%M"),
         o.full_name, o.email, o.phone, o.city, o.district,
         o.get_status_display(), o.get_payment_method_display(),
         o.payment_status, o.subtotal, o.discount, o.shipping_charge, o.total,
         o.coupon_code]
        for o in qs[:2000]
    ]
    return _csv_response(
        rows,
        ["Order #", "Date", "Customer", "Email", "Phone", "City", "District",
         "Status", "Payment", "Payment status", "Subtotal", "Discount",
         "Shipping", "Total", "Coupon"],
        "orders_export.csv",
    )


# =====================================================================
# Orders
# =====================================================================

@staff_member_required
def orders(request):
    """Order list: filter by status, search by number/name/email/phone,
    quick status update from the list, CSV export."""
    qs = Order.objects.select_related("user").order_by("-created_at")
    status = request.GET.get("status", "")
    if status:
        qs = qs.filter(status=status)
    qs = _search_qs(qs, request.GET.get("q", ""),
                    ["order_number", "full_name", "email", "phone"])
    page = _paginate(request, qs, 20)
    return render(request, "dashboard/orders.html", {
        "orders": page,
        "status_filter": status,
        "q": request.GET.get("q", ""),
        # URL-encoded for the CSV link — raw {{ q }} in an href breaks on
        # spaces / Bangla characters.
        "export_query": request.GET.urlencode(),
        "status_choices": Order.STATUS_CHOICES,
        "page_title": "Orders",
    })


@staff_member_required
def order_detail(request, order_number):
    """Order details + status / payment-status update."""
    order = get_object_or_404(Order, order_number=order_number)
    if request.method == "POST":
        new_status = request.POST.get("status")
        new_payment = request.POST.get("payment_status")
        changed = []
        if new_status and new_status not in dict(Order.STATUS_CHOICES):
            messages.error(request, "Unknown order status — nothing was changed.")
            return redirect("dashboard:order_detail", order_number=order.order_number)
        if new_status in dict(Order.STATUS_CHOICES) and new_status != order.status:
            order.status = new_status
            changed.append(f"status → {new_status}")
            if new_status == "delivered":
                order.payment_status = "paid"
                changed.append("payment → paid")
        if new_payment and new_payment != order.payment_status:
            order.payment_status = new_payment
            changed.append(f"payment → {new_payment}")
        if changed:
            order.save()
            messages.success(request,
                             f"Order {order.order_number} updated: {', '.join(changed)}.")
            return redirect("dashboard:order_detail", order_number=order.order_number)
    items = order.items.select_related("product", "variation")
    return render(request, "dashboard/order_detail.html", {
        "order": order,
        "items": items,
        "status_choices": Order.STATUS_CHOICES,
        "payment_statuses": ["unpaid", "paid", "refunded"],
        "page_title": f"Order {order.order_number}",
    })


@staff_member_required
@require_POST
def order_quick_status(request, order_number):
    """Quick status dropdown from the orders list."""
    order = get_object_or_404(Order, order_number=order_number)
    new_status = request.POST.get("status")
    if new_status in dict(Order.STATUS_CHOICES):
        order.status = new_status
        if new_status == "delivered":
            order.payment_status = "paid"
        order.save()
        messages.success(request, f"Order {order.order_number} → {new_status}.")
    return redirect("dashboard:orders")


# =====================================================================
# Products
# =====================================================================

@staff_member_required
def products(request):
    """Product list: search, filter by category, stock/price overview."""
    qs = Product.objects.select_related("category").order_by("-created_at")
    cat = request.GET.get("category", "")
    if cat:
        qs = qs.filter(category__slug=cat)
    qs = _search_qs(qs, request.GET.get("q", ""), ["name", "sku", "tags"])
    page = _paginate(request, qs, 20)
    return render(request, "dashboard/products.html", {
        "products": page,
        "categories": Category.objects.all(),
        "category_filter": cat,
        "q": request.GET.get("q", ""),
        "page_title": "Products",
    })


@staff_member_required
def product_add(request):
    """Add a new product — image uploads are downsized before they hit storage."""
    form = ProductForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        product = form.save()
        resize_upload(product.main_image)
        messages.success(request, f'Product "{product.name}" created.')
        return redirect("dashboard:product_edit", pk=product.pk)
    return render(request, "dashboard/product_form.html", {
        "form": form, "product": None, "page_title": "Add Product",
    })


@staff_member_required
def product_edit(request, pk):
    """Edit every product field + manage gallery images & variations."""
    product = get_object_or_404(Product, pk=pk)
    form = ProductForm(request.POST or None, request.FILES or None, instance=product)
    if request.method == "POST" and form.is_valid():
        form.save()
        resize_upload(product.main_image)
        messages.success(request, f'Product "{product.name}" updated.')
        return redirect("dashboard:product_edit", pk=product.pk)

    gallery = product.images.all().order_by("order", "pk")
    variations = product.variations.all().order_by("name", "value")
    return render(request, "dashboard/product_form.html", {
        "form": form,
        "product": product,
        "gallery": gallery,
        "variations": variations,
        "variation_form": ProductVariationForm(),
        "page_title": f"Edit — {product.name}",
    })


def _back(request, fallback):
    """Redirect to the page the user came from when it is a dashboard URL
    (so toggling from the product edit page does NOT dump you on the list),
    otherwise to the fallback route. Only the PATH of the referer is trusted —
    the host is ignored, so this can never bounce off-site."""
    referer = request.META.get("HTTP_REFERER", "")
    if referer:
        from urllib.parse import urlparse

        if urlparse(referer).path.startswith("/dashboard"):
            return redirect(referer)
    return redirect(fallback)


@staff_member_required
@require_POST
def product_delete(request, pk):
    """Delete a product — blocked while it is referenced by any order."""
    product = get_object_or_404(Product, pk=pk)
    if OrderItem.objects.filter(product=product).exists():
        messages.error(
            request,
            f'Cannot delete "{product.name}" — it appears in orders. '
            f"Deactivate it instead.",
        )
        return redirect("dashboard:products")
    name = product.name
    for img in product.images.all():
        img.image.delete(save=False)
    if product.main_image:
        product.main_image.delete(save=False)
    product.delete()
    messages.success(request, f'Product "{name}" deleted.')
    return _back(request, "dashboard:products")


@staff_member_required
@require_POST
def product_toggle(request, pk):
    """Activate / deactivate a product."""
    product = get_object_or_404(Product, pk=pk)
    product.is_active = not product.is_active
    product.save(update_fields=["is_active", "updated_at"])
    state = "activated" if product.is_active else "deactivated"
    messages.success(request, f'"{product.name}" {state}.')
    return _back(request, "dashboard:products")


@staff_member_required
@require_POST
def product_image_delete(request, pk):
    """Remove the current main product image file."""
    product = get_object_or_404(Product, pk=pk)
    if product.main_image:
        product.main_image.delete(save=False)
        product.main_image.name = ""
        product.save(update_fields=["main_image"])
        messages.success(request, f'Main image removed from "{product.name}".')
    return redirect("dashboard:product_edit", pk=product.pk)


@staff_member_required
@require_POST
def product_gallery_add(request, pk):
    """Upload one or more gallery images for a product.

    Every file is validated server-side (extension, content type, size and a
    real Pillow decode) — `objects.create()` bypasses ImageField form checks,
    so without this a renamed .html could be stored and served back.
    """
    product = get_object_or_404(Product, pk=pk)
    files = request.FILES.getlist("images")
    if not files:
        messages.error(request, "Choose at least one image to upload.")
        return redirect("dashboard:product_edit", pk=product.pk)

    start = product.images.count()
    added = rejected = 0
    for i, f in enumerate(files):
        ok, reason = validate_image_upload(f)
        if not ok:
            rejected += 1
            messages.error(request, f"{f.name}: {reason}")
            continue
        img = ProductImage.objects.create(product=product, image=f, order=start + added)
        resize_upload(img.image)
        added += 1
    if added:
        messages.success(request, f"{added} gallery image(s) added.")
    if rejected:
        messages.warning(request, f"{rejected} file(s) were skipped as invalid.")
    return redirect("dashboard:product_edit", pk=product.pk)


@staff_member_required
@require_POST
def product_gallery_delete(request, pk, image_pk):
    """Delete one gallery image (file + row)."""
    product = get_object_or_404(Product, pk=pk)
    image = get_object_or_404(ProductImage, pk=image_pk, product=product)
    image.image.delete(save=False)
    image.delete()
    messages.success(request, "Gallery image deleted.")
    return redirect("dashboard:product_edit", pk=product.pk)


@staff_member_required
@require_POST
def variation_add(request, pk):
    """Add a size/color variation to a product."""
    product = get_object_or_404(Product, pk=pk)
    form = ProductVariationForm(request.POST)
    if form.is_valid():
        variation = form.save(commit=False)
        variation.product = product
        try:
            variation.save()
            messages.success(request, f'Variation "{variation}" added.')
        except Exception:
            messages.error(request, "That variation (name + value) already exists.")
    else:
        messages.error(request, "Variation needs at least a name and a value.")
    return redirect("dashboard:product_edit", pk=product.pk)


@staff_member_required
@require_POST
def variation_delete(request, pk, variation_pk):
    product = get_object_or_404(Product, pk=pk)
    variation = get_object_or_404(ProductVariation, pk=variation_pk, product=product)
    variation.delete()
    messages.success(request, f'Variation "{variation}" deleted.')
    return redirect("dashboard:product_edit", pk=product.pk)


# =====================================================================
# Categories
# =====================================================================

@staff_member_required
def categories(request):
    """Category list with product counts + add/edit/delete."""
    cats = (Category.objects.select_related("parent")
            .annotate(n_products=Count("products", distinct=True))
            .order_by("order", "name"))
    return render(request, "dashboard/categories.html", {
        "categories": cats, "page_title": "Categories",
    })


@staff_member_required
def category_add(request):
    form = CategoryForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        cat = form.save()
        messages.success(request, f'Category "{cat.name}" created.')
        return redirect("dashboard:categories")
    return render(request, "dashboard/category_form.html", {
        "form": form, "category": None, "page_title": "Add Category",
    })


@staff_member_required
def category_edit(request, pk):
    cat = get_object_or_404(Category, pk=pk)
    form = CategoryForm(request.POST or None, request.FILES or None, instance=cat)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, f'Category "{cat.name}" updated.')
        return redirect("dashboard:categories")
    return render(request, "dashboard/category_form.html", {
        "form": form, "category": cat, "page_title": f"Edit — {cat.name}",
    })


@staff_member_required
@require_POST
def category_delete(request, pk):
    """Delete a category — blocked while it still has products."""
    cat = get_object_or_404(Category, pk=pk)
    if cat.products.exists():
        messages.error(
            request,
            f'Cannot delete "{cat.name}" — it still has products. '
            f"Move or delete them first.",
        )
    else:
        if cat.image:
            cat.image.delete(save=False)
        name = cat.name
        cat.delete()
        messages.success(request, f'Category "{name}" deleted.')
    return redirect("dashboard:categories")


# =====================================================================
# Inventory
# =====================================================================

@staff_member_required
def inventory(request):
    """Inventory tracking: stock levels per product & variation, with
    low-stock / out-of-stock filters and quick stock adjustment."""
    view = request.GET.get("view", "all")
    qs = Product.objects.select_related("category").order_by("stock", "name")
    if view == "low":
        qs = qs.filter(stock__lt=5, stock__gt=0)
    elif view == "out":
        qs = qs.filter(stock=0)
    qs = _search_qs(qs, request.GET.get("q", ""), ["name", "sku"])

    total_units = Product.objects.filter(is_active=True).aggregate(v=Sum("stock"))["v"] or 0
    page = _paginate(request, qs, 25)
    return render(request, "dashboard/inventory.html", {
        "products": page,
        "view": view,
        "q": request.GET.get("q", ""),
        "counts": {
            "all": Product.objects.count(),
            "low": Product.objects.filter(stock__lt=5, stock__gt=0).count(),
            "out": Product.objects.filter(stock=0).count(),
        },
        "total_units": total_units,
        "stock_value": Product.objects.filter(is_active=True).aggregate(
            v=Sum(F("stock") * F("price")))["v"] or 0,
        "page_title": "Inventory",
    })


@staff_member_required
@require_POST
def inventory_stock(request, pk):
    """Quick stock adjust: set an absolute stock value from the table."""
    product = get_object_or_404(Product, pk=pk)
    try:
        new_stock = int(request.POST.get("stock", ""))
        if new_stock < 0:
            raise ValueError
    except ValueError:
        messages.error(request, "Stock must be a number ≥ 0.")
        return redirect("dashboard:inventory")
    old = product.stock
    product.stock = new_stock
    product.save(update_fields=["stock", "updated_at"])
    messages.success(request,
                     f'"{product.name}": stock {old} → {new_stock}.')
    return redirect(request.META.get("HTTP_REFERER") or reverse("dashboard:inventory"))


# =====================================================================
# Customers
# =====================================================================

@staff_member_required
def customers(request):
    """Customer list — registered accounts (with order stats) and guests
    (order emails not linked to an account)."""
    tab = request.GET.get("tab", "registered")
    q = request.GET.get("q", "")

    if tab == "guests":
        guests = (Order.objects.filter(user__isnull=True)
                  .values("email", "full_name", "phone")
                  .annotate(order_count=Count("id"), spent=Sum("total"))
                  .order_by("-spent"))
        if q:
            guests = guests.filter(Q(email__icontains=q) | Q(full_name__icontains=q))
        return render(request, "dashboard/customers.html", {
            "tab": tab, "guests": guests[:100], "q": q,
            "n_registered": User.objects.filter(is_staff=False).count(),
            "n_guests": Order.objects.filter(user__isnull=True)
                             .values("email").distinct().count(),
            "page_title": "Customers",
        })

    users = (User.objects.filter(is_staff=False)
             .annotate(order_count=Count("orders", distinct=True),
                       spent=Sum("orders__total"),
                       reviews=Count("review", distinct=True),
                       wish_count=Count("wishlist", distinct=True))
             .order_by("-date_joined"))
    users = _search_qs(users, q, ["username", "email", "first_name", "last_name"])
    page = _paginate(request, users, 25)
    return render(request, "dashboard/customers.html", {
        "tab": tab, "customers": page, "q": q,
        "n_registered": User.objects.filter(is_staff=False).count(),
        "n_guests": Order.objects.filter(user__isnull=True)
                         .values("email").distinct().count(),
        "page_title": "Customers",
    })


@staff_member_required
def customer_detail(request, pk):
    """Full customer profile: account info, addresses, orders, reviews,
    wishlist."""
    user = get_object_or_404(User, pk=pk)
    orders = user.orders.all().order_by("-created_at")[:20]
    spent = user.orders.exclude(status="cancelled").aggregate(v=Sum("total"))["v"] or 0
    addresses = user.addresses.all()
    reviews = user.review_set.select_related("product").order_by("-created_at")[:10]
    wishlist = (Wishlist.objects.filter(user=user)
                .select_related("product").order_by("-added_at")[:10])
    return render(request, "dashboard/customer_detail.html", {
        "customer": user,
        "orders": orders,
        "orders_count": user.orders.count(),
        "spent": spent,
        "addresses": addresses,
        "reviews": reviews,
        "wishlist": wishlist,
        "page_title": f"Customer — {user.username}",
    })


# =====================================================================
# Coupons
# =====================================================================

@staff_member_required
def coupons(request):
    """Coupon list with usage stats."""
    coupons = Coupon.objects.all().order_by("-created_at")
    return render(request, "dashboard/coupons.html", {
        "coupons": coupons, "page_title": "Coupons",
    })


@staff_member_required
def coupon_add(request):
    form = CouponForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        coupon = form.save()
        messages.success(request, f'Coupon "{coupon.code}" created.')
        return redirect("dashboard:coupons")
    return render(request, "dashboard/coupon_form.html", {
        "form": form, "coupon": None, "page_title": "Add Coupon",
    })


@staff_member_required
def coupon_edit(request, pk):
    coupon = get_object_or_404(Coupon, pk=pk)
    form = CouponForm(request.POST or None, instance=coupon)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, f'Coupon "{coupon.code}" updated.')
        return redirect("dashboard:coupons")
    return render(request, "dashboard/coupon_form.html", {
        "form": form, "coupon": coupon, "page_title": f"Edit — {coupon.code}",
    })


@staff_member_required
@require_POST
def coupon_delete(request, pk):
    coupon = get_object_or_404(Coupon, pk=pk)
    code = coupon.code
    coupon.delete()
    messages.success(request, f'Coupon "{code}" deleted.')
    return redirect("dashboard:coupons")


@staff_member_required
@require_POST
def coupon_toggle(request, pk):
    coupon = get_object_or_404(Coupon, pk=pk)
    coupon.is_active = not coupon.is_active
    coupon.save(update_fields=["is_active", "updated_at"])
    state = "enabled" if coupon.is_active else "disabled"
    messages.success(request, f'Coupon "{coupon.code}" {state}.')
    return redirect("dashboard:coupons")


# =====================================================================
# Reviews moderation
# =====================================================================

@staff_member_required
def reviews(request):
    """Product review moderation: filter approved / pending."""
    state = request.GET.get("state", "all")
    qs = Review.objects.select_related("product", "user").order_by("-created_at")
    if state == "approved":
        qs = qs.filter(is_approved=True)
    elif state == "pending":
        qs = qs.filter(is_approved=False)
    page = _paginate(request, qs, 20)
    counts = {
        "all": Review.objects.count(),
        "approved": Review.objects.filter(is_approved=True).count(),
        "pending": Review.objects.filter(is_approved=False).count(),
    }
    return render(request, "dashboard/reviews.html", {
        "reviews": page, "state": state, "counts": counts,
        "page_title": "Reviews",
    })


@staff_member_required
@require_POST
def review_approve(request, pk):
    review = get_object_or_404(Review, pk=pk)
    review.is_approved = True
    review.save(update_fields=["is_approved", "updated_at"])
    _recompute_rating(review.product)
    messages.success(request, "Review approved.")
    return redirect("dashboard:reviews")


@staff_member_required
@require_POST
def review_unapprove(request, pk):
    review = get_object_or_404(Review, pk=pk)
    review.is_approved = False
    review.save(update_fields=["is_approved", "updated_at"])
    _recompute_rating(review.product)
    messages.success(request, "Review hidden (unapproved).")
    return redirect("dashboard:reviews")


@staff_member_required
@require_POST
def review_delete(request, pk):
    review = get_object_or_404(Review, pk=pk)
    product = review.product
    review.delete()
    _recompute_rating(product)
    messages.success(request, "Review deleted.")
    return redirect("dashboard:reviews")


# =====================================================================
# Blog management
# =====================================================================

@staff_member_required
def blog_posts(request):
    qs = BlogPost.objects.select_related("author", "category").order_by("-created_at")
    qs = _search_qs(qs, request.GET.get("q", ""), ["title", "excerpt"])
    status = request.GET.get("status", "")
    if status:
        qs = qs.filter(status=status)
    page = _paginate(request, qs, 15)
    return render(request, "dashboard/blog_posts.html", {
        "posts": page,
        "status_filter": status,
        "q": request.GET.get("q", ""),
        "page_title": "Blog Posts",
    })


@staff_member_required
def blog_post_add(request):
    form = BlogPostForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        post = form.save(commit=False)
        post.author = request.user
        post.save()
        messages.success(request, f'Post "{post.title}" created.')
        return redirect("dashboard:blog_posts")
    return render(request, "dashboard/blog_post_form.html", {
        "form": form, "post": None, "page_title": "New Blog Post",
    })


@staff_member_required
def blog_post_edit(request, pk):
    post = get_object_or_404(BlogPost, pk=pk)
    form = BlogPostForm(request.POST or None, request.FILES or None, instance=post)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, f'Post "{post.title}" updated.')
        return redirect("dashboard:blog_posts")
    return render(request, "dashboard/blog_post_form.html", {
        "form": form, "post": post, "page_title": f"Edit — {post.title[:40]}",
    })


@staff_member_required
@require_POST
def blog_post_delete(request, pk):
    post = get_object_or_404(BlogPost, pk=pk)
    if post.cover_image:
        post.cover_image.delete(save=False)
    title = post.title
    post.delete()
    messages.success(request, f'Post "{title}" deleted.')
    return redirect("dashboard:blog_posts")


@staff_member_required
def blog_categories(request):
    cats = BlogCategory.objects.annotate(n_posts=Count("posts")).order_by("name")
    form = BlogCategoryForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        cat = form.save()
        messages.success(request, f'Blog category "{cat.name}" created.')
        return redirect("dashboard:blog_categories")
    return render(request, "dashboard/blog_categories.html", {
        "categories": cats, "form": form, "page_title": "Blog Categories",
    })


@staff_member_required
@require_POST
def blog_category_delete(request, pk):
    cat = get_object_or_404(BlogCategory, pk=pk)
    if cat.posts.exists():
        messages.error(request,
                       f'Cannot delete "{cat.name}" — posts still use it.')
    else:
        name = cat.name
        cat.delete()
        messages.success(request, f'Blog category "{name}" deleted.')
    return redirect("dashboard:blog_categories")


@staff_member_required
def blog_comments(request):
    state = request.GET.get("state", "all")
    qs = Comment.objects.select_related("post", "user").order_by("-created_at")
    if state == "approved":
        qs = qs.filter(is_approved=True)
    elif state == "pending":
        qs = qs.filter(is_approved=False)
    page = _paginate(request, qs, 20)
    counts = {
        "all": Comment.objects.count(),
        "approved": Comment.objects.filter(is_approved=True).count(),
        "pending": Comment.objects.filter(is_approved=False).count(),
    }
    return render(request, "dashboard/blog_comments.html", {
        "comments": page, "state": state, "counts": counts,
        "page_title": "Blog Comments",
    })


@staff_member_required
@require_POST
def comment_approve(request, pk):
    comment = get_object_or_404(Comment, pk=pk)
    comment.is_approved = True
    comment.save(update_fields=["is_approved", "updated_at"])
    messages.success(request, "Comment approved.")
    return redirect("dashboard:blog_comments")


@staff_member_required
@require_POST
def comment_unapprove(request, pk):
    comment = get_object_or_404(Comment, pk=pk)
    comment.is_approved = False
    comment.save(update_fields=["is_approved", "updated_at"])
    messages.success(request, "Comment hidden.")
    return redirect("dashboard:blog_comments")


@staff_member_required
@require_POST
def comment_delete(request, pk):
    comment = get_object_or_404(Comment, pk=pk)
    comment.delete()
    messages.success(request, "Comment deleted.")
    return redirect("dashboard:blog_comments")


# =====================================================================
# Home-page content: banners, showcases, testimonials
# =====================================================================


@staff_member_required
def banners(request):
    items = Banner.objects.all().order_by("order", "-created_at")
    return render(request, "dashboard/banners.html", {
        "items": items, "page_title": "Home Banners",
    })


@staff_member_required
def banner_add(request):
    form = BannerForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        obj = form.save()
        messages.success(request, f'Banner "{obj.title}" created.')
        return redirect("dashboard:banners")
    return render(request, "dashboard/banner_form.html", {
        "form": form, "object": None, "page_title": "Add Banner",
    })


@staff_member_required
def banner_edit(request, pk):
    obj = get_object_or_404(Banner, pk=pk)
    form = BannerForm(request.POST or None, request.FILES or None, instance=obj)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, f'Banner "{obj.title}" updated.')
        return redirect("dashboard:banners")
    return render(request, "dashboard/banner_form.html", {
        "form": form, "object": obj, "page_title": f"Edit — {obj.title[:40]}",
    })


@staff_member_required
@require_POST
def banner_delete(request, pk):
    obj = get_object_or_404(Banner, pk=pk)
    if obj.image:
        obj.image.delete(save=False)
    title = obj.title
    obj.delete()
    messages.success(request, f'Banner "{title}" deleted.')
    return redirect("dashboard:banners")


@staff_member_required
@require_POST
def banner_toggle(request, pk):
    obj = get_object_or_404(Banner, pk=pk)
    obj.is_active = not obj.is_active
    obj.save(update_fields=["is_active", "updated_at"])
    messages.success(request, f'Banner "{obj.title}" '
                              f'{"activated" if obj.is_active else "hidden"}.')
    return redirect("dashboard:banners")


@staff_member_required
def showcases(request):
    items = CategoryShowcase.objects.all().order_by("order", "name")
    return render(request, "dashboard/showcases.html", {
        "items": items, "page_title": "Homepage Showcases",
    })


@staff_member_required
def showcase_add(request):
    form = ShowcaseForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        obj = form.save()
        messages.success(request, f'Showcase "{obj.name}" created.')
        return redirect("dashboard:showcases")
    return render(request, "dashboard/showcase_form.html", {
        "form": form, "object": None, "page_title": "Add Showcase",
    })


@staff_member_required
def showcase_edit(request, pk):
    obj = get_object_or_404(CategoryShowcase, pk=pk)
    form = ShowcaseForm(request.POST or None, request.FILES or None, instance=obj)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, f'Showcase "{obj.name}" updated.')
        return redirect("dashboard:showcases")
    return render(request, "dashboard/showcase_form.html", {
        "form": form, "object": obj, "page_title": f"Edit — {obj.name}",
    })


@staff_member_required
@require_POST
def showcase_delete(request, pk):
    obj = get_object_or_404(CategoryShowcase, pk=pk)
    if obj.image:
        obj.image.delete(save=False)
    name = obj.name
    obj.delete()
    messages.success(request, f'Showcase "{name}" deleted.')
    return redirect("dashboard:showcases")


@staff_member_required
def testimonials(request):
    items = Testimonial.objects.all().order_by("-created_at")
    return render(request, "dashboard/testimonials.html", {
        "items": items, "page_title": "Testimonials",
    })


@staff_member_required
def testimonial_add(request):
    form = TestimonialForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        obj = form.save()
        messages.success(request, f'Testimonial from "{obj.name}" added.')
        return redirect("dashboard:testimonials")
    return render(request, "dashboard/testimonial_form.html", {
        "form": form, "object": None, "page_title": "Add Testimonial",
    })


@staff_member_required
def testimonial_edit(request, pk):
    obj = get_object_or_404(Testimonial, pk=pk)
    form = TestimonialForm(request.POST or None, request.FILES or None, instance=obj)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, f'Testimonial from "{obj.name}" updated.')
        return redirect("dashboard:testimonials")
    return render(request, "dashboard/testimonial_form.html", {
        "form": form, "object": obj, "page_title": f"Edit — {obj.name}",
    })


@staff_member_required
@require_POST
def testimonial_delete(request, pk):
    obj = get_object_or_404(Testimonial, pk=pk)
    if obj.avatar:
        obj.avatar.delete(save=False)
    name = obj.name
    obj.delete()
    messages.success(request, f'Testimonial from "{name}" deleted.')
    return redirect("dashboard:testimonials")


# =====================================================================
# Messages + Newsletter
# =====================================================================

@staff_member_required
def messages_view(request):
    """Contact form inbox: filter by read/unread, mark read/unread, delete."""
    state = request.GET.get("state", "all")
    msgs = ContactMessage.objects.all().order_by("-created_at")
    if state == "unread":
        msgs = msgs.filter(is_read=False)
    elif state == "read":
        msgs = msgs.filter(is_read=True)
    counts = {
        "all": ContactMessage.objects.count(),
        "unread": ContactMessage.objects.filter(is_read=False).count(),
        "read": ContactMessage.objects.filter(is_read=True).count(),
    }
    return render(request, "dashboard/messages.html", {
        "msgs": msgs, "state": state, "counts": counts,
        "page_title": "Messages",
    })


@staff_member_required
@require_POST
def messages_read_all(request):
    """Mark every contact message as read (inbox toolbar action)."""
    n = ContactMessage.objects.filter(is_read=False).update(is_read=True)
    messages.success(request, f"{n} message(s) marked as read.")
    return redirect("dashboard:messages")


@staff_member_required
@require_POST
def message_read(request, pk):
    ContactMessage.objects.filter(pk=pk).update(is_read=True)
    messages.success(request, "Marked as read.")
    return redirect("dashboard:messages")


@staff_member_required
@require_POST
def message_unread(request, pk):
    ContactMessage.objects.filter(pk=pk).update(is_read=False)
    messages.success(request, "Marked as unread.")
    return redirect("dashboard:messages")


@staff_member_required
@require_POST
def message_delete(request, pk):
    ContactMessage.objects.filter(pk=pk).delete()
    messages.success(request, "Message deleted.")
    return redirect("dashboard:messages")


@staff_member_required
def newsletter(request):
    subs = NewsletterSubscriber.objects.all().order_by("-created_at")
    return render(request, "dashboard/newsletter.html", {
        "subs": subs,
        "active_count": NewsletterSubscriber.objects.filter(is_active=True).count(),
        "page_title": "Newsletter",
    })


@staff_member_required
@require_POST
def subscriber_toggle(request, pk):
    sub = get_object_or_404(NewsletterSubscriber, pk=pk)
    sub.is_active = not sub.is_active
    sub.save(update_fields=["is_active", "updated_at"])
    return redirect("dashboard:newsletter")


@staff_member_required
@require_POST
def subscriber_delete(request, pk):
    NewsletterSubscriber.objects.filter(pk=pk).delete()
    messages.success(request, "Subscriber removed.")
    return redirect("dashboard:newsletter")


@staff_member_required
def newsletter_export_csv(request):
    rows = [[s.email, s.created_at.strftime("%Y-%m-%d"),
             "yes" if s.is_active else "no"]
            for s in NewsletterSubscriber.objects.all()]
    return _csv_response(rows, ["Email", "Subscribed at", "Active"],
                         "newsletter_subscribers.csv")


# =====================================================================
# Site settings
# =====================================================================

@staff_member_required
def site_settings(request):
    """Edit the singleton SiteSettings — store identity, contact info,
    shipping rules, announcement bar."""
    cfg = SiteSettings.load()
    form = SiteSettingsForm(request.POST or None, instance=cfg)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Site settings saved — live on the store immediately.")
        return redirect("dashboard:site_settings")
    return render(request, "dashboard/settings.html", {
        "form": form, "cfg": cfg, "page_title": "Site Settings",
    })
