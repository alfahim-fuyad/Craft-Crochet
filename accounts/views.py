"""Accounts views: signup, login, Google Sign-In, profile, addresses, wishlist, OTP password reset."""
from django.contrib import messages
from django.contrib.auth import login, logout, update_session_auth_hash, get_user_model
from django.contrib.auth.decorators import login_required
from django.db import models
from django.http import JsonResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from django.utils import timezone
from django.utils.crypto import get_random_string
from django.views.decorators.cache import never_cache

from accounts.forms import (
    SignUpForm, LoginForm, ProfileForm, UserEditForm,
    AddressForm, CustomPasswordChangeForm,
    PasswordResetRequestForm, SetNewPasswordForm, unique_username,
)
from accounts.models import Profile, Address, Wishlist, PasswordResetOTP
from accounts.oauth import (
    GoogleOAuthError, google_configured, google_authorize_url,
    google_exchange_code, google_fetch_userinfo,
)
from accounts.otp import (
    create_otp, send_otp_email, verify_code, masked_email,
    OTP_TTL_SECONDS, RESEND_COOLDOWN_SECONDS, MAX_ATTEMPTS, HOURLY_SEND_LIMIT,
)
from core.i18n_local import set_lang, get_lang
from core.ratelimit import client_ip, hit as rate_hit
from store.models import Product

User = get_user_model()

_REMEMBER_ME_AGE = 60 * 60 * 24 * 14  # "Remember me" keeps the session for 2 weeks


def _safe_next(request):
    """Only follow same-site relative redirect targets (never absolute URLs)."""
    candidate = request.POST.get("next") or request.GET.get("next")
    if candidate and candidate.startswith("/") and not candidate.startswith("//") and "://" not in candidate:
        return candidate
    return "accounts:profile"


def _rl(request, scope, limit, window):
    """True while this client still has budget for `scope` (see core/ratelimit.py)."""
    allowed, _ = rate_hit(f"{scope}:{client_ip(request)}", limit, window)
    return allowed


def _msg(text_en, text_bn):
    """Flash message in the visitor's language (set_lang runs at view start)."""
    return text_bn if get_lang() == "bn" else text_en


def signup(request):
    if request.user.is_authenticated:
        return redirect("accounts:profile")
    if request.method == "POST":
        form = SignUpForm(request.POST)
        if not _rl(request, "signup-ip", 8, 600):
            form.add_error(None, "Too many registration attempts from this device. Please try again later.")
        elif form.is_valid():
            user = form.save()
            phone = form.cleaned_data.get("phone", "")
            Profile.objects.create(user=user, phone=phone)
            login(request, user)
            messages.success(request, "Welcome to Crafts with Emma! Your account is ready.")
            return redirect(_safe_next(request))
    else:
        form = SignUpForm()
    return render(request, "accounts/signup.html", {"form": form})


def login_view(request):
    if request.user.is_authenticated:
        return redirect("accounts:profile")
    if request.method == "POST":
        if not _rl(request, "login-ip", 15, 300):
            form = LoginForm(request, data=request.POST)
            form.add_error(None, "Too many sign-in attempts from this device. Please wait a few minutes.")
        else:
            form = LoginForm(request, data=request.POST)
            if form.is_valid():
                user = form.get_user()
                login(request, user)
                # Remember me → 2-week cookie; otherwise the session ends with the browser.
                request.session.set_expiry(_REMEMBER_ME_AGE if request.POST.get("remember") else 0)
                messages.success(request, "Welcome back! You're now signed in.")
                return redirect(_safe_next(request))
    else:
        form = LoginForm()
    return render(request, "accounts/login.html", {"form": form})


def logout_view(request):
    logout(request)
    messages.success(request, "You have been signed out.")
    return redirect("core:home")


# ---------- Google Sign-In (OAuth 2.0) ----------

