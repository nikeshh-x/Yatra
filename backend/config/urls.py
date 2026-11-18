from django.contrib import admin
from django.urls import path, include
from django.conf.urls.static import static
from django.conf import settings

from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularRedocView,
    SpectacularSwaggerView,
)

urlpatterns = [
    path("admin/", admin.site.urls),
    # API
    path("api/auth/", include("apps.accounts.api.urls")),
    path("api/locations/", include("apps.locations.api.urls")),
    path("api/vendors/", include("apps.vendors.api.urls")),
    path("api/bookings/", include("apps.bookings.api.urls")),
    # -----------------------------------
    # vendor only url
    # -----------------------------------
    path(
        "api/vendors/me/packages/",
        include("apps.packages.api.vendor_urls"),
    ),
    path(
        "api/v1/vendors/me/bookings/",
        include("apps.bookings.api.vendor_urls"),
    ),
    path("api/packages/", include("apps.packages.api.urls")),


    # -----------------------------------
    # Admin Only
    # -----------------------------------
    path(
        "api/admin/vendors/",
        include("apps.vendors.api.admin_urls"),
    ),
    path("api/v1/admin/bookings/", include("apps.bookings.api.admin_urls")),
    
    # -----------------------------------
    # Swagger Documentation
    # -----------------------------------
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path(
        "api/swagger/",
        SpectacularSwaggerView.as_view(url_name="schema"),
        name="swagger-ui",
    ),
    path(
        "api/redoc/",
        SpectacularRedocView.as_view(url_name="schema"),
        name="redoc",
    ),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
