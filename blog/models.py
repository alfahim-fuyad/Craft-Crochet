"""Blog models: categories and posts."""
from django.conf import settings
from django.db import models

from core.utils import unique_slug


class Timestamped(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class BlogCategory(Timestamped):
    name = models.CharField(max_length=60, unique=True)
    slug = models.SlugField(max_length=70, unique=True, blank=True)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "blog categories"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_slug(BlogCategory, self.name, max_length=70)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class BlogPost(Timestamped):
    STATUS = [("draft", "Draft"), ("published", "Published")]
    title = models.CharField(max_length=160)
    slug = models.SlugField(max_length=170, unique=True, blank=True)
    category = models.ForeignKey(BlogCategory, on_delete=models.SET_NULL, null=True, related_name="posts")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    excerpt = models.CharField(max_length=200, blank=True)
    body = models.TextField(max_length=5000)
    cover_image = models.ImageField(upload_to="blog/", blank=True)
    status = models.CharField(max_length=20, choices=STATUS, default="published")
    views = models.PositiveIntegerField(default=0)
    is_tutorial = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["slug"]),
            models.Index(fields=["status", "-created_at"]),
        ]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_slug(BlogPost, self.title, max_length=170)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title


class Comment(Timestamped):
    post = models.ForeignKey(BlogPost, on_delete=models.CASCADE, related_name="comments")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    body = models.TextField(max_length=500)
    is_approved = models.BooleanField(default=True)

    class Meta:
        ordering = ["-created_at"]
