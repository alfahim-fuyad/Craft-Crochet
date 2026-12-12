"""Dashboard views: admin analytics, sales reports, manage products/orders.

Staff-only access with role-based behavior. Lightweight aggregations.
"""
from datetime import timedelta
from django.db.models import Sum, Count, Q
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.views.decorators.http import require_POST
from django.utils import timezone
from django.conf import settings

from store.models import Product, Order, OrderItem, Category, Coupon
from core.models import ContactMessage, NewsletterSubscriber


@staff_member_required
def overview(request):
    """Dashboard overview with key metrics."""
    today = timezone.now()
    month_ago = today - timedelta(days=30)

    total_sales = Order.objects.filter(status__in=["delivered", "shipped"]).aggregate(Sum("total"))["total__sum"] or 0
    total_orders = Order.objects.count()
    pending_orders = Order.objects.filter(status="pending").count()
    total_customers = (
        Order.objects.values("email").distinct().count()
    )
    total_products = Product.objects.count()
    low_stock = Product.objects.filter(stock__lt=5, is_active=True).count()
    monthly_revenue = (
        Order.objects.filter(created_at__gte=month_ago, status__in=["delivered", "shipped"])
        .aggregate(Sum("total"))["total__sum"] or 0
    )

    # Recent orders
    recent_orders = Order.objects.select_related("user").order_by("-created_at")[:8]

    # Top selling products
    top_products = (
        Product.objects.filter(is_active=True).order_by("-sold_count")[:5]
        .values("name", "sold_count", "price")
    )

    # Sales last 7 days (lightweight)
    last_7 = []
    for i in range(6, -1, -1):
        day = (today - timedelta(days=i)).date()
        day_total = Order.objects.filter(
            created_at__date=day, status__in=["delivered", "shipped"]
        ).aggregate(Sum("total"))["total__sum"] or 0
        last_7.append({"day": day.strftime("%a"), "total": float(day_total)})

    unread_messages = ContactMessage.objects.filter(is_read=False).count()
    newsletter_subs = NewsletterSubscriber.objects.filter(is_active=True).count()

    context = {
        "total_sales": total_sales,
        "total_orders": total_orders,
        "pending_orders": pending_orders,
        "total_customers": total_customers,
        "total_products": total_products,
        "low_stock": low_stock,
        "monthly_revenue": monthly_revenue,
        "recent_orders": recent_orders,
        "top_products": top_products,
        "last_7": last_7,
        "unread_messages": unread_messages,
        "newsletter_subs": newsletter_subs,
    }
    return render(request, "dashboard/overview.html", context)


@staff_member_required
def orders(request):
    status_filter = request.GET.get("status", "")
    qs = Order.objects.select_related("user").order_by("-created_at")
    if status_filter:
        qs = qs.filter(status=status_filter)
    from django.core.paginator import Paginator
    paginator = Paginator(qs, settings.DASHBOARD_PER_PAGE)
    page = request.GET.get("page", 1)
    orders_page = paginator.get_page(page)
    return render(request, "dashboard/orders.html", {
        "orders": orders_page, "status_filter": status_filter,
        "status_choices": Order.STATUS_CHOICES,
    })


@staff_member_required
def order_detail(request, order_number):
    order = get_object_or_404(Order, order_number=order_number)
    if request.method == "POST":
        new_status = request.POST.get("status")
        if new_status in dict(Order.STATUS_CHOICES):
            order.status = new_status
            if new_status == "delivered":
                order.payment_status = "paid"
            order.save()
            messages.success(request, f"Order {order.order_number} updated to {new_status}.")
            return redirect("dashboard:order_detail", order_number=order.order_number)
    items = order.items.select_related("product")
    return render(request, "dashboard/order_detail.html", {"order": order, "items": items})


@staff_member_required
def products(request):
    qs = Product.objects.select_related("category").order_by("-created_at")
    cat = request.GET.get("category")
    if cat:
        qs = qs.filter(category__slug=cat)
    from django.core.paginator import Paginator
    paginator = Paginator(qs, settings.DASHBOARD_PER_PAGE)
    page = request.GET.get("page", 1)
    products_page = paginator.get_page(page)
    categories = Category.objects.all()
    return render(request, "dashboard/products.html", {
        "products": products_page, "categories": categories,
    })


