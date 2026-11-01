from django.urls import path

from .views import (
    AdminVendorApproveView,
    AdminVendorDetailView,
    AdminVendorListView,
    AdminVendorRejectView,
    AdminVendorSuspendView,
)

app_name = "vendors_admin"

urlpatterns = [
    path("", AdminVendorListView.as_view(), name="admin-vendor-list"),
    path("<uuid:pk>/", AdminVendorDetailView.as_view(), name="admin-vendor-detail"),
    path("<uuid:pk>/approve/", AdminVendorApproveView.as_view(), name="admin-vendor-approve"),
    path("<uuid:pk>/reject/", AdminVendorRejectView.as_view(), name="admin-vendor-reject"),
    path("<uuid:pk>/suspend/", AdminVendorSuspendView.as_view(), name="admin-vendor-suspend"),
]