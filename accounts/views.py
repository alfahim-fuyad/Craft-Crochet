"""Accounts views: signup, login, profile, addresses, wishlist, password change, OTP reset."""
import random
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login, logout, authenticate, update_session_auth_hash, get_user_model
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from django.views.decorators.cache import never_cache

from accounts.models import Profile, Address, Wishlist
from accounts.forms import (
    SignUpForm, LoginForm, ProfileForm, UserEditForm,
    AddressForm, CustomPasswordChangeForm,
    PasswordResetRequestForm, OTPVerifyForm, SetNewPasswordForm,
)
from store.models import Product

User = get_user_model()


# Simple in-memory OTP store (low RAM, no extra DB tables)
_otp_store = {}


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
            messages.success(request, f"Welcome to {settings.SITE_NAME}, {user.username}!")
            return redirect("accounts:profile")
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
            messages.success(request, f"Welcome back, {user.username}!")
            next_url = request.GET.get("next") or request.POST.get("next") or "accounts:profile"
            return redirect(next_url)
    else:
        form = LoginForm()
    return render(request, "accounts/login.html", {"form": form})


def logout_view(request):
    logout(request)
    messages.success(request, "You have been signed out.")
    return redirect("core:home")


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


# ---------- Password reset (OTP-based, in-memory) ----------

@never_cache
def forgot_password(request):
    if request.method == "POST":
        form = PasswordResetRequestForm(request.POST)
        if form.is_valid():
            email = form.cleaned_data["email"].strip().lower()
            try:
                user = User.objects.get(email__iexact=email)
            except User.DoesNotExist:
                messages.error(request, "No account found with this email.")
                return redirect("accounts:forgot_password")
            otp = str(random.randint(100000, 999999))
            _otp_store[email] = {"otp": otp, "user_id": user.pk}
            # In production: send via email. Dev: show in message.
            messages.info(request, f"OTP sent to {email}. (Dev demo: {otp})")
            request.session["reset_email"] = email
            return redirect("accounts:verify_otp")
    else:
        form = PasswordResetRequestForm()
    return render(request, "accounts/forgot_password.html", {"form": form})


@never_cache
def verify_otp(request):
    email = request.session.get("reset_email")
    if not email:
        return redirect("accounts:forgot_password")
    if request.method == "POST":
        form = OTPVerifyForm(request.POST)
        if form.is_valid():
            otp = form.cleaned_data["otp"]
            record = _otp_store.get(email)
            if record and record["otp"] == otp:
                request.session["otp_verified"] = True
                messages.success(request, "OTP verified. Set a new password.")
                return redirect("accounts:reset_password")
            messages.error(request, "Invalid or expired OTP.")
    else:
        form = OTPVerifyForm()
    return render(request, "accounts/verify_otp.html", {"form": form, "email": email})


@never_cache
def reset_password(request):
    email = request.session.get("reset_email")
    verified = request.session.get("otp_verified")
    if not email or not verified:
        return redirect("accounts:forgot_password")
    try:
        user = User.objects.get(email__iexact=email)
    except User.DoesNotExist:
        return redirect("accounts:forgot_password")
    if request.method == "POST":
        form = SetNewPasswordForm(user, request.POST)
        if form.is_valid():
            form.save()
            _otp_store.pop(email, None)
            for k in ("reset_email", "otp_verified"):
                request.session.pop(k, None)
            messages.success(request, "Password reset. Please sign in.")
            return redirect("accounts:login")
    else:
        form = SetNewPasswordForm(user)
    return render(request, "accounts/reset_password.html", {"form": form})
