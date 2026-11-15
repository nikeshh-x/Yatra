from django.urls import path

from .views import (
    VendorPackageDetailView,
    VendorPackageListCreateView,
    VendorPackageImageDetailView,
    VendorPackageImageListCreateView,
)

app_name = "vendor_packages"

urlpatterns = [
    path("", VendorPackageListCreateView.as_view(), name="vendor-package-list"),
    path(
        "<slug:slug>/", VendorPackageDetailView.as_view(), name="vendor-package-detail"
    ),
    path(
        "<slug:slug>/images/",
        VendorPackageImageListCreateView.as_view(),
        name="vendor-package-image-list",
    ),
    path(
        "<slug:slug>/images/<uuid:id>/",
        VendorPackageImageDetailView.as_view(),
        name="vendor-package-image-detail",
    ),
]
