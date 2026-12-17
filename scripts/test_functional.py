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
    assert c.session.get("_auth_user_id"), "Signup did not log the user in!"

    # ======================= AUTHENTICATION TESTS =======================
    from datetime import timedelta

    from django.contrib.auth import get_user_model as _gum
    from django.core import mail
    from django.utils import timezone

    from accounts.models import PasswordResetOTP

    AuthUser = _gum()
    buyer = AuthUser.objects.get(email="buyer@test.com")
    assert buyer.check_password("SecurePass123!"), "Signup password not stored correctly!"
    assert buyer.username.startswith("buyer"), f"Username not derived from email: {buyer.username}"

    # --- duplicate email is rejected (no duplicate accounts) ---
    c2 = Client()
    r = c2.post("/accounts/signup/", {
        "email": "BUYER@test.com", "first_name": "Dup", "last_name": "User",
        "password1": "AnotherPass123!", "password2": "AnotherPass123!",
    })
    assert r.status_code == 200 and "already exists" in r.content.decode(), "Duplicate email accepted!"
    assert AuthUser.objects.filter(email__iexact="buyer@test.com").count() == 1, "Duplicate account created!"

    # --- logout ---
    r = c.get("/accounts/logout/", follow=True)
    assert r.status_code == 200, f"Logout: {r.status_code}"
    assert not c.session.get("_auth_user_id"), "Still logged in after logout!"

    # --- login with Remember Me → 2-week session cookie ---
    r = c.post("/accounts/login/", {
        "username": "buyer@test.com", "password": "SecurePass123!", "remember": "on",
    }, follow=True)
    assert r.status_code == 200, f"Login POST: {r.status_code}"
    assert int(c.cookies["sessionid"]["max-age"] or 0) == 14 * 24 * 3600, "Remember-me cookie age wrong!"
    c.get("/accounts/logout/")

    # --- wrong password is rejected (client is logged out here) ---
    r = c.post("/accounts/login/", {"username": "buyer@test.com", "password": "wrong-pass"}, follow=True)
    assert "correct" in r.content.decode().lower() and not c.session.get("_auth_user_id"), \
        "Wrong password accepted!"

    # --- login WITHOUT remember me (browser-session cookie, no Max-Age) ---
    r = c.post("/accounts/login/", {"username": "buyer@test.com", "password": "SecurePass123!"}, follow=True)
    assert r.status_code == 200 and c.session.get("_auth_user_id"), "Login without remember failed!"
    assert not c.cookies["sessionid"]["max-age"], "Session cookie unexpectedly persistent!"
    c.get("/accounts/logout/")

    # --- Google Sign-In: not configured → graceful message, no crash ---
    r = c.get("/accounts/google/", follow=True)
    assert r.status_code == 200 and "configured yet" in r.content.decode(), "Google login unconfigured path broken!"

    # ==================== FORGOT PASSWORD — EMAIL OTP ====================
    # 1) unknown email → clear error, no OTP created
    r = c.post("/accounts/forgot-password/", {"email": "ghost@test.com"})
    assert "No account found" in r.content.decode(), "Unknown email not reported!"
    assert PasswordResetOTP.objects.count() == 0, "OTP created for unknown email!"

    # 2) registered email → OTP created + email sent; code is NOT in the DB
    r = c.post("/accounts/forgot-password/", {"email": "buyer@test.com"}, follow=True)
    assert r.status_code == 200 and "verification code" in r.content.decode().lower(), "OTP verify page not shown!"
    assert len(mail.outbox) == 1, f"Expected 1 email, got {len(mail.outbox)}"
    otp_row = PasswordResetOTP.objects.order_by("-created_at").first()
    assert otp_row.email == "buyer@test.com" and len(otp_row.code_hash) == 64, "OTP row malformed!"
    assert str(otp_row.salt) not in otp_row.code_hash, "Salt not mixed into hash!"

    body = mail.outbox[0].body
    import re as _re
    m = _re.search(r">\s*(\d{6})\s*<", body)
    assert m, "6-digit code not found in OTP email!"
    code = m.group(1)

    # 3) resend blocked inside the 60-second cooldown
    r = c.post("/accounts/forgot-password/verify/", {"action": "resend"})
    assert "Please wait" in r.content.decode() or "অপেক্ষা" in r.content.decode(), "Resend cooldown not enforced!"
    assert len(mail.outbox) == 1, "Cooldown resend still sent an email!"

    # 4) wrong code ×4 → attempts counted, not locked yet
    for i in range(4):
        r = c.post("/accounts/forgot-password/verify/", {"code": "000000"})
        assert "Incorrect code" in r.content.decode(), f"Wrong code feedback missing on try {i+1}!"
    otp_row.refresh_from_db()
    assert otp_row.attempts == 4, f"Attempt counter wrong: {otp_row.attempts}"

    # 5) 5th wrong code → locked; correct code no longer accepted
    r = c.post("/accounts/forgot-password/verify/", {"code": "000000"})
    assert "Too many incorrect attempts" in r.content.decode(), "5-attempt lockout missing!"
    r = c.post("/accounts/forgot-password/verify/", {"code": code})
    assert "Too many incorrect attempts" in r.content.decode(), "Locked OTP still verified!"

    # 6) expired code → rejected
    r = c.post("/accounts/forgot-password/", {"email": "buyer@test.com"}, follow=True)
    assert len(mail.outbox) == 2, "Second request did not send a new code!"
    m = _re.search(r">\s*(\d{6})\s*<", mail.outbox[1].body)
    code2 = m.group(1)
    PasswordResetOTP.objects.order_by("-created_at").update(
        expires_at=timezone.now() - timedelta(seconds=1))
    r = c.post("/accounts/forgot-password/verify/", {"code": code2})
    assert "expired" in r.content.decode(), "Expired code accepted!"

    # 7) resend after the 60-second cooldown works and supersedes the old code
    PasswordResetOTP.objects.order_by("-created_at").update(
        created_at=timezone.now() - timedelta(seconds=61))
    r = c.post("/accounts/forgot-password/verify/", {"action": "resend"}, follow=True)
    assert r.status_code == 200 and "new code has been sent" in r.content.decode().lower(), \
        "Resend after cooldown failed!"
    assert len(mail.outbox) == 3, "Resend did not send a new email!"
    m = _re.search(r">\s*(\d{6})\s*<", mail.outbox[2].body)
    code3 = m.group(1)
    assert PasswordResetOTP.objects.filter(email="buyer@test.com", is_used=False).count() == 1, \
        "Old codes not superseded!"
    assert not PasswordResetOTP.objects.filter(code_hash=otp_row.code_hash, is_used=False).exists(), \
        "First code still active!"

    # 8) correct code → redirected to New Password page (session-bound)
    r = c.post("/accounts/forgot-password/verify/", {"code": code3}, follow=True)
    assert r.status_code == 200 and "new password" in r.content.decode().lower(), "Set-password page not shown!"

    # 9) set-password page is session-guarded — no verified flag → bounced back
    c3 = Client()
    r = c3.get("/accounts/forgot-password/set-password/", follow=True)
    assert r.status_code == 200 and "forgot" in r.content.decode().lower(), "Set-password page not guarded!"

    # 10) New Password + Confirm Password → saved, redirected to login
    r = c.post("/accounts/forgot-password/set-password/", {
        "new_password1": "BrandNew456!", "new_password2": "BrandNew456!",
    }, follow=True)
    assert r.status_code == 200 and "/accounts/login/" in r.request["PATH_INFO"], \
        "Not redirected to login after reset!"
    buyer.refresh_from_db()
    assert buyer.check_password("BrandNew456!"), "New password not saved!"
    assert not buyer.check_password("SecurePass123!"), "Old password still works!"

    # 11) login with the new password
    r = c.post("/accounts/login/", {"username": "buyer@test.com", "password": "BrandNew456!"}, follow=True)
    assert c.session.get("_auth_user_id"), "Login with new password failed!"

    # 12) OTP is single-use — reusing the verified code cannot restart the flow
    assert PasswordResetOTP.objects.filter(email="buyer@test.com", is_used=False).count() == 0, \
        "Used code not burned!"

    # 13) rate limiter — fixed-window counter blocks after the limit
    from core.ratelimit import hit as rl_hit
    for _ in range(5):
        allowed, _r = rl_hit("test-burst", 5, 300)
        assert allowed, "Rate limiter blocked within the limit!"
    blocked, retry_after = rl_hit("test-burst", 5, 300)
    assert not blocked and retry_after > 0, "Rate limiter did not block over the limit!"

    # 14) bilingual UI — Bangla switch renders the OTP page in বাংলা
    c4 = Client()
    c4.get("/set-language/?lang=bn", follow=True)
    r = c4.post("/accounts/forgot-password/", {"email": "buyer@test.com"}, follow=True)
    assert len(mail.outbox) == 4, "bn-mode OTP request did not send!"
    assert "ভেরিফিকেশন কোড" in r.content.decode(), "Bangla OTP page not rendered!"
    m = _re.search(r">\s*(\d{6})\s*<", mail.outbox[3].body)
    code4 = m.group(1)
    r = c4.post("/accounts/forgot-password/verify/", {"code": code4}, follow=True)
    assert "নতুন পাসওয়ার্ড" in r.content.decode(), "Bangla set-password page not rendered!"

    print("\n=== ALL TESTS PASSED ===")
    print("Home, Shop, Product detail, Add to cart, Cart view, Checkout,")
    print("Place order, Order confirmation, Blog, About, Contact, FAQ")
    print("AUTH: signup, duplicate-email guard, logout, login (remember me + plain),")
    print("Google unconfigured path, forgot-password OTP (send, 60s resend cooldown,")
    print("5-attempt lockout, expiry, resend, verify, set-password, login, single-use),")
    print("rate limiter, bilingual bn UI")
finally:
    runner.teardown_databases(old_config)
    teardown_test_environment()
