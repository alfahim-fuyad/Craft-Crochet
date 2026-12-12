"""Lightweight functional test — verify cart add + render works end-to-end."""
import os
os.environ["DJANGO_ALLOW_ASYNC_UNSAFE"] = "1"
import django
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "craft_crochet.settings")
django.setup()

from django.test import Client
from django.test.utils import setup_test_environment, teardown_test_environment
from django.test.runner import DiscoverRunner

setup_test_environment()
runner = DiscoverRunner(verbosity=0)
old_config = runner.setup_databases()

try:
    from store.models import Product, Category, Cart, CartItem
    from accounts.models import Profile
    from django.contrib.auth import get_user_model
    User = get_user_model()

    # Create a category + product
    cat = Category.objects.create(name="Flowers", slug="flowers")
    p = Product.objects.create(name="Rose Bouquet", slug="rose-bouquet", category=cat,
                               price=500, stock=10, sku="R1", is_active=True)

    c = Client()
    # Home
    r = c.get("/")
    assert r.status_code == 200, f"Home: {r.status_code}"
    # Shop
    r = c.get("/shop/")
    assert r.status_code == 200, f"Shop: {r.status_code}"
    # Product detail
    r = c.get("/shop/product/rose-bouquet/")
    assert r.status_code == 200, f"Product: {r.status_code}"
    # Add to cart (Django test client handles CSRF)
    r = c.post("/shop/cart/add/1/", {"quantity": 2}, follow=True)
    assert r.status_code == 200, f"Add to cart: {r.status_code}"
    # Check cart
    r = c.get("/shop/cart/")
    assert r.status_code == 200, f"Cart: {r.status_code}"
    assert b"Rose Bouquet" in r.content, "Product name not in cart!"
    assert b'value="2"' in r.content, "Quantity not 2!"
    # Checkout (empty checkout redirect won't trigger since we have items)
    r = c.get("/shop/checkout/")
    assert r.status_code == 200, f"Checkout: {r.status_code}"
    # Place order
    r = c.post("/shop/place-order/", {
        "full_name": "Test User", "email": "test@test.com", "phone": "01700000000",
        "address": "123 Test St", "city": "Dhaka", "district": "Dhaka",
        "payment_method": "cod",
    }, follow=True)
    assert r.status_code == 200, f"Place order: {r.status_code}"
    assert b"Order Confirmed" in r.content, "Order confirmation not shown!"
    # Login page
    r = c.get("/accounts/login/")
    assert r.status_code == 200, f"Login: {r.status_code}"
    # Signup
    r = c.get("/accounts/signup/")
    assert r.status_code == 200, f"Signup: {r.status_code}"
    # Blog
    r = c.get("/blog/")
    assert r.status_code == 200, f"Blog: {r.status_code}"
    # About
    r = c.get("/about/")
    assert r.status_code == 200, f"About: {r.status_code}"
    # Contact
    r = c.get("/contact/")
    assert r.status_code == 200, f"Contact: {r.status_code}"
    # FAQ
    r = c.get("/faq/")
    assert r.status_code == 200, f"FAQ: {r.status_code}"

    # Signup a user
    r = c.post("/accounts/signup/", {
        "username": "testbuyer", "email": "buyer@test.com",
        "first_name": "Test", "last_name": "Buyer",
        "phone": "01711111111",
        "password1": "SecurePass123!", "password2": "SecurePass123!",
    }, follow=True)
    assert r.status_code == 200, f"Signup POST: {r.status_code}"

    print("\n=== ALL TESTS PASSED ===")
    print("Home, Shop, Product detail, Add to cart, Cart view, Checkout,")
    print("Place order, Order confirmation, Login, Signup, Blog, About, Contact, FAQ")
finally:
    runner.teardown_databases(old_config)
    teardown_test_environment()