@never_cache
def google_login(request):
    if not google_configured():
        messages.error(request, "Google sign-in isn't configured yet. Please use email and password.")
        return redirect("accounts:login")
    if not _rl(request, "google-ip", 10, 300):
        messages.error(request, "Too many attempts. Please wait a few minutes.")
        return redirect("accounts:login")
    state = get_random_string(32)
    request.session["google_oauth_state"] = state
    redirect_uri = request.build_absolute_uri(reverse("accounts:google_callback"))
    return redirect(google_authorize_url(redirect_uri, state))


@never_cache
def google_callback(request):
    if not google_configured():
        messages.error(request, "Google sign-in isn't configured yet. Please use email and password.")
        return redirect("accounts:login")
    if request.GET.get("error"):
        messages.error(request, "Google sign-in was cancelled. Please try again.")
        return redirect("accounts:login")
    # One-time anti-CSRF state, stored in the session at /google/.
    state = request.session.pop("google_oauth_state", None)
    if not state or request.GET.get("state") != state:
        messages.error(request, "Google sign-in could not be verified. Please try again.")
        return redirect("accounts:login")
    code = request.GET.get("code")
    if not code:
        messages.error(request, "Google sign-in failed. Please try again.")
        return redirect("accounts:login")
    try:
        token = google_exchange_code(
            code, request.build_absolute_uri(reverse("accounts:google_callback")))
        info = google_fetch_userinfo(token)
    except GoogleOAuthError as exc:
        messages.error(request, exc.ui_message)
        return redirect("accounts:login")

    email = info["email"].strip().lower()
    if not info.get("email_verified", False):
        messages.error(request, "Your Google account email isn't verified yet. Verify it at Google first.")
        return redirect("accounts:login")

    # One account per email: sign into the existing user, never create a duplicate.
    user = User.objects.filter(email__iexact=email).first()
    if user is None:
        user = User.objects.create_user(
            username=unique_username(email),
            email=email,
            first_name=(info.get("given_name") or "")[:60],
            last_name=(info.get("family_name") or "")[:60],
        )
        user.set_unusable_password()  # password set later via "Forgot password"
        user.save()
        Profile.objects.get_or_create(user=user)
        messages.success(request, "Signed in with Google. Your account is ready.")
    else:
        messages.success(request, "Signed in with Google. Welcome back!")
    login(request, user)
    return redirect(_safe_next(request))


@login_required
def profile(request):
    """User dashboard: profile + quick links."""
    profile, _ = Profile.objects.get_or_create(user=request.user)
    orders = request.user.orders.order_by("-created_at")[:5]
    wishlist_count = request.user.wishlist.count()
    return render(request, "accounts/profile.html", {
        "profile": profile,
        "orders": orders,
        "wishlist_count": wishlist_count,
    })


@login_required
def edit_profile(request):
    """Edit profile + user fields together."""
    profile, _ = Profile.objects.get_or_create(user=request.user)
    if request.method == "POST":
        pform = ProfileForm(request.POST, request.FILES, instance=profile)
        uform = UserEditForm(request.POST)
        uform.fields["first_name"].initial = request.user.first_name
        uform.fields["last_name"].initial = request.user.last_name
        uform.fields["email"].initial = request.user.email
        uform = UserEditForm(request.POST)
        if pform.is_valid() and uform.is_valid():
            user = request.user
            user.first_name = uform.cleaned_data["first_name"]
            user.last_name = uform.cleaned_data["last_name"]
            new_email = uform.cleaned_data["email"].strip().lower()
            if new_email != user.email and User.objects.filter(email__iexact=new_email).exists():
                uform.add_error("email", "Email already in use.")
            else:
                user.email = new_email
                user.save()
                pform.save()
                messages.success(request, "Profile updated successfully.")
                return redirect("accounts:profile")
    else:
        pform = ProfileForm(instance=profile)
        uform = UserEditForm(initial={
            "first_name": request.user.first_name,
            "last_name": request.user.last_name,
            "email": request.user.email,
        })
    return render(request, "accounts/edit_profile.html", {"pform": pform, "uform": uform})


