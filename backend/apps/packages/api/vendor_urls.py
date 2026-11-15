from django.urls import path

from .views import VendorPackageDetailView, VendorPackageListCreateView

app_name = "vendor_packages"

urlpatterns = [
    path("", VendorPackageListCreateView.as_view(), name="vendor-package-list"),
    path(
        "<slug:slug>/", VendorPackageDetailView.as_view(), name="vendor-package-detail"
    ),
]
