from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/login/", RedirectView.as_view(pattern_name="login")),
    path("accounts/signup/", RedirectView.as_view(pattern_name="register")),
    path(
        "accounts/password/reset/",
        RedirectView.as_view(pattern_name="password_reset_request"),
    ),
    path("accounts/", include("allauth.urls")),
    path("", include("store.urls")),
    path("i18n/", include("django.conf.urls.i18n")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
