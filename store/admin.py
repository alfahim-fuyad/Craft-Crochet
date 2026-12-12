"""Store admin registration."""
from django.contrib import admin
from django.utils.html import format_html
from store.models import (
    Category, Product, ProductImage, ProductVariation,
    Cart, CartItem, Coupon, Order, OrderItem, Review,
)


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "parent", "is_active", "order", "product_count")
    list_filter = ("is_active", "parent")
    list_editable = ("is_active", "order")
    prepopulated_fields = {"slug": ("name",)}
    search_fields = ("name",)


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "price", "discount_price", "stock", "is_active",
                    "is_featured", "is_best_seller", "is_trending")
    list_filter = ("is_active", "is_featured", "is_best_seller", "is_new_arrival",
                   "is_trending", "category")
    list_editable = ("price", "discount_price", "stock", "is_active",
                     "is_featured", "is_best_seller", "is_trending")
    prepopulated_fields = {"slug": ("name",)}
    search_fields = ("name", "sku", "tags")
    readonly_fields = ("rating_avg", "rating_count", "sold_count")
    list_per_page = 30


@admin.register(ProductImage)
class ProductImageAdmin(admin.ModelAdmin):
    list_display = ("product", "order")
    list_filter = ("product__category",)


@admin.register(ProductVariation)
class ProductVariationAdmin(admin.ModelAdmin):
    list_display = ("product", "name", "value", "price_adjustment", "stock")
    list_filter = ("name",)


@admin.register(Coupon)
class CouponAdmin(admin.ModelAdmin):
    list_display = ("code", "discount_percent", "min_order", "used_count",
                    "max_uses", "is_active")
    list_editable = ("is_active",)


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ("product_name", "quantity", "unit_price", "line_total")


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("order_number", "full_name", "total", "status", "payment_method",
                    "payment_status", "created_at")
    list_filter = ("status", "payment_method", "payment_status")
    list_editable = ("status", "payment_status")
    search_fields = ("order_number", "full_name", "email", "phone")
    readonly_fields = ("subtotal", "discount", "shipping_charge", "total", "coupon_code",
                       "created_at", "updated_at")
    inlines = [OrderItemInline]
    list_per_page = 25


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ("product", "user", "rating", "title", "is_approved", "created_at")
    list_filter = ("is_approved", "rating")
    list_editable = ("is_approved",)


# Cart models are session-driven; registered read-only for insight
@admin.register(Cart)
class CartAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "session_key", "item_count", "updated_at")
    list_filter = ("updated_at",)
    search_fields = ("user__username", "session_key")
