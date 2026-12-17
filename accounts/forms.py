"""Accounts forms."""
import re

from django import forms
from django.contrib.auth.forms import (
    UserCreationForm, AuthenticationForm, PasswordChangeForm,
    SetPasswordForm,
)
from django.contrib.auth import get_user_model
from accounts.models import Profile, Address

User = get_user_model()


def unique_username(email):
    """Derive a unique username from an email address (registration / Google)."""
    base = email.split("@", 1)[0].strip().lower()
    base = re.sub(r"[^a-z0-9_.-]", "", base)[:140] or "user"
    username, i = base, 1
    while User.objects.filter(username__iexact=username).exists():
        username = f"{base}{i}"
        i += 1
    return username


class SignUpForm(UserCreationForm):
    """Email + password registration. Username is derived from the email —
    the duplicate check is on the (case-insensitive) email address."""
    email = forms.EmailField(required=True, widget=forms.EmailInput(attrs={"class": "form-control", "autofocus": True}))
    first_name = forms.CharField(max_length=60, required=False, widget=forms.TextInput(attrs={"class": "form-control"}))
    last_name = forms.CharField(max_length=60, required=False, widget=forms.TextInput(attrs={"class": "form-control"}))
    phone = forms.CharField(max_length=30, required=False, widget=forms.TextInput(attrs={"class": "form-control"}))

    class Meta:
        model = User
        fields = ("email", "first_name", "last_name", "password1", "password2")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            if not field.widget.attrs.get("class"):
                field.widget.attrs["class"] = "form-control"

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with this email already exists. Try signing in instead.")
        return email

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data["email"].strip().lower()
        user.username = unique_username(user.email)
        if commit:
            user.save()
        return user


class LoginForm(AuthenticationForm):
    """Accepts either the username or the email address in the identifier box."""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].widget.attrs["class"] = "form-control"
        self.fields["username"].widget.attrs["autofocus"] = True
        self.fields["password"].widget.attrs["class"] = "form-control"

    def clean_username(self):
        identifier = self.cleaned_data.get("username", "").strip()
        if "@" in identifier:
            user = User.objects.filter(email__iexact=identifier).first()
            if user:
                return user.get_username()
        return identifier


class ProfileForm(forms.ModelForm):
    class Meta:
        model = Profile
        fields = ("phone", "avatar", "bio", "date_of_birth")
        widgets = {
            "phone": forms.TextInput(attrs={"class": "form-control"}),
            "bio": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
            "date_of_birth": forms.DateInput(attrs={"class": "form-control", "type": "date"}),
            "avatar": forms.FileInput(attrs={"class": "form-control"}),
        }


class UserEditForm(forms.Form):
    first_name = forms.CharField(max_length=60, required=False, widget=forms.TextInput(attrs={"class": "form-control"}))
    last_name = forms.CharField(max_length=60, required=False, widget=forms.TextInput(attrs={"class": "form-control"}))
    email = forms.EmailField(widget=forms.EmailInput(attrs={"class": "form-control"}))


class AddressForm(forms.ModelForm):
    class Meta:
        model = Address
        fields = ("label", "full_name", "phone", "address", "city", "district", "postal_code", "is_default")
        widgets = {
            "label": forms.TextInput(attrs={"class": "form-control"}),
            "full_name": forms.TextInput(attrs={"class": "form-control"}),
            "phone": forms.TextInput(attrs={"class": "form-control"}),
            "address": forms.TextInput(attrs={"class": "form-control"}),
            "city": forms.TextInput(attrs={"class": "form-control"}),
            "district": forms.TextInput(attrs={"class": "form-control"}),
            "postal_code": forms.TextInput(attrs={"class": "form-control"}),
            "is_default": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }


class CustomPasswordChangeForm(PasswordChangeForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs["class"] = "form-control"


class PasswordResetRequestForm(forms.Form):
    email = forms.EmailField(widget=forms.EmailInput(attrs={"class": "form-control", "autofocus": True}))


class SetNewPasswordForm(SetPasswordForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs["class"] = "form-control"
