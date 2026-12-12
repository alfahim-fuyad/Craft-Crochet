"""Dashboard URLs."""
from django.urls import path
from . import views

app_name = "dashboard"

urlpatterns = [
    path("", views.overview, name="overview"),
    path("orders/", views.orders, name="orders"),
    path("orders/<str:order_number>/", views.order_detail, name="order_detail"),
    path("products/", views.products, name="products"),
    path("products/add/", views.product_add, name="product_add"),
    path("products/<int:pk>/edit/", views.product_edit, name="product_edit"),
    path("products/<int:pk>/image/delete/", views.product_image_delete, name="product_image_delete"),
    path("categories/", views.categories, name="categories"),
    path("categories/add/", views.category_add, name="category_add"),
    path("categories/<int:pk>/edit/", views.category_edit, name="category_edit"),
    path("categories/<int:pk>/delete/", views.category_delete, name="category_delete"),
    path("customers/", views.customers, name="customers"),
    path("coupons/", views.coupons, name="coupons"),
    path("messages/", views.messages_view, name="messages"),
    path("sales/", views.sales_report, name="sales_report"),
]
