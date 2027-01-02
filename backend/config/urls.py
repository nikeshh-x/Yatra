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
    # -------------------------------------------------------------------------------------
    # API — public / self-service
    # -------------------------------------------------------------------------------------
    path("api/auth/", include("apps.accounts.api.urls")),
    path("api/locations/", include("apps.locations.api.urls")),
    path("api/vendors/me/packages/", include("apps.packages.api.vendor_urls")),
    path("api/vendors/me/bookings/", include("apps.bookings.api.vendor_urls")),
    path("api/vendors/me/", include("apps.payouts.api.urls")),
    path("api/vendors/", include("apps.vendors.api.urls")),
    path("api/packages/", include("apps.packages.api.urls")),
    path("api/bookings/", include("apps.bookings.api.urls")),
    path("api/payments/", include("apps.payments.api.urls")),
    path("api/notifications/", include("apps.notifications.api.urls")),
    path("api/chat/", include("apps.chatbot.api.urls")),
    # -------------------------------------------------------------------------------------
    # API — admin-only
    # -------------------------------------------------------------------------------------
    path("api/admin/vendors/", include("apps.vendors.api.admin_urls")),
    path("api/admin/bookings/", include("apps.bookings.api.admin_urls")),
    path("api/admin/commission-rules/", include("apps.payouts.api.admin_urls")),
    path("api/admin/payouts/", include("apps.payouts.api.admin_payout_urls")),
    # -------------------------------------------------------------------------------------
    # API documentation
    # -------------------------------------------------------------------------------------
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path(
        "swagger",
        SpectacularSwaggerView.as_view(url_name="schema"),
        name="swagger-ui",
    ),
    path("api/redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
