"""Root URL configuration for Craft and Crochet."""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from django.views.defaults import page_not_found, server_error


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
