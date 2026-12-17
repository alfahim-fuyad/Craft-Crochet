"""Store models: Category, Product, images, variations, cart, orders, coupons, reviews.

Optimized for low RAM and fast reads:
- select_related/prefetch_related used in queries.
- Indexes on hot filter columns.
- Denormalized price/sold_count for fast sorting without joins.
"""
from decimal import Decimal

from django.conf import settings
from django.db import models
from django.utils.text import slugify
from django.core.validators import MinValueValidator

from core.utils import unique_slug


class Timestamped(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class Category(Timestamped):
    """Product category with optional parent (subcategory support)."""
    name = models.CharField(max_length=80, unique=True)
    slug = models.SlugField(max_length=90, unique=True, blank=True)
    parent = models.ForeignKey(
        "self", on_delete=models.CASCADE, null=True, blank=True, related_name="children"
    )
    description = models.TextField(max_length=300, blank=True)
    image = models.ImageField(upload_to="categories/", blank=True)
    is_active = models.BooleanField(default=True)
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["order", "name"]
        verbose_name_plural = "categories"
        indexes = [models.Index(fields=["slug"]), models.Index(fields=["is_active"])]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_slug(Category, self.name, max_length=90)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name

    @property
    def product_count(self):
        return self.products.filter(is_active=True).count()


class Product(Timestamped):
    """Handmade product with badges, pricing, stock."""
    name = models.CharField(max_length=140)
    slug = models.SlugField(max_length=150, unique=True, blank=True)
    category = models.ForeignKey(
        Category, on_delete=models.PROTECT, related_name="products"
    )
    short_description = models.CharField(max_length=200, blank=True)
    description = models.TextField(max_length=2000)
    price = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
    discount_price = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True, validators=[MinValueValidator(0)]
    )
    stock = models.PositiveIntegerField(default=0)
    sku = models.CharField(max_length=40, unique=True, blank=True)
    main_image = models.ImageField(upload_to="products/", blank=True)
    is_active = models.BooleanField(default=True)
    is_featured = models.BooleanField(default=False)
    is_best_seller = models.BooleanField(default=False)
    is_new_arrival = models.BooleanField(default=False)
    is_trending = models.BooleanField(default=False)
    sold_count = models.PositiveIntegerField(default=0)
    rating_avg = models.DecimalField(max_digits=3, decimal_places=2, default=0)
    rating_count = models.PositiveIntegerField(default=0)
    tags = models.CharField(max_length=200, blank=True, help_text="Comma separated")

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["slug"]),
            models.Index(fields=["is_active", "is_featured"]),
            models.Index(fields=["is_active", "is_best_seller"]),
            models.Index(fields=["is_active", "is_trending"]),
            models.Index(fields=["category", "is_active"]),
            models.Index(fields=["price"]),
        ]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_slug(Product, self.name, max_length=150)
        if not self.sku:
            # slug[:8] alone collides for similar names (pk is still empty on
            # first save), so append a short random suffix for uniqueness.
            import uuid
            base = slugify(self.name)[:8].upper() or "ITEM"
            self.sku = f"CC-{base}-{uuid.uuid4().hex[:4].upper()}"
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name

    @property
    def effective_price(self):
        """Lowest applicable price."""
        if self.discount_price and self.discount_price < self.price:
            return self.discount_price
        return self.price

    @property
    def discount_percent(self):
        if self.discount_price and self.discount_price < self.price:
            return int(((self.price - self.discount_price) / self.price) * 100)
        return 0

    @property
    def in_stock(self):
        return self.stock > 0

    @property
    def badge(self):
        if self.is_best_seller:
            return ("Best Seller", "danger")
        if self.is_new_arrival:
            return ("New", "primary")
        if self.is_trending:
            return ("Trending", "accent")
        if self.discount_percent > 0:
            return (f"-{self.discount_percent}%", "warning")
        return None


class ProductImage(Timestamped):
    """Additional product gallery images."""
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="images")
    image = models.ImageField(upload_to="products/gallery/")
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["order"]


class ProductVariation(Timestamped):
    """Size/color/style variations."""
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="variations")
    name = models.CharField(max_length=50, help_text="e.g. Color, Size")
    value = models.CharField(max_length=50, help_text="e.g. Red, Large")
    price_adjustment = models.DecimalField(
        max_digits=8, decimal_places=2, default=0, validators=[MinValueValidator(0)]
    )
    stock = models.PositiveIntegerField(default=0)

    class Meta:
        unique_together = ("product", "name", "value")
        ordering = ["name", "value"]

    def __str__(self):
        return f"{self.product.name} — {self.name}: {self.value}"


class Coupon(Timestamped):
    """Discount coupon."""
    code = models.CharField(max_length=30, unique=True)
    discount_percent = models.PositiveSmallIntegerField(default=10)
    max_uses = models.PositiveIntegerField(default=100)
    used_count = models.PositiveIntegerField(default=0)
    min_order = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    valid_from = models.DateTimeField(null=True, blank=True)
    valid_to = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.code


