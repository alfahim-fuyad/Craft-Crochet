"""Accounts views: signup, login, Google Sign-In, profile, addresses, wishlist, password reset."""
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login, logout, update_session_auth_hash, get_user_model
from django.contrib.auth.decorators import login_required
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import EmailMessage
from django.http import JsonResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.crypto import get_random_string
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from django.views.decorators.cache import never_cache

from accounts.forms import (
    SignUpForm, LoginForm, ProfileForm, UserEditForm,
    AddressForm, CustomPasswordChangeForm,
    PasswordResetRequestForm, SetNewPasswordForm, unique_username,
)
from accounts.models import Profile, Address, Wishlist
from accounts.oauth import (
    GoogleOAuthError, google_configured, google_authorize_url,
    google_exchange_code, google_fetch_userinfo,
)
from core.i18n_local import set_lang, get_lang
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


# ---------- Password reset (email link, single-use time-limited token) ----------

def _send_reset_email(request, user):
    """Render + send the bilingual reset email with the user's one-time token."""
    set_lang(request.session.get("lang", "en"))
    uidb64 = urlsafe_base64_encode(force_bytes(user.pk))
    token = default_token_generator.make_token(user)
    reset_url = request.build_absolute_uri(
        reverse("accounts:reset_confirm", kwargs={"uidb64": uidb64, "token": token}))
    html = render_to_string("emails/password_reset_email.html", {
        "user": user,
        "reset_url": reset_url,
        "expiry_hours": settings.PASSWORD_RESET_TIMEOUT // 3600,
    }, request=request)
    subject = ("পাসওয়ার্ড রিসেট করুন — Crafts with Emma" if get_lang() == "bn"
               else "Reset your password — Crafts with Emma")
    msg = EmailMessage(subject, html, settings.DEFAULT_FROM_EMAIL, [user.email])
    msg.content_subtype = "html"
    msg.send()


@never_cache
def forgot_password(request):
    """Ask for the email, send the reset link. Always redirects to the generic
    "check your inbox" page — the response never reveals whether the account exists."""
    form = PasswordResetRequestForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        email = form.cleaned_data["email"].strip().lower()
        users = list(User.objects.filter(email__iexact=email, is_active=True))
        if users:
            try:
                for user in users:
                    _send_reset_email(request, user)
            except Exception:
                messages.error(request, "We couldn't send the email right now. Please try again later.")
                return redirect("accounts:forgot_password")
        return redirect("accounts:reset_sent")
    return render(request, "accounts/forgot_password.html", {"form": form})


@never_cache
def reset_sent(request):
    return render(request, "accounts/password_reset_sent.html")


def _resolve_user(uidb64):
    try:
        return User.objects.get(pk=force_str(urlsafe_base64_decode(uidb64)))
    except (User.DoesNotExist, TypeError, ValueError, OverflowError):
        return None


@never_cache
def reset_confirm(request, uidb64, token):
    """Single-use confirmation page: Django's token expires after
    PASSWORD_RESET_TIMEOUT and is invalidated the moment the password changes."""
    user = _resolve_user(uidb64)
    if user is None or not default_token_generator.check_token(user, token):
        messages.error(request, "This password reset link is invalid or has expired. Please request a new one.")
        return redirect("accounts:forgot_password")
    if request.method == "POST":
        form = SetNewPasswordForm(user, request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Your password has been reset. Please sign in with your new password.")
            return redirect("accounts:login")
    else:
        form = SetNewPasswordForm(user)
    return render(request, "accounts/reset_password.html", {"form": form})