@login_required
def change_password(request):
    if request.method == "POST":
        form = CustomPasswordChangeForm(request.user, request.POST)
        if form.is_valid():
            user = form.save()
            update_session_auth_hash(request, user)
            messages.success(request, "Your password has been changed.")
            return redirect("accounts:profile")
    else:
        form = CustomPasswordChangeForm(request.user)
    return render(request, "accounts/change_password.html", {"form": form})


# ---------- Addresses ----------

@login_required
def address_list(request):
    addresses = request.user.addresses.all()
    return render(request, "accounts/address_list.html", {"addresses": addresses})


@login_required
def add_address(request):
    if request.method == "POST":
        form = AddressForm(request.POST)
        if form.is_valid():
            addr = form.save(commit=False)
            addr.user = request.user
            addr.save()
            if addr.is_default:
                request.user.addresses.exclude(pk=addr.pk).update(is_default=False)
            messages.success(request, "Address added.")
            return redirect("accounts:address_list")
    else:
        form = AddressForm()
    return render(request, "accounts/address_form.html", {"form": form, "title": "Add Address"})


@login_required
def edit_address(request, pk):
    addr = get_object_or_404(Address, pk=pk, user=request.user)
    if request.method == "POST":
        form = AddressForm(request.POST, instance=addr)
        if form.is_valid():
            addr = form.save()
            if addr.is_default:
                request.user.addresses.exclude(pk=addr.pk).update(is_default=False)
            messages.success(request, "Address updated.")
            return redirect("accounts:address_list")
    else:
        form = AddressForm(instance=addr)
    return render(request, "accounts/address_form.html", {"form": form, "title": "Edit Address"})


@login_required
def delete_address(request, pk):
    addr = get_object_or_404(Address, pk=pk, user=request.user)
    if request.method == "POST":
        addr.delete()
        messages.success(request, "Address deleted.")
        return redirect("accounts:address_list")
    return render(request, "accounts/delete_address.html", {"address": addr})


# ---------- Wishlist ----------

@login_required
def wishlist(request):
    items = request.user.wishlist.select_related("product", "product__category")
    return render(request, "accounts/wishlist.html", {
        "items": items,
        "wishlist_ids": list(request.user.wishlist.values_list("product_id", flat=True)),
    })


@login_required
def add_to_wishlist(request, product_id):
    product = get_object_or_404(Product, pk=product_id, is_active=True)
    _, created = Wishlist.objects.get_or_create(user=request.user, product=product)
    message = f"{product.name} added to wishlist." if created else "Already in your wishlist."
    if created:
        messages.success(request, message)
    else:
        messages.info(request, message)
    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        return JsonResponse({
            "ok": True,
            "added": True,
            "count": request.user.wishlist.count(),
            "message": message,
        })
    return redirect(request.META.get("HTTP_REFERER", "store:product_list"))


@login_required
def remove_from_wishlist(request, product_id):
    item = get_object_or_404(Wishlist, user=request.user, product_id=product_id)
    item.delete()
    messages.success(request, "Removed from wishlist.")
    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        return JsonResponse({
            "ok": True,
            "added": False,
            "count": request.user.wishlist.count(),
            "message": "Removed from wishlist.",
        })
    return redirect("accounts:wishlist")


# ---------- Forgot password — email OTP ----------
# Flow: email → 6-digit code (5-minute lifetime, hashed at rest) →
# verify (max 5 wrong attempts, resend after 60 s) → new password → login.

def _set_lang_from_session(request):
    set_lang(request.session.get("lang", "en"))


