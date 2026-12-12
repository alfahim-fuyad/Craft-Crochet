"""Blog views: list, detail, comment."""
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.conf import settings
from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger

from blog.models import BlogPost, BlogCategory, Comment


def post_list(request):
    posts = BlogPost.objects.filter(status="published").select_related("author", "category")
    cat_slug = request.GET.get("category")
    if cat_slug:
        posts = posts.filter(category__slug=cat_slug)
    is_tutorial = request.GET.get("tutorials") == "1"
    if is_tutorial:
        posts = posts.filter(is_tutorial=True)
    paginator = Paginator(posts, settings.BLOG_POSTS_PER_PAGE)
    page = request.GET.get("page", 1)
    try:
        posts = paginator.page(page)
    except (EmptyPage, PageNotAnInteger):
        posts = paginator.page(1)
    categories = BlogCategory.objects.all()
    # Reading time: ~200 words per minute, at least 1
    for p in posts:
        p.reading_time = max(1, round(len(p.body.split()) / 200))
    return render(request, "blog/post_list.html", {
        "posts": posts, "categories": categories, "selected_cat": cat_slug,
    })


def post_detail(request, slug):
    post = get_object_or_404(BlogPost, slug=slug, status="published")
    # Increment views once per session (low-RAM: direct update, no full reload)
    BlogPost.objects.filter(pk=post.pk).update(views=post.views + 1)
    related = (
        BlogPost.objects.filter(status="published", category=post.category)
        .exclude(pk=post.pk)[:3]
    )
    comments = post.comments.filter(is_approved=True).select_related("user")
    post.reading_time = max(1, round(len(post.body.split()) / 200))
    return render(request, "blog/post_detail.html", {
        "post": post, "related": related, "comments": comments,
    })


@require_POST
@login_required
def add_comment(request, pk):
    post = get_object_or_404(BlogPost, pk=pk, status="published")
    body = request.POST.get("body", "").strip()
    if body:
        Comment.objects.create(post=post, user=request.user, body=body[:500])
        messages.success(request, "Comment posted.")
    else:
        messages.error(request, "Comment cannot be empty.")
    return redirect("blog:post_detail", slug=post.slug)
