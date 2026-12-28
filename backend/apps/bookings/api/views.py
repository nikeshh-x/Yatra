from rest_framework import generics, permissions, status, filters
from rest_framework.response import Response
from rest_framework.views import APIView

from common.permissions import IsTourist, IsVendor, IsAdmin

from ..models import Booking, BookingStatus
from .serializers import (
    BookingCancelSerializer,
    BookingCreateSerializer,
    BookingListSerializer,
    BookingReadSerializer,
)
from django.db import transaction


def _send_booking_created_notifications(booking):
    from apps.notifications.services import send_notification
    from apps.notifications.models import NotificationType

    package_title = booking.package.title
    booking_number = booking.booking_number
    start_date = booking.start_date.isoformat()
    people = booking.people
    total_price = str(booking.total_price)

    send_notification(
        user=booking.tourist,
        type=NotificationType.BOOKING_CREATED,
        title=f"Booking recived - {package_title}",
        body=(
            f"We've recived your booking for {package_title} starting on {start_date}."
            f"Complete payment to confirm your spot."
            f"Total: Rs/{total_price} for {people}"
            f"{'person' if people == 1 else 'people'}."
        ),
        data={
            "booking_number": booking_number,
            "package_title": package_title,
            "start_date": start_date,
            "people": people,
            "total_price": total_price,
            "url": f"/bookings/{booking_number}",
        },
    )

    send_notification(
        user=booking.vendor.user,
        type=NotificationType.BOOKING_RECEIVED,
        title=f"New booking - {package_title}",
        body=(
            f"{booking.tourist.full_name} has booked {package_title}. for {people} on {start_date}."
            f"Awating payment confirmation - you'll be notified once payment succeeds."
        ),
        data={
            "booking_number": booking_number,
            "package_title": package_title,
            "start_date": start_date,
            "people": people,
            "tourist_email": booking.tourist.email,
            "url": f"/vendor/bookings/{booking_number}",
        },
    )


def _own_bookings_queryset(user):
    return (
        Booking.objects.filter(tourist=user)
        .select_related(
            "tourist",
            "package",
            "vendor",
            "package__zone",
            "package__vendor",
        )
        .prefetch_related("package__images")
    )


