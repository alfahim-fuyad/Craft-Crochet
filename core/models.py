"""Core models: banners, contact messages, newsletter subscribers, testimonials."""
from django.db import models
from django.utils.text import slugify


class Timestamped(models.Model):
    """Abstract base with created/updated timestamps — DRY."""
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class Banner(Timestamped):
    """Home page hero / promotional banner."""
    title = models.CharField(max_length=120)
    subtitle = models.CharField(max_length=200, blank=True)
    button_text = models.CharField(max_length=40, default="Shop Now")
    button_url = models.CharField(max_length=200, blank=True, default="/shop/")
    image = models.ImageField(upload_to="banners/", blank=True)
    is_active = models.BooleanField(default=True)
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["order", "-created_at"]

    def __str__(self):
        return self.title


class CategoryShowcase(Timestamped):
    """Popular categories shown on home page."""
    name = models.CharField(max_length=80)
    icon = models.CharField(max_length=40, blank=True, help_text="Lucide icon name")
    image = models.ImageField(upload_to="categories/", blank=True)
    is_active = models.BooleanField(default=True)
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["order", "name"]

    def __str__(self):
        return self.name


class Testimonial(Timestamped):
    """Customer testimonials on home page."""
    name = models.CharField(max_length=80)
    location = models.CharField(max_length=80, blank=True)
    rating = models.PositiveSmallIntegerField(default=5)
    message = models.TextField(max_length=400)
    avatar = models.ImageField(upload_to="testimonials/", blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.name} ({self.rating}★)"


class ContactMessage(Timestamped):
    """Messages submitted via the contact form."""
    name = models.CharField(max_length=80)
    email = models.EmailField()
    subject = models.CharField(max_length=120)
    message = models.TextField(max_length=1000)
    is_read = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.name}: {self.subject}"


class NewsletterSubscriber(Timestamped):
    """Newsletter email subscribers."""
    email = models.EmailField(unique=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.email


class SiteSettings(models.Model):
    """Singleton site configuration."""
    store_name = models.CharField(max_length=80, default="Craft and Crochet")
    tagline = models.CharField(max_length=120, default="Handmade Goods, Made with Love")
    phone = models.CharField(max_length=30, default="+880 1338136424")
    email = models.EmailField(default="md.alfahim.fuyad@gmail.com")
    address = models.CharField(max_length=200, blank=True, default="Dhaka, Bangladesh")
    facebook_url = models.URLField(blank=True, default="https://www.facebook.com/profile.php?id=61586488530262")
    instagram_url = models.URLField(blank=True)
    free_shipping_threshold = models.PositiveIntegerField(default=1000)
    default_shipping_charge = models.PositiveIntegerField(default=80)
    announcement_text = models.CharField(max_length=200, blank=True, default="Free Shipping on Orders Over ৳1000!")

    def save(self, *args, **kwargs):
        self.pk = 1  # singleton
        super().save(*args, **kwargs)

    @classmethod
    def load(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    def __str__(self):
        return self.store_name
