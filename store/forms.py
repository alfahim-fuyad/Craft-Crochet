"""Store forms."""
from django import forms
from store.models import Review


class ReviewForm(forms.ModelForm):
    class Meta:
        model = Review
        fields = ["rating", "title", "body", "image"]
        widgets = {
            "rating": forms.Select(choices=[(5, "5 ★★★★★"), (4, "4 ★★★★"), (3, "3 ★★★"), (2, "2 ★★"), (1, "1 ★")]),
            "title": forms.TextInput(attrs={"class": "form-control", "placeholder": "Review title"}),
            "body": forms.Textarea(attrs={"class": "form-control", "rows": 4, "placeholder": "Share your experience..."}),
            "image": forms.FileInput(attrs={"class": "form-control"}),
        }


class CouponForm(forms.Form):
    code = forms.CharField(
        max_length=30,
        widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "Coupon code"}),
    )


class CheckoutForm(forms.Form):
    """Guest + user checkout form."""
    full_name = forms.CharField(max_length=100, widget=forms.TextInput(attrs={"class": "form-control"}))
    email = forms.EmailField(widget=forms.EmailInput(attrs={"class": "form-control"}))
    phone = forms.CharField(max_length=30, widget=forms.TextInput(attrs={"class": "form-control"}))
    address = forms.CharField(max_length=200, widget=forms.TextInput(attrs={"class": "form-control"}))
    city = forms.CharField(max_length=80, widget=forms.TextInput(attrs={"class": "form-control"}))
    district = forms.CharField(max_length=80, widget=forms.TextInput(attrs={"class": "form-control"}))
    postal_code = forms.CharField(max_length=20, required=False, widget=forms.TextInput(attrs={"class": "form-control"}))
    notes = forms.CharField(max_length=400, required=False, widget=forms.Textarea(attrs={"class": "form-control", "rows": 3}))
    payment_method = forms.ChoiceField(
        choices=[("cod", "Cash on Delivery"), ("bkash", "bKash"), ("nagad", "Nagad")],
        widget=forms.RadioSelect,
    )
