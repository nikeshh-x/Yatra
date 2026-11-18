from django.urls import path

from .views import (
    BookingCancelView,
    BookingDetailView,
    BookingListCreateView,
)

app_name = "bookings"

urlpatterns = [
    path("", BookingListCreateView.as_view(), name="booking-list-create"),
    path("<str:booking_number>/", BookingDetailView.as_view(), name="booking-detail"),
    path(
        "<str:booking_number>/cancel/",
        BookingCancelView.as_view(),
        name="booking-cancel",
    ),
]
