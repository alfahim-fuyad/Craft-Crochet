"""Dashboard forms — full admin management for products, catalog, content,
blog, coupons and site settings. Staff-only usage (views enforce access)."""
from django import forms

from blog.models import BlogCategory, BlogPost
from core.models import Banner, CategoryShowcase, SiteSettings, Testimonial
from store.models import Category, Coupon, Product, ProductVariation


class CleanImageInput(forms.ClearableFileInput):
    """Compact, professional rendering of Django's ClearableFileInput.

    Default markup shows a long "Currently: products/xyz.jpg" blob; this
    template renders a tidy one-line preview + Clear checkbox + file picker.
    """

    template_name = "dashboard/widgets/clean_image_input.html"


# ---------- Catalog ----------

class ProductForm(forms.ModelForm):
    """Full edit access: every product field incl. image upload/replace."""

    class Meta:
        model = Product
        fields = [
            "name", "category", "short_description", "description",
            "price", "discount_price", "stock", "tags",
            "main_image", "is_active",
            "is_featured", "is_best_seller", "is_new_arrival", "is_trending",
        ]
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control"}),
            "short_description": forms.TextInput(attrs={"class": "form-control"}),
            "description": forms.Textarea(attrs={"class": "form-control", "rows": 5}),
            "price": forms.NumberInput(attrs={"class": "form-control", "step": "0.01", "min": "0"}),
            "discount_price": forms.NumberInput(attrs={"class": "form-control", "step": "0.01", "min": "0"}),
            "stock": forms.NumberInput(attrs={"class": "form-control", "min": "0"}),
            "tags": forms.TextInput(attrs={"class": "form-control"}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
            "is_featured": forms.CheckboxInput(attrs={"class": "form-check-input"}),
            "is_best_seller": forms.CheckboxInput(attrs={"class": "form-check-input"}),
            "is_new_arrival": forms.CheckboxInput(attrs={"class": "form-check-input"}),
            "is_trending": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["category"].widget.attrs.update({"class": "form-select"})
        # Plain picker — the edit page shows the current image preview and a
        # separate "Remove image" action, so the Clearable variant is noise.
        self.fields["main_image"].widget = forms.FileInput(
            attrs={"class": "form-control", "accept": "image/jpeg,image/png,image/webp"}
        )
        self.fields["discount_price"].required = False
        self.fields["short_description"].required = False
        self.fields["tags"].required = False
        self.fields["main_image"].required = False
        self.fields["discount_price"].help_text = "Leave empty for no discount"

    def clean_discount_price(self):
        dp = self.cleaned_data.get("discount_price")
        price = self.cleaned_data.get("price")
        if dp is not None and price is not None and dp >= price:
            raise forms.ValidationError("Discount price must be lower than the regular price.")
        return dp


class CategoryForm(forms.ModelForm):
    """Category add/edit/delete — image included."""

    class Meta:
        model = Category
        fields = ["name", "parent", "description", "image", "is_active", "order"]
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control"}),
            "description": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
            "order": forms.NumberInput(attrs={"class": "form-control", "min": "0"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["parent"].widget.attrs.update({"class": "form-select"})
        self.fields["image"].widget = CleanImageInput(attrs={"class": "form-control", "accept": "image/jpeg,image/png,image/webp"})
        self.fields["description"].required = False
        self.fields["image"].required = False
        self.fields["parent"].required = False
        if self.instance and self.instance.pk:
            self.fields["parent"].queryset = Category.objects.exclude(pk=self.instance.pk)


class ProductVariationForm(forms.ModelForm):
    """Add size/color/style variations from the product edit page."""

    class Meta:
        model = ProductVariation
        fields = ["name", "value", "price_adjustment", "stock"]
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control form-control-sm",
                                           "placeholder": "e.g. Color"}),
            "value": forms.TextInput(attrs={"class": "form-control form-control-sm",
                                            "placeholder": "e.g. Red"}),
            "price_adjustment": forms.NumberInput(attrs={"class": "form-control form-control-sm",
                                                         "step": "0.01", "min": "0"}),
            "stock": forms.NumberInput(attrs={"class": "form-control form-control-sm", "min": "0"}),
        }


# ---------- Sales ----------

