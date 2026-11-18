from django.urls import path
from .views import AdminBookingDetailView, AdminBookingListView

app_name = "admin_bookings"

urlpatterns = [
    path("", AdminBookingListView.as_view(), name="admin-booking-list"),
    path(
        "<str:booking_number>/",
        AdminBookingDetailView.as_view(),
        name="admin-booking-detail",
    ),
]