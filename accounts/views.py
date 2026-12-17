"""Accounts views: signup, login, Google Sign-In, profile, addresses, wishlist, password reset (email OTP)."""
from django.contrib import messages
from django.contrib.auth import login, logout, update_session_auth_hash, get_user_model
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from django.utils import timezone
from django.utils.crypto import get_random_string
from django.views.decorators.cache import never_cache

from accounts import otp as otp_utils
from accounts.forms import (
    SignUpForm, LoginForm, ProfileForm, UserEditForm,
    AddressForm, CustomPasswordChangeForm,
    PasswordResetRequestForm, SetNewPasswordForm, unique_username,
)
from accounts.models import PasswordResetOTP, Profile, Address, Wishlist
from accounts.oauth import (
    GoogleOAuthError, google_configured, google_authorize_url,
    google_exchange_code, google_fetch_userinfo,
)
from core.i18n_local import set_lang
from core.ratelimit import client_ip, hit
from store.models import Product

User = get_user_model()

_REMEMBER_ME_AGE = 60 * 60 * 24 * 14  # "Remember me" keeps the session for 2 weeks


def _safe_next(request):
    """Only follow same-site relative redirect targets (never absolute URLs)."""
    candidate = request.POST.get("next") or request.GET.get("next")
    if candidate and candidate.startswith("/") and not candidate.startswith("//") and "://" not in candidate:
        return candidate
    return "accounts:profile"


def signup(request):
    if request.user.is_authenticated:
        return redirect("accounts:profile")
    if request.method == "POST":
        form = SignUpForm(request.POST)
        if form.is_valid():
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
        # Brute-force guard — per-IP fixed window (see core/ratelimit.py)
        allowed, _retry = hit("login:" + client_ip(request), limit=20, window=900)
        if not allowed:
            form = LoginForm()
            form.add_error(None, "Too many sign-in attempts. Please try again in a few minutes.")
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


# ---------- Password reset — email OTP (hashed 6-digit code, 5-minute TTL) ----------

# Session keys for the reset flow: the email being verified, the flag marking
# "this browser proved it controls the email" and when the last code was sent
# (resend cooldown also covers emails that belong to no account).
_RESET_EMAIL_KEY = "pw_reset_email"
_RESET_VERIFIED_KEY = "pw_reset_verified"
_RESET_SENT_AT_KEY = "pw_reset_sent_at"


def _clear_reset_session(request):
    """Forget any in-progress reset (email, verified flag, sent timestamp)."""
    for key in (_RESET_EMAIL_KEY, _RESET_VERIFIED_KEY, _RESET_SENT_AT_KEY):
        request.session.pop(key, None)


def _session_email(request):
    return (request.session.get(_RESET_EMAIL_KEY) or "").strip().lower()


def _get_user_for_reset(request):
    """The active user bound to the current reset session, or None."""
    email = _session_email(request)
    if not email:
        return None
    return User.objects.filter(email__iexact=email, is_active=True).first()


def _latest_code(request):
    """The most recent unused OTP for the session email (may already be expired)."""
    email = _session_email(request)
    if not email:
        return None
    return (PasswordResetOTP.objects
            .filter(email=email, is_used=False)
            .order_by("-created_at")
            .first())


def _resend_cooldown_left(request):
    """Seconds until another code may be requested (DB row or session, whichever is newer)."""
    email = _session_email(request)
    left = 0
    record = (PasswordResetOTP.objects.filter(email=email)
              .order_by("-created_at").first()) if email else None
    if record is not None:
        elapsed = (timezone.now() - record.created_at).total_seconds()
        left = max(left, otp_utils.RESEND_COOLDOWN_SECONDS - elapsed)
    sent_at = request.session.get(_RESET_SENT_AT_KEY)
    if sent_at:
        elapsed = timezone.now().timestamp() - float(sent_at)
        left = max(left, otp_utils.RESEND_COOLDOWN_SECONDS - elapsed)
    return max(0, int(left + 0.999))  # ceil — never show 0 while still blocked


def _send_code(request, email):
    """Create a fresh OTP and email it to `email`. Raises on SMTP failure."""
    set_lang(request.session.get("lang", "en"))  # email in the visitor's language
    _, code = otp_utils.create_otp(email)
    otp_utils.send_otp_email(email, code)
    request.session[_RESET_EMAIL_KEY] = email
    request.session[_RESET_VERIFIED_KEY] = False
    request.session[_RESET_SENT_AT_KEY] = timezone.now().timestamp()


