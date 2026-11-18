from django.urls import path

from .views import (
    VendorBookingCompleteView,
    VendorBookingDetailView,
    VendorBookingListView,
)

app_name = "vendor_bookings"

urlpatterns = [
    path("", VendorBookingListView.as_view(), name="vendor-booking-list"),
    path(
        "<str:booking_number>/",
        VendorBookingDetailView.as_view(),
        name="vendor-booking-detail",
    ),
    path(
        "<str:booking_number>/complete/",
        VendorBookingCompleteView.as_view(),
        name="vendor-booking-complete",
    ),
]
