"""Root URL configuration for Crochet with Ema."""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path, re_path
from django.views.decorators.cache import cache_control
from django.views.defaults import page_not_found, server_error
from django.views.static import serve as media_serve


def custom_404(request, exception=None):
    return page_not_found(request, exception, template_name="404.html")


def custom_500(request):
    return server_error(request, template_name="500.html")


urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("core.urls")),
    path("accounts/", include("accounts.urls")),
    path("shop/", include("store.urls")),
    path("blog/", include("blog.urls")),
    path("dashboard/", include("dashboard.urls")),
]

handler404 = custom_404
handler500 = custom_500

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.BASE_DIR / "static")
elif not settings.CLOUDINARY_URL:
    # Production without Cloudinary: serve local media from Django with
    # browser cache headers (previously /media/ 404'd in production mode).
    # django.views.static.serve already honours conditional GET (ETag /
    # Last-Modified), so unchanged images cost a 304, not a re-download.
    urlpatterns += [
        re_path(
            r"^media/(?P<path>.*)$",
            cache_control(max_age=7 * 24 * 60 * 60)(media_serve),  # 7 days
            {"document_root": settings.MEDIA_ROOT},
        )
    ]
