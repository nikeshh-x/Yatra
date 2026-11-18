from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from common.permissions import IsTourist

from ..models import Booking, BookingStatus
from .serializers import (
    BookingCancelSerializer,
    BookingCreateSerializer,
    BookingListSerializer,
    BookingReadSerializer,
)

def _own_bookings_queryset(user):
    return (
        Booking.objects
        .filter(tourist=user)
        .select_related(
            "tourist", "package", "vendor",
            "package__zone", "package__vendor",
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
        booking = serializer.save()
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
                {"detail": f"Cannot cancel a booking with status "
                           f"{booking.status}."},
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
                f"{booking.notes}\n{note_line}".strip()
                if booking.notes else note_line
            )
        booking.save(update_fields=["status", "notes", "updated_at"])

        return Response(
            BookingReadSerializer(booking, context={"request": request}).data,
            status=status.HTTP_200_OK,
        )