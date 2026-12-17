"""Store URL routes."""
from django.urls import path
from . import views

app_name = "store"

urlpatterns = [
    path("", views.product_list, name="product_list"),
    path("best-sellers/", views.best_sellers, name="best_sellers"),
    path("new-arrivals/", views.new_arrivals, name="new_arrivals"),
    path("search-suggestions/", views.search_suggestions, name="search_suggestions"),
    path("category/<slug:slug>/", views.category_detail, name="category_detail"),
    path("product/<slug:slug>/", views.product_detail, name="product_detail"),
    # Cart
    path("cart/", views.cart_detail, name="cart_detail"),
    path("cart/add/<int:product_id>/", views.add_to_cart, name="add_to_cart"),
    path("order-now/<int:product_id>/", views.order_now, name="order_now"),
    path("cart/update/<int:item_id>/", views.update_cart, name="update_cart"),
    path("cart/coupon/", views.apply_coupon, name="apply_coupon"),
    path("cart/coupon/remove/", views.remove_coupon, name="remove_coupon"),
    # Checkout & orders
    path("checkout/", views.checkout, name="checkout"),
    path("place-order/", views.place_order, name="place_order"),
    path("order/<str:order_number>/", views.order_confirmation, name="order_confirmation"),
    path("my-orders/", views.my_orders, name="my_orders"),
    path("order-detail/<str:order_number>/", views.order_detail, name="order_detail"),
    # Reviews
    path("review/add/<int:product_id>/", views.add_review, name="add_review"),
    path("review/delete/<int:review_id>/", views.delete_review, name="delete_review"),
]