class CouponForm(forms.ModelForm):
    """Coupon create/edit."""

    class Meta:
        model = Coupon
        fields = ["code", "discount_percent", "max_uses", "min_order",
                  "valid_from", "valid_to", "is_active"]
        widgets = {
            "code": forms.TextInput(attrs={"class": "form-control", "style": "text-transform:uppercase"}),
            "discount_percent": forms.NumberInput(attrs={"class": "form-control", "min": "1", "max": "100"}),
            "max_uses": forms.NumberInput(attrs={"class": "form-control", "min": "1"}),
            "min_order": forms.NumberInput(attrs={"class": "form-control", "step": "0.01", "min": "0"}),
            "valid_from": forms.DateTimeInput(attrs={"class": "form-control", "type": "datetime-local"},
                                              format="%Y-%m-%dT%H:%M"),
            "valid_to": forms.DateTimeInput(attrs={"class": "form-control", "type": "datetime-local"},
                                            format="%Y-%m-%dT%H:%M"),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in ("valid_from", "valid_to"):
            self.fields[name].required = False
            self.fields[name].input_formats = ["%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M"]
        self.fields["min_order"].required = False

    def clean_code(self):
        return self.cleaned_data["code"].strip().upper()

    def clean(self):
        cleaned = super().clean()
        v_from, v_to = cleaned.get("valid_from"), cleaned.get("valid_to")
        if v_from and v_to and v_to < v_from:
            raise forms.ValidationError('"Valid to" must be after "Valid from".')
        return cleaned


# ---------- Content (home page) ----------

class BannerForm(forms.ModelForm):
    """Home hero / promo banners."""

    class Meta:
        model = Banner
        fields = ["title", "subtitle", "button_text", "button_url", "image", "is_active", "order"]
        widgets = {
            "title": forms.TextInput(attrs={"class": "form-control"}),
            "subtitle": forms.TextInput(attrs={"class": "form-control"}),
            "button_text": forms.TextInput(attrs={"class": "form-control"}),
            "button_url": forms.TextInput(attrs={"class": "form-control", "placeholder": "/shop/"}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
            "order": forms.NumberInput(attrs={"class": "form-control", "min": "0"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["subtitle"].required = False
        self.fields["image"].required = False
        self.fields["image"].widget = CleanImageInput(attrs={"class": "form-control", "accept": "image/jpeg,image/png,image/webp"})


class TestimonialForm(forms.ModelForm):
    """Customer testimonials shown on the home page."""

    class Meta:
        model = Testimonial
        fields = ["name", "location", "rating", "message", "avatar", "is_active"]
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control"}),
            "location": forms.TextInput(attrs={"class": "form-control"}),
            "rating": forms.NumberInput(attrs={"class": "form-control", "min": "1", "max": "5"}),
            "message": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["location"].required = False
        self.fields["avatar"].required = False
        self.fields["avatar"].widget = CleanImageInput(attrs={"class": "form-control", "accept": "image/jpeg,image/png,image/webp"})


class ShowcaseForm(forms.ModelForm):
    """'Popular categories' showcase tiles on the home page."""

    class Meta:
        model = CategoryShowcase
        fields = ["name", "icon", "image", "is_active", "order"]
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control"}),
            "icon": forms.TextInput(attrs={"class": "form-control",
                                           "placeholder": "Lucide icon name, e.g. flower-2"}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
            "order": forms.NumberInput(attrs={"class": "form-control", "min": "0"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["icon"].required = False
        self.fields["image"].required = False
        self.fields["image"].widget = CleanImageInput(attrs={"class": "form-control", "accept": "image/jpeg,image/png,image/webp"})


class SiteSettingsForm(forms.ModelForm):
    """Singleton site configuration — powers navbar, footer, announcement bar."""

    class Meta:
        model = SiteSettings
        fields = [
            "store_name", "tagline", "phone", "email", "address",
            "facebook_url", "instagram_url",
            "free_shipping_threshold", "default_shipping_charge",
            "announcement_text",
        ]
        widgets = {
            "store_name": forms.TextInput(attrs={"class": "form-control"}),
            "tagline": forms.TextInput(attrs={"class": "form-control"}),
            "phone": forms.TextInput(attrs={"class": "form-control"}),
            "email": forms.EmailInput(attrs={"class": "form-control"}),
            "address": forms.TextInput(attrs={"class": "form-control"}),
            "facebook_url": forms.URLInput(attrs={"class": "form-control"}),
            "instagram_url": forms.URLInput(attrs={"class": "form-control"}),
            "free_shipping_threshold": forms.NumberInput(attrs={"class": "form-control", "min": "0"}),
            "default_shipping_charge": forms.NumberInput(attrs={"class": "form-control", "min": "0"}),
            "announcement_text": forms.Textarea(attrs={
                "class": "form-control", "rows": 2,
                "help_text": "Pipe-separated messages rotate in the top bar.",
            }),
        }
        help_texts = {
            "announcement_text": (
                "Separate multiple rotating messages with | (pipe). "
                "Example: Free Shipping on Orders Over ৳1000!|New Arrivals Every Week"
            ),
        }


# ---------- Blog ----------

class BlogPostForm(forms.ModelForm):
    """Blog post create/edit."""

    class Meta:
        model = BlogPost
        fields = ["title", "category", "excerpt", "body", "cover_image",
                  "status", "is_tutorial"]
        widgets = {
            "title": forms.TextInput(attrs={"class": "form-control"}),
            "excerpt": forms.TextInput(attrs={"class": "form-control"}),
            "body": forms.Textarea(attrs={"class": "form-control", "rows": 10}),
            "status": forms.Select(attrs={"class": "form-select"}),
            "is_tutorial": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["category"].required = False
        self.fields["category"].widget.attrs.update({"class": "form-select"})
        self.fields["excerpt"].required = False
        self.fields["cover_image"].required = False
        self.fields["cover_image"].widget = CleanImageInput(attrs={"class": "form-control", "accept": "image/jpeg,image/png,image/webp"})


class BlogCategoryForm(forms.ModelForm):
    class Meta:
        model = BlogCategory
        fields = ["name"]
        widgets = {"name": forms.TextInput(attrs={"class": "form-control"})}
