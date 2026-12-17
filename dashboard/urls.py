"""Dashboard URLs — the dedicated admin panel.

All views are @staff_member_required; regular customers can never reach them.
"""
from django.urls import path
from . import views

app_name = "dashboard"

urlpatterns = [
    # Overview + analytics
    path("", views.overview, name="overview"),
    path("analytics/", views.analytics, name="analytics"),

    # Orders
    path("orders/", views.orders, name="orders"),
    path("orders/export/", views.export_orders_csv, name="orders_export"),
    path("orders/<str:order_number>/", views.order_detail, name="order_detail"),
    path("orders/<str:order_number>/quick-status/", views.order_quick_status, name="order_quick_status"),

    # Products
    path("products/", views.products, name="products"),
    path("products/add/", views.product_add, name="product_add"),
    path("products/<int:pk>/edit/", views.product_edit, name="product_edit"),
    path("products/<int:pk>/delete/", views.product_delete, name="product_delete"),
    path("products/<int:pk>/toggle/", views.product_toggle, name="product_toggle"),
    path("products/<int:pk>/image/delete/", views.product_image_delete, name="product_image_delete"),
    path("products/<int:pk>/gallery/add/", views.product_gallery_add, name="product_gallery_add"),
    path("products/<int:pk>/gallery/<int:image_pk>/delete/", views.product_gallery_delete, name="product_gallery_delete"),
    path("products/<int:pk>/variations/add/", views.variation_add, name="variation_add"),
    path("products/<int:pk>/variations/<int:variation_pk>/delete/", views.variation_delete, name="variation_delete"),

    # Categories
    path("categories/", views.categories, name="categories"),
    path("categories/add/", views.category_add, name="category_add"),
    path("categories/<int:pk>/edit/", views.category_edit, name="category_edit"),
    path("categories/<int:pk>/delete/", views.category_delete, name="category_delete"),

    # Inventory
    path("inventory/", views.inventory, name="inventory"),
    path("inventory/<int:pk>/stock/", views.inventory_stock, name="inventory_stock"),

    # Customers
    path("customers/", views.customers, name="customers"),
    path("customers/<int:pk>/", views.customer_detail, name="customer_detail"),

    # Coupons
    path("coupons/", views.coupons, name="coupons"),
    path("coupons/add/", views.coupon_add, name="coupon_add"),
    path("coupons/<int:pk>/edit/", views.coupon_edit, name="coupon_edit"),
    path("coupons/<int:pk>/delete/", views.coupon_delete, name="coupon_delete"),
    path("coupons/<int:pk>/toggle/", views.coupon_toggle, name="coupon_toggle"),

    # Reviews moderation
    path("reviews/", views.reviews, name="reviews"),
    path("reviews/<int:pk>/approve/", views.review_approve, name="review_approve"),
    path("reviews/<int:pk>/unapprove/", views.review_unapprove, name="review_unapprove"),
    path("reviews/<int:pk>/delete/", views.review_delete, name="review_delete"),

    # Blog management
    path("blog/", views.blog_posts, name="blog_posts"),
    path("blog/add/", views.blog_post_add, name="blog_post_add"),
    path("blog/<int:pk>/edit/", views.blog_post_edit, name="blog_post_edit"),
    path("blog/<int:pk>/delete/", views.blog_post_delete, name="blog_post_delete"),
    path("blog/categories/", views.blog_categories, name="blog_categories"),
    path("blog/categories/<int:pk>/delete/", views.blog_category_delete, name="blog_category_delete"),
    path("blog/comments/", views.blog_comments, name="blog_comments"),
    path("blog/comments/<int:pk>/approve/", views.comment_approve, name="comment_approve"),
    path("blog/comments/<int:pk>/unapprove/", views.comment_unapprove, name="comment_unapprove"),
    path("blog/comments/<int:pk>/delete/", views.comment_delete, name="comment_delete"),

    # Home-page content
    path("banners/", views.banners, name="banners"),
    path("banners/add/", views.banner_add, name="banner_add"),
    path("banners/<int:pk>/edit/", views.banner_edit, name="banner_edit"),
    path("banners/<int:pk>/delete/", views.banner_delete, name="banner_delete"),
    path("banners/<int:pk>/toggle/", views.banner_toggle, name="banner_toggle"),
    path("showcases/", views.showcases, name="showcases"),
    path("showcases/add/", views.showcase_add, name="showcase_add"),
    path("showcases/<int:pk>/edit/", views.showcase_edit, name="showcase_edit"),
    path("showcases/<int:pk>/delete/", views.showcase_delete, name="showcase_delete"),
    path("testimonials/", views.testimonials, name="testimonials"),
    path("testimonials/add/", views.testimonial_add, name="testimonial_add"),
    path("testimonials/<int:pk>/edit/", views.testimonial_edit, name="testimonial_edit"),
    path("testimonials/<int:pk>/delete/", views.testimonial_delete, name="testimonial_delete"),

    # Inbox
    path("messages/", views.messages_view, name="messages"),
    path("messages/read-all/", views.messages_read_all, name="messages_read_all"),
    path("messages/<int:pk>/read/", views.message_read, name="message_read"),
    path("messages/<int:pk>/unread/", views.message_unread, name="message_unread"),
    path("messages/<int:pk>/delete/", views.message_delete, name="message_delete"),
    path("newsletter/", views.newsletter, name="newsletter"),
    path("newsletter/<int:pk>/toggle/", views.subscriber_toggle, name="subscriber_toggle"),
    path("newsletter/<int:pk>/delete/", views.subscriber_delete, name="subscriber_delete"),
    path("newsletter/export/", views.newsletter_export_csv, name="newsletter_export"),

    # Site settings
    path("settings/", views.site_settings, name="site_settings"),
]