@never_cache
def forgot_password(request):
    """Step 1 — ask for the registered email and send a 6-digit OTP."""
    _set_lang_from_session(request)
    form = PasswordResetRequestForm(request.POST or None)
    if request.method == "POST":
        if not _rl(request, "forgot-ip", 8, 3600):
            form.add_error(None, "Too many requests from this device. Please try again later.")
        elif form.is_valid():
            email = form.cleaned_data["email"].strip().lower()
            user = User.objects.filter(email__iexact=email, is_active=True).first()
            if user is None:
                form.add_error("email", "No account found with this email address.")
            elif not _rl(request, f"forgot-email:{email}", HOURLY_SEND_LIMIT, 3600):
                form.add_error(None, "Too many codes were requested for this email. Please try again later.")
            else:
                try:
                    record, code = create_otp(email)
                    send_otp_email(email, code)
                except Exception:
                    form.add_error(None, "We couldn't send the email right now. Please try again later.")
                else:
                    request.session["pw_reset"] = {"otp_id": record.pk}
                    return redirect("accounts:otp_verify")
    return render(request, "accounts/forgot_password.html", {"form": form})


def _pending_otp(request):
    """The session-bound OTP row for the current reset attempt (or None)."""
    data = request.session.get("pw_reset") or {}
    if not data.get("otp_id"):
        return None
    return PasswordResetOTP.objects.filter(pk=data["otp_id"]).first()


def _verify_page(request, record, error=None):
    """Render the code-entry page with live cooldown/expiry state."""
    now_ = timezone.now()
    expired = record is None or record.expires_at <= now_ or record.is_used
    cooldown_left = 0
    if not expired:
        elapsed = (now_ - record.created_at).total_seconds()
        cooldown_left = max(0, RESEND_COOLDOWN_SECONDS - int(elapsed))
    return render(request, "accounts/otp_verify.html", {
        "email_masked": masked_email(record.email) if record else "",
        "cooldown_left": cooldown_left,
        "expired": expired,
        "ttl_seconds": OTP_TTL_SECONDS,
        "max_attempts": MAX_ATTEMPTS,
        "error": error,
    })


@never_cache
def otp_verify(request):
    """Step 2 — enter the 6-digit code (or resend it)."""
    _set_lang_from_session(request)
    record = _pending_otp(request)
    if record is None:
        return redirect("accounts:forgot_password")

    if request.method == "POST":
        if not _rl(request, "otp-ip", 30, 300):
            return _verify_page(
                request, record,
                _msg("Too many attempts. Please wait a few minutes.",
                     "অনেকবার চেষ্টা হয়েছে। কয়েক মিনিট অপেক্ষা করুন।"))

        if request.POST.get("action") == "resend":
            return _resend_otp(request, record)

        # ---- verify the code ----
        code = request.POST.get("code", "").strip()
        if not code.isdigit() or len(code) != 6:
            return _verify_page(
                request, record,
                _msg("Enter the 6-digit code from your email.",
                     "ইমেইলে পাওয়া ৬ সংখ্যার কোডটি লিখুন।"))
        if record.is_used:
            return _verify_page(
                request, record,
                _msg("Too many incorrect attempts. Please request a new code.",
                     "অনেকবার ভুল কোড দেওয়া হয়েছে। নতুন কোড নিন।"))
        if record.expires_at <= timezone.now():
            return _verify_page(
                request, record,
                _msg("This code has expired. Please request a new one.",
                     "কোডের মেয়াদ শেষ হয়ে গেছে। নতুন কোড নিন।"))

        if verify_code(record, code):
            # Correct code — burn it and authorise the set-password step.
            PasswordResetOTP.objects.filter(pk=record.pk).update(is_used=True)
            request.session["pw_reset_verified"] = {"otp_id": record.pk}
            messages.success(request, _msg(
                "Code verified. Please set a new password.",
                "কোড যাচাই হয়েছে। এখন নতুন পাসওয়ার্ড দিন।"))
            return redirect("accounts:otp_set_password")

        # Wrong code — count the attempt atomically, lock after MAX_ATTEMPTS.
        PasswordResetOTP.objects.filter(pk=record.pk, is_used=False).update(
            attempts=models.F("attempts") + 1)
        record.refresh_from_db(fields=["attempts"])
        if record.attempts >= MAX_ATTEMPTS:
            PasswordResetOTP.objects.filter(pk=record.pk).update(is_used=True)
            return _verify_page(
                request, record,
                _msg("Too many incorrect attempts. Please request a new code.",
                     "অনেকবার ভুল কোড দেওয়া হয়েছে। নতুন কোড নিন।"))
        left = MAX_ATTEMPTS - record.attempts
        return _verify_page(request, record, _msg(
            f"Incorrect code. {left} {'attempt' if left == 1 else 'attempts'} remaining.",
            f"ভুল কোড। আর {left} বার চেষ্টা করা যাবে।"))

    return _verify_page(request, record)


