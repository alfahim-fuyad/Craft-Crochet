"""Dashboard forms — staff product & category management."""
from django import forms
from store.models import Category, Product


class ProductForm(forms.ModelForm):
    """Full edit access: name, price, discount, stock, status, description,
    category, image upload/replace — per the admin permission matrix."""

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
        self.fields["main_image"].widget.attrs.update({"class": "form-control", "accept": "image/*"})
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
        self.fields["image"].widget.attrs.update({"class": "form-control", "accept": "image/*"})
        self.fields["description"].required = False
        self.fields["image"].required = False
        self.fields["parent"].required = False
        # Prevent a category from being its own parent when editing
        if self.instance and self.instance.pk:
            self.fields["parent"].queryset = Category.objects.exclude(pk=self.instance.pk)
