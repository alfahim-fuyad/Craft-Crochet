"""Blog admin."""
from django.contrib import admin
from blog.models import BlogCategory, BlogPost, Comment


@admin.register(BlogCategory)
class BlogCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "created_at")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(BlogPost)
class BlogPostAdmin(admin.ModelAdmin):
    list_display = ("title", "category", "author", "status", "views", "created_at")
    list_filter = ("status", "category", "is_tutorial")
    list_editable = ("status",)
    prepopulated_fields = {"slug": ("title",)}
    search_fields = ("title", "body")
    list_per_page = 25


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ("post", "user", "is_approved", "created_at")
    list_filter = ("is_approved",)
    list_editable = ("is_approved",)