def _resend_otp(request, record):
    """Issue a fresh code for the same email after the 60-second cooldown."""
    elapsed = (timezone.now() - record.created_at).total_seconds()
    if elapsed < RESEND_COOLDOWN_SECONDS:
        wait = int(RESEND_COOLDOWN_SECONDS - elapsed) + 1
        return _verify_page(request, record, _msg(
            f"Please wait {wait} seconds before requesting a new code.",
            f"নতুন কোড নিতে {wait} সেকেন্ড অপেক্ষা করুন।"))
    if not _rl(request, f"forgot-email:{record.email}", HOURLY_SEND_LIMIT, 3600):
        return _verify_page(request, record, _msg(
            "Too many codes were requested for this email. Please try again later.",
            "এই ইমেইলের জন্য অনেকবার কোড নেওয়া হয়েছে। পরে আবার চেষ্টা করুন।"))
    try:
        new_record, code = create_otp(record.email)
        send_otp_email(record.email, code)
    except Exception:
        return _verify_page(request, record, _msg(
            "We couldn't send the email right now. Please try again later.",
            "এখন ইমেইল পাঠানো যায়নি। পরে আবার চেষ্টা করুন।"))
    request.session["pw_reset"] = {"otp_id": new_record.pk}
    messages.success(request, _msg(
        "A new code has been sent to your email.",
        "নতুন কোড আপনার ইমেইলে পাঠানো হয়েছে।"))
    return redirect("accounts:otp_verify")


@never_cache
def otp_set_password(request):
    """Step 3 — New Password + Confirm Password, then back to Sign In."""
    _set_lang_from_session(request)
    data = request.session.get("pw_reset_verified") or {}
    record = (PasswordResetOTP.objects.filter(pk=data.get("otp_id"), is_used=True).first()
              if data.get("otp_id") else None)
    if record is None:
        return redirect("accounts:forgot_password")

    users = list(User.objects.filter(email__iexact=record.email, is_active=True))
    if not users:
        request.session.pop("pw_reset", None)
        request.session.pop("pw_reset_verified", None)
        return redirect("accounts:forgot_password")

    if request.method == "POST":
        form = SetNewPasswordForm(users[0], request.POST)
        if form.is_valid():
            if not _rl(request, "setpw-ip", 10, 300):
                form.add_error(None, "Too many attempts. Please wait a few minutes.")
            else:
                form.save()  # validates strength + hashes the password properly
                raw_password = form.cleaned_data["new_password1"]
                for extra in users[1:]:
                    extra.set_password(raw_password)
                    extra.save(update_fields=["password"])
                request.session.pop("pw_reset", None)
                request.session.pop("pw_reset_verified", None)
                if request.user.is_authenticated and request.user in users:
                    update_session_auth_hash(request, request.user)
                messages.success(request, _msg(
                    "Your password has been reset. Please sign in with your new password.",
                    "পাসওয়ার্ড রিসেট হয়েছে। নতুন পাসওয়ার্ড দিয়ে সাইন ইন করুন।"))
                return redirect("accounts:login")
    else:
        form = SetNewPasswordForm(users[0])
    return render(request, "accounts/reset_password.html", {"form": form})