class Review(Timestamped):
    """Customer product reviews with optional images."""
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="reviews")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    rating = models.PositiveSmallIntegerField(default=5)
    title = models.CharField(max_length=120)
    body = models.TextField(max_length=800)
    image = models.ImageField(upload_to="reviews/", blank=True)
    is_approved = models.BooleanField(default=True)

    class Meta:
        ordering = ["-created_at"]
        unique_together = ("product", "user")
        indexes = [models.Index(fields=["product", "is_approved"])]


# ---------- Cart ----------

class Cart(models.Model):
    """Session or user cart. Single row per session/user."""
    session_key = models.CharField(max_length=40, null=True, blank=True, db_index=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, null=True, blank=True
    )
    coupon = models.ForeignKey(Coupon, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Cart #{self.pk} ({self.user or self.session_key})"

    # ---- Computed totals (SQL aggregates, memoized per instance) ----
    # The old properties loaded EVERY CartItem row into memory and re-ran
    # the query on each template access (cart pages cost 5-6 queries and
    # hydrated rows just to sum prices in Python).

    @classmethod
    def _line_total_expr(cls):
        """unit_price × quantity as a SQL expression.

        unit_price = least(price, discount_price) + variation adjustment —
        mirrors CartItem.unit_price / Product.effective_price in Python.
        """
        from django.db.models import DecimalField, ExpressionWrapper, F, Value
        from django.db.models.functions import Coalesce, Least

        unit_price = Least(
            F("product__price"),
            Coalesce("product__discount_price", F("product__price")),
        ) + Coalesce("variation__price_adjustment", Value(Decimal("0")))
        return ExpressionWrapper(
            F("quantity") * unit_price,
            output_field=DecimalField(max_digits=12, decimal_places=2),
        )

    @property
    def item_count(self):
        if not hasattr(self, "_item_count"):
            from django.db.models import Sum, Value
            from django.db.models.functions import Coalesce

            self._item_count = self.items.aggregate(
                s=Coalesce(Sum("quantity"), Value(0))
            )["s"]
        return self._item_count

    @property
    def subtotal(self):
        if not hasattr(self, "_subtotal"):
            from django.db.models import Sum, Value
            from django.db.models.functions import Coalesce

            self._subtotal = self.items.aggregate(
                s=Coalesce(Sum(self._line_total_expr()), Value(Decimal("0")))
            )["s"] or Decimal("0")
        return self._subtotal

    @property
    def discount(self):
        if not hasattr(self, "_discount"):
            self._discount = Decimal("0")
            if self.coupon_id and self.coupon and self.coupon.is_active:
                sub = self.subtotal
                if sub >= self.coupon.min_order:
                    self._discount = (sub * self.coupon.discount_percent) / 100
        return self._discount

    @property
    def total(self):
        return self.subtotal - self.discount


class CartItem(models.Model):
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    variation = models.ForeignKey(
        ProductVariation, on_delete=models.SET_NULL, null=True, blank=True
    )
    quantity = models.PositiveIntegerField(default=1)

    class Meta:
        unique_together = ("cart", "product", "variation")

    @property
    def unit_price(self):
        base = self.product.effective_price
        if self.variation:
            base += self.variation.price_adjustment
        return base

    @property
    def line_total(self):
        return self.unit_price * self.quantity


# ---------- Orders ----------

class Order(Timestamped):
    """Customer order."""
    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("processing", "Processing"),
        ("shipped", "Shipped"),
        ("delivered", "Delivered"),
        ("cancelled", "Cancelled"),
    ]
    PAYMENT_CHOICES = [
        ("cod", "Cash on Delivery"),
        ("bkash", "bKash"),
        ("nagad", "Nagad"),
        ("sslcommerz", "SSLCommerz"),
    ]

    order_number = models.CharField(max_length=20, unique=True, db_index=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="orders"
    )
    # Billing/shipping snapshot
    full_name = models.CharField(max_length=100)
    email = models.EmailField()
    phone = models.CharField(max_length=30)
    address = models.CharField(max_length=200)
    city = models.CharField(max_length=80)
    district = models.CharField(max_length=80)
    postal_code = models.CharField(max_length=20, blank=True)
    notes = models.TextField(max_length=400, blank=True)

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")
    payment_method = models.CharField(max_length=20, choices=PAYMENT_CHOICES, default="cod")
    payment_status = models.CharField(max_length=20, default="unpaid")
    transaction_id = models.CharField(max_length=60, blank=True)

    subtotal = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    discount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    shipping_charge = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    total = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    coupon_code = models.CharField(max_length=30, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status"]),
            models.Index(fields=["user"]),
            models.Index(fields=["created_at"]),
        ]

    def __str__(self):
        return self.order_number

    @property
    def status_color(self):
        return {
            "pending": "warning",
            "processing": "primary",
            "shipped": "info",
            "delivered": "success",
            "cancelled": "danger",
        }.get(self.status, "secondary")


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    variation = models.ForeignKey(
        ProductVariation, on_delete=models.SET_NULL, null=True, blank=True
    )
    product_name = models.CharField(max_length=140)
    quantity = models.PositiveIntegerField(default=1)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    line_total = models.DecimalField(max_digits=10, decimal_places=2)

    def __str__(self):
        return f"{self.product_name} × {self.quantity}"
