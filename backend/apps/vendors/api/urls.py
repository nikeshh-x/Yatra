from django.urls import path
from .views import (
    VendorDocumentDetailView,
    VendorDocumentListCreateView,
    VendorMeView,
)

app_name = "vendors"

urlpatterns = [
    path("me/", VendorMeView.as_view(), name="vendor-me"),
    path(
        "me/documents/", VendorDocumentListCreateView.as_view(), name="vendor-doc-list"
    ),
    path(
        "me/documents/<uuid:pk>/",
        VendorDocumentDetailView.as_view(),
        name="vendor-doc-detail",
    ),
]