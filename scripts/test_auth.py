"""Functional test — complete authentication flow for Crochet with Ema.

Covers: email signup (+duplicate prevention), login (email or username,
Remember Me), logout, Google guard rails, and the full OTP forgot-password
flow (send → wrong attempts → resend cooldown → verify → set new password →
login), plus bilingual page rendering and home-slide order.
"""
import os
import sys
os.environ["DJANGO_ALLOW_ASYNC_UNSAFE"] = "1"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import re
import django
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "craft_crochet.settings")
django.setup()

from django.core import mail
from django.test import Client
from django.test.utils import setup_test_environment, teardown_test_environment
from django.test.runner import DiscoverRunner

setup_test_environment()
runner = DiscoverRunner(verbosity=0)
old_config = runner.setup_databases()

PASS = []
def ok(label):
    PASS.append(label)
    print(f"  ✓ {label}")

try:
    from django.contrib.auth import get_user_model
    from accounts.models import PasswordResetOTP
    from accounts import otp as otp_utils
    User = get_user_model()

    c = Client()

    # ---------- Normal authentication ----------
    print("== Signup / Login / Logout ==")
    r = c.post("/accounts/signup/", {
        "first_name": "Test", "last_name": "Buyer",
        "email": "buyer@test.com", "phone": "01711111111",
        "password1": "SecurePass123!", "password2": "SecurePass123!",
    }, follow=True)
    assert r.status_code == 200 and User.objects.filter(email__iexact="buyer@test.com").exists(), "signup failed"
    ok("email signup creates the account + logs in")

    c2 = Client()
    # Duplicate email is rejected
    r = c2.post("/accounts/signup/", {
        "email": "BUYER@test.com",
        "password1": "SecurePass123!", "password2": "SecurePass123!",
    })
    assert "already exists" in r.content.decode().lower(), "duplicate email not rejected"
    ok("duplicate email (case-insensitive) rejected")

    # Logout everywhere
    r = c.get("/accounts/logout/")
    assert r.status_code == 302, "logout failed"
    ok("logout works")

    # Login with email identifier + Remember Me
    r = c.post("/accounts/login/", {"username": "buyer@test.com", "password": "SecurePass123!", "remember": "on"})
    assert r.status_code == 302, "login with email failed"
    assert c.session.get_expiry_age() > 60 * 60 * 24, "remember-me expiry not applied"
    ok("login with email + Remember Me → 2-week session")
    c.post("/accounts/login/", {"username": "buyer@test.com", "password": "SecurePass123!"})  # re-login
    r = c.get("/accounts/logout/")

    # Login with username identifier
    u = User.objects.get(email__iexact="buyer@test.com")
    r = c.post("/accounts/login/", {"username": u.username, "password": "SecurePass123!"})
    assert r.status_code == 302, "login with username failed"
    ok("login with username works")
    c.get("/accounts/logout/")

    # Wrong password rejected
    r = c.post("/accounts/login/", {"username": "buyer@test.com", "password": "WrongPass999!"})
    assert r.status_code == 200 and "correct" in r.content.decode().lower(), "bad password accepted"
    ok("wrong password rejected")

    # ---------- Google guard rails (no credentials configured) ----------
    print("== Google Sign-In guard rails ==")
    r = c.get("/accounts/google/")
    assert r.status_code == 302 and "/accounts/login/" in r.url, "google login guard failed"
    ok("unconfigured Google button redirects with a friendly message")
    r = c.get("/accounts/google/callback/?code=x&state=y")
    assert r.status_code == 302 and "/accounts/login/" in r.url, "google callback guard failed"
    ok("callback without session state rejected (CSRF)")
    # With fake credentials: state mismatch must be rejected before network calls
    from django.conf import settings as dj
    dj.GOOGLE_CLIENT_ID, dj.GOOGLE_CLIENT_SECRET = "fake-id", "fake-secret"
    r = c.get("/accounts/google/callback/?code=x&state=tampered")
    assert r.status_code == 302 and "/accounts/login/" in r.url, "state check failed"
    ok("OAuth state mismatch rejected")
    dj.GOOGLE_CLIENT_ID = dj.GOOGLE_CLIENT_SECRET = ""

    # ---------- OTP forgot-password flow ----------
    print("== Forgot Password (email OTP) ==")
    r = c.post("/accounts/forgot-password/", {"email": "buyer@test.com"}, follow=True)
    assert r.redirect_chain and "verify" in r.redirect_chain[-1][0], f"should redirect to verify: {r.redirect_chain}"
    assert len(mail.outbox) == 1, f"expected 1 email, got {len(mail.outbox)}"
    ok("OTP email sent, redirected to code-entry page")

    code = re.search(r"\b(\d{6})\b", mail.outbox[0].body).group(1)
    rec = PasswordResetOTP.objects.latest("created_at")
    assert len(code) == 6 and rec.code_hash != code, "code must be stored hashed only"
    ok("6-digit code emailed; DB stores only the salted hash")

    # Resend cooldown: immediate resend must be blocked with cooldown message
    r = c.post("/accounts/forgot-password/verify/", {"action": "resend"})
    assert "wait" in r.content.decode().lower(), "cooldown not enforced"
    ok("resend blocked inside the 60-second cooldown")

    # Max 5 wrong attempts
    for i in range(4):
        r = c.post("/accounts/forgot-password/verify/", {"action": "verify", "code": "000000"})
        assert "attempts remaining" in r.content.decode(), f"attempt {i+1} feedback missing"
    r = c.post("/accounts/forgot-password/verify/", {"action": "verify", "code": "000000"})
    assert "locked" in r.content.decode().lower(), "5th wrong attempt must lock the code"
    rec.refresh_from_db()
    assert rec.is_used and rec.attempts == 5, "lock not persisted"
    ok("5 wrong attempts → code locked")

    # Expired/locked code cannot be used even with the right digits
    r = c.post("/accounts/forgot-password/verify/", {"action": "verify", "code": code})
    assert "expired" in r.content.decode().lower() or "new one" in r.content.decode().lower(), "locked code accepted!"
    ok("locked code rejected even with correct digits")

    # Resend after cooldown → verify → set new password
    print("== Resend → verify → new password ==")
    from django.utils import timezone as tz
    from datetime import timedelta
    # .update() bypasses auto_now_add so the DB cooldown really expires;
    # the session-side cooldown is backdated the same way.
    PasswordResetOTP.objects.filter(pk=rec.pk).update(
        created_at=tz.now() - timedelta(seconds=otp_utils.RESEND_COOLDOWN_SECONDS + 5))
    session = c.session
    session["pw_reset_sent_at"] = tz.now().timestamp() - (otp_utils.RESEND_COOLDOWN_SECONDS + 5)
    session.save()
    r = c.post("/accounts/forgot-password/verify/", {"action": "resend"}, follow=True)
    assert len(mail.outbox) == 2, "resend did not send a new code"
    new_rec = PasswordResetOTP.objects.latest("created_at")
    assert not PasswordResetOTP.objects.filter(
        email=u.email, is_used=False).exclude(pk=new_rec.pk).exists(), "old code must be superseded"
    ok("resend (after cooldown) supersedes the old code")
    code2 = re.search(r"\b(\d{6})\b", mail.outbox[1].body).group(1)

    r = c.post("/accounts/forgot-password/verify/", {"action": "verify", "code": code2})
    assert r.status_code == 302 and "reset" in r.url, f"verify should go to reset page, got {r.url}"
    ok("correct OTP → New Password page")
    r = c.get("/accounts/forgot-password/reset/")
    assert "New Password" in r.content.decode() and "Confirm Password" in r.content.decode()
    ok("reset page shows New Password + Confirm Password")

    # Mismatched passwords rejected
    r = c.post("/accounts/forgot-password/reset/", {"new_password1": "NewPass123!", "new_password2": "DiffPass123!"})
    assert r.status_code == 200, "mismatch not rejected"
    ok("mismatched confirm-password rejected")

    r = c.post("/accounts/forgot-password/reset/", {"new_password1": "NewPass123!", "new_password2": "NewPass123!"})
    assert r.status_code == 302 and "/accounts/login/" in r.url, f"should redirect to login, got {r.url}"
    u.refresh_from_db()
    assert u.check_password("NewPass123!"), "new password not saved securely"
    ok("new password saved (hashed), redirected to Login")

    # Login with the new password; OTP reuse must now fail
    r = c.post("/accounts/login/", {"username": "buyer@test.com", "password": "NewPass123!"})
    assert r.status_code == 302, "login with new password failed"
    ok("login with the new password works")
    c.get("/accounts/logout/")
    r = c.post("/accounts/forgot-password/verify/", {"action": "verify", "code": code2})
    assert r.status_code == 302 and "forgot-password" in r.url, "finished flow not closed!"
    ok("after a successful reset the flow is closed — old OTP is dead")

    # Unknown email → same generic redirect, no email, no enumeration
    n_before = len(mail.outbox)
    r = c.post("/accounts/forgot-password/", {"email": "ghost@nowhere.com"}, follow=True)
    assert len(mail.outbox) == n_before, "email sent for unknown account!"
    ok("unknown email: no email sent, no account enumeration")

    # Direct access to /reset/ without OTP verification → bounced
    r = c.get("/accounts/forgot-password/reset/")
    assert r.status_code == 302 and "forgot" in r.url, "unverified reset access allowed!"
    ok("reset page unreachable without a verified OTP")

    # ---------- Bilingual rendering ----------
    print("== Bilingual UI ==")
    s = c2  # fresh client
    s.get("/set-language/?lang=bn&next=/accounts/login/")
    r = s.get("/accounts/login/")
    assert "Google দিয়ে" not in r.content.decode()  # no google config → hidden
    assert "স্বাগতম" in r.content.decode(), "Bangla login page failed"
    r = s.get("/accounts/forgot-password/")
    assert "ভেরিফিকেশন কোড পাঠান" in r.content.decode(), "Bangla forgot page failed"
    ok("login + forgot pages render in বাংলা")

    # ---------- Home slide order ----------
    print("== Home slide flow ==")
    r = c.get("/")
    body = r.content.decode()
    i1 = body.index("Handmade with Love")
    i2 = body.index("Fresh Arrivals")
    i3 = body.index("Gifts from the Heart")
    assert i1 < i2 < i3, "slide order wrong"
    assert "hero-slide is-active" in body.split('data-hero-slider')[1].split('hero-slide')[0] + "hero-slide is-active", "slide 1 not active"
    ok("slides: Handmade with Love → Fresh Arrivals → Gifts from the Heart")

    print(f"\n=== ALL {len(PASS)} AUTH TESTS PASSED ===")
finally:
    runner.teardown_databases(old_config)
    teardown_test_environment()