@never_cache
def forgot_password(request):
    """Ask for the email and send a 6-digit OTP. The response never reveals
    whether the account exists — everyone lands on the code-entry page."""
    if request.method == "POST":
        allowed, _retry = hit("pwreq:" + client_ip(request), limit=10, window=600)
        if not allowed:
            messages.error(request, "Too many attempts. Please try again in a few minutes.")
            return redirect("accounts:forgot_password")
        form = PasswordResetRequestForm(request.POST)
        if form.is_valid():
            email = form.cleaned_data["email"].strip().lower()
            if User.objects.filter(email__iexact=email, is_active=True).exists():
                try:
                    _send_code(request, email)
                except Exception:
                    messages.error(request, "We couldn't send the email right now. Please try again later.")
                    return redirect("accounts:forgot_password")
            else:
                # Unknown email — remember it anyway so the next page looks
                # identical (no user enumeration), but nothing is sent.
                request.session[_RESET_EMAIL_KEY] = email
                request.session[_RESET_VERIFIED_KEY] = False
                request.session[_RESET_SENT_AT_KEY] = timezone.now().timestamp()
            return redirect("accounts:otp_verify")
    else:
        form = PasswordResetRequestForm()
    return render(request, "accounts/forgot_password.html", {"form": form})


@never_cache
def otp_verify(request):
    """Enter / resend the 6-digit code. Cooldown and attempt caps live on the
    server (DB row + session), so refreshing the page can't bypass them."""
    email = _session_email(request)
    if not email:
        messages.info(request, "Please enter your email first to get a code.")
        return redirect("accounts:forgot_password")

    error_code, error_n = "", 0  # interpolated by the template ({n})

    if request.method == "POST":
        action = request.POST.get("action", "verify")
        if action == "resend":
            allowed, retry_after = hit("pwresend:" + client_ip(request), limit=10, window=3600)
            if not allowed:
                error_code, error_n = "ratelimit", retry_after
            elif _resend_cooldown_left(request) > 0:
                error_code, error_n = "cooldown", _resend_cooldown_left(request)
            elif _get_user_for_reset(request) is not None:
                try:
                    _send_code(request, email)
                except Exception:
                    error_code = "send_failed"
                else:
                    messages.success(request, "A new code has been sent to your email.")
                if not error_code:
                    return redirect("accounts:otp_verify")
            else:
                # Unknown email: stay silent, but still honour the cooldown.
                request.session[_RESET_SENT_AT_KEY] = timezone.now().timestamp()
                return redirect("accounts:otp_verify")
        else:  # action == verify
            allowed, retry_after = hit("pwverify:" + client_ip(request), limit=20, window=900)
            record = _latest_code(request)
            code = (request.POST.get("code") or "").strip()
            if not allowed:
                error_code, error_n = "ratelimit", retry_after
            elif not code:
                error_code = "empty"
            elif record is None or record.expires_at <= timezone.now():
                error_code = "expired"
            elif record.attempts >= otp_utils.MAX_ATTEMPTS:
                record.is_used = True
                record.save(update_fields=["is_used"])
                error_code = "locked"
            elif otp_utils.verify_code(record, code):
                record.is_used = True
                record.save(update_fields=["is_used"])
                request.session[_RESET_VERIFIED_KEY] = True
                request.session.cycle_key()  # fresh session id after the privileged step
                return redirect("accounts:reset_password")
            else:
                record.attempts += 1
                record.save(update_fields=["attempts"])
                left = otp_utils.MAX_ATTEMPTS - record.attempts
                if left <= 0:
                    record.is_used = True
                    record.save(update_fields=["is_used"])
                    error_code = "locked"
                else:
                    error_code, error_n = "wrong", left

    record = _latest_code(request)
    expired = record is None or record.expires_at <= timezone.now()
    return render(request, "accounts/otp_verify.html", {
        "email_masked": otp_utils.masked_email(email),
        "expired": expired,
        "cooldown_left": _resend_cooldown_left(request),
        "error_code": error_code,
        "error_n": error_n,
    })


@never_cache
def reset_password(request):
    """OTP-verified step: New Password + Confirm Password, then back to Sign In."""
    if not request.session.get(_RESET_VERIFIED_KEY):
        return redirect("accounts:forgot_password")
    user = _get_user_for_reset(request)
    if user is None:
        _clear_reset_session(request)
        return redirect("accounts:forgot_password")

    if request.method == "POST":
        allowed, _retry = hit("pwset:" + client_ip(request), limit=10, window=600)
        if not allowed:
            messages.error(request, "Too many attempts. Please try again in a few minutes.")
            return redirect("accounts:reset_password")
        form = SetNewPasswordForm(user, request.POST)
        if form.is_valid():
            form.save()
            # Any code for this email is dead once the password changes.
            PasswordResetOTP.objects.filter(email__iexact=user.email).update(is_used=True)
            _clear_reset_session(request)
            messages.success(request, "Your password has been reset. Please sign in with your new password.")
            return redirect("accounts:login")
    else:
        form = SetNewPasswordForm(user)
    return render(request, "accounts/reset_password.html", {"form": form})