@staff_member_required
def customers(request):
    """Customers derived from orders (denormalized, no extra table)."""
    from django.db.models import Count, Sum
    customers = (
        Order.objects.values("email", "full_name", "phone")
        .annotate(order_count=Count("id"), spent=Sum("total"))
        .order_by("-spent")[:50]
    )
    return render(request, "dashboard/customers.html", {"customers": customers})


@staff_member_required
def coupons(request):
    coupons = Coupon.objects.all().order_by("-created_at")
    return render(request, "dashboard/coupons.html", {"coupons": coupons})


@staff_member_required
def messages_view(request):
    msgs = ContactMessage.objects.all().order_by("-created_at")
    if request.method == "POST":
        pk = request.POST.get("pk")
        ContactMessage.objects.filter(pk=pk).update(is_read=True)
        messages.success(request, "Marked as read.")
        return redirect("dashboard:messages")
    return render(request, "dashboard/messages.html", {"messages": msgs})


@staff_member_required
def sales_report(request):
    """Sales report by status and payment method."""
    by_status = (
        Order.objects.values("status").annotate(count=Count("id"), revenue=Sum("total"))
    )
    by_payment = (
        Order.objects.values("payment_method").annotate(count=Count("id"), revenue=Sum("total"))
    )
    last_30 = (
        Order.objects.filter(created_at__gte=timezone.now() - timedelta(days=30))
        .aggregate(revenue=Sum("total"), orders=Count("id"))
    )
    return render(request, "dashboard/sales_report.html", {
        "by_status": by_status, "by_payment": by_payment, "last_30": last_30,
    })


# ---------- Product management (full edit access) ----------

@staff_member_required
def product_add(request):
    """Add a new product — image uploads straight through."""
    from .forms import ProductForm

    form = ProductForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        product = form.save()
        messages.success(request, f'Product "{product.name}" created.')
        return redirect("dashboard:products")
    return render(request, "dashboard/product_form.html", {
        "form": form, "product": None,
    })


@staff_member_required
def product_edit(request, pk):
    """Edit every product field: name, price, discount, stock, status,
    description, category, image upload/replace."""
    from .forms import ProductForm

    product = get_object_or_404(Product, pk=pk)
    form = ProductForm(request.POST or None, request.FILES or None, instance=product)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, f'Product "{product.name}" updated.')
        return redirect("dashboard:products")
    return render(request, "dashboard/product_form.html", {
        "form": form, "product": product,
    })


@staff_member_required
@require_POST
def product_image_delete(request, pk):
    """Delete/replace support: removes the current product image file."""
    product = get_object_or_404(Product, pk=pk)
    if product.main_image:
        product.main_image.delete(save=False)
        product.main_image.name = ""
        product.save(update_fields=["main_image"])
        messages.success(request, f'Image removed from "{product.name}".')
    return redirect("dashboard:product_edit", pk=product.pk)


# ---------- Category management ----------

@staff_member_required
def categories(request):
    """Category list with product counts + add/edit/delete access."""
    cats = Category.objects.select_related("parent").annotate(
        n_products=Count("products", distinct=True)
    ).order_by("order", "name")
    return render(request, "dashboard/categories.html", {"categories": cats})


@staff_member_required
def category_add(request):
    from .forms import CategoryForm

    form = CategoryForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        cat = form.save()
        messages.success(request, f'Category "{cat.name}" created.')
        return redirect("dashboard:categories")
    return render(request, "dashboard/category_form.html", {
        "form": form, "category": None,
    })


@staff_member_required
def category_edit(request, pk):
    from .forms import CategoryForm

    cat = get_object_or_404(Category, pk=pk)
    form = CategoryForm(request.POST or None, request.FILES or None, instance=cat)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, f'Category "{cat.name}" updated.')
        return redirect("dashboard:categories")
    return render(request, "dashboard/category_form.html", {
        "form": form, "category": cat,
    })


@staff_member_required
@require_POST
def category_delete(request, pk):
    """Delete a category — blocked while it still has products."""
    cat = get_object_or_404(Category, pk=pk)
    if cat.products.exists():
        messages.error(
            request,
            f'Cannot delete "{cat.name}" — it still has products. Move or delete them first.',
        )
    else:
        if cat.image:
            cat.image.delete(save=False)
        name = cat.name
        cat.delete()
        messages.success(request, f'Category "{name}" deleted.')
    return redirect("dashboard:categories")