class BookingListCreateView(generics.ListCreateAPIView):
    permission_classes = [permissions.IsAuthenticated, IsTourist]

    def get_serializer_class(self):
        if self.request.method == "POST":
            return BookingCreateSerializer
        return BookingListSerializer

    def get_queryset(self):
        return _own_bookings_queryset(self.request.user).order_by("-created_at")

    def create(self, request, *args, **kwargs):
        serializer = BookingCreateSerializer(
            data=request.data,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)

        with transaction.atomic():
            booking = serializer.save()
            _send_booking_created_notifications(booking)
        return Response(
            BookingReadSerializer(booking, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )


class BookingDetailView(generics.RetrieveAPIView):
    serializer_class = BookingReadSerializer
    permission_classes = [permissions.IsAuthenticated, IsTourist]
    lookup_field = "booking_number"

    def get_queryset(self):
        return _own_bookings_queryset(self.request.user)


class BookingCancelView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsTourist]

    def post(self, request, booking_number):
        booking = (
            _own_bookings_queryset(request.user)
            .filter(booking_number=booking_number)
            .first()
        )
        if booking is None:
            return Response(
                {"detail": "Booking not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        if booking.status in (BookingStatus.CANCELLED, BookingStatus.COMPLETED):
            return Response(
                {
                    "detail": f"Cannot cancel a booking with status "
                    f"{booking.status}."
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Optional reason
        payload = BookingCancelSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        reason = payload.validated_data.get("reason", "")

        booking.status = BookingStatus.CANCELLED
        if reason:
            note_line = f"[CANCELLED] {reason}"
            booking.notes = (
                f"{booking.notes}\n{note_line}".strip() if booking.notes else note_line
            )
        booking.save(update_fields=["status", "notes", "updated_at"])

        return Response(
            BookingReadSerializer(booking, context={"request": request}).data,
            status=status.HTTP_200_OK,
        )


def _vendor_bookings_queryset(user):
    profile = getattr(user, "vendor_profile", None)
    if profile is None:
        return Booking.objects.none()
    return (
        Booking.objects.filter(vendor=profile)
        .select_related(
            "tourist",
            "package",
            "vendor",
            "package__zone",
            "package__vendor",
        )
        .prefetch_related("package__images")
    )


class VendorBookingListView(generics.ListAPIView):
    serializer_class = BookingListSerializer
    permission_classes = [permissions.IsAuthenticated, IsVendor]
    filter_backends = [filters.SearchFilter]
    search_fields = (
        "booking_number",
        "tourist__email",
        "tourist__phone_number",
        "package__title",
    )

    def get_queryset(self):
        qs = _vendor_bookings_queryset(self.request.user).order_by("-created_at")

        params = self.request.query_params

        status_param = params.get("status")
        if status_param:
            qs = qs.filter(status=status_param.upper())

        from_param = params.get("from")
        if from_param:
            qs = qs.filter(start_date__gte=from_param)

        to_param = params.get("to")
        if to_param:
            qs = qs.filter(start_date__lte=to_param)

        return qs


class VendorBookingDetailView(generics.RetrieveAPIView):
    serializer_class = BookingReadSerializer
    permission_classes = [permissions.IsAuthenticated, IsVendor]
    lookup_field = "booking_number"

    def get_queryset(self):
        return _vendor_bookings_queryset(self.request.user)


class VendorBookingCompleteView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsVendor]

    def post(self, request, booking_number):
        booking = (
            _vendor_bookings_queryset(request.user)
            .filter(booking_number=booking_number)
            .first()
        )
        if booking is None:
            return Response(
                {"detail": "Booking not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        if booking.status != BookingStatus.CONFIRMED:
            return Response(
                {
                    "detail": f"Only CONFIRMED bookings can be marked as "
                    f"COMPLETED. Current status: {booking.status}."
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        booking.status = BookingStatus.COMPLETED
        booking.save(update_fields=["status", "updated_at"])

        return Response(
            BookingReadSerializer(booking, context={"request": request}).data,
            status=status.HTTP_200_OK,
        )


def _admin_bookings_queryset():
    return Booking.objects.select_related(
        "tourist",
        "package",
        "vendor",
        "package__zone",
        "package__vendor",
    ).prefetch_related("package__images")


class AdminBookingListView(generics.ListAPIView):
    serializer_class = BookingListSerializer
    permission_classes = [permissions.IsAuthenticated, IsAdmin]
    filter_backends = [filters.SearchFilter]
    search_fields = (
        "booking_number",
        "tourist__email",
        "tourist__phone_number",
        "package__title",
        "vendor__business_name",
    )

    def get_queryset(self):
        qs = _admin_bookings_queryset().order_by("-created_at")
        params = self.request.query_params

        status_param = params.get("status")
        if status_param:
            qs = qs.filter(status=status_param.upper())

        vendor_param = params.get("vendor")
        if vendor_param:
            qs = qs.filter(vendor_id=vendor_param)

        tourist_param = params.get("tourist")
        if tourist_param:
            qs = qs.filter(tourist_id=tourist_param)

        package_param = params.get("package")
        if package_param:
            qs = qs.filter(package_id=package_param)

        from_param = params.get("from")
        if from_param:
            qs = qs.filter(start_date__gte=from_param)

        to_param = params.get("to")
        if to_param:
            qs = qs.filter(start_date__lte=to_param)

        return qs


class AdminBookingDetailView(generics.RetrieveAPIView):
    serializer_class = BookingReadSerializer
    permission_classes = [permissions.IsAuthenticated, IsAdmin]
    lookup_field = "booking_number"

    def get_queryset(self):
        return _admin_bookings_queryset()
