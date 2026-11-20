import logging

from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from common.permissions import IsTourist

from apps.bookings.models import Booking, BookingStatus

from ..models import Payment, PaymentStatus
from ..services import khalti
from .serializers import (
    PaymentInitiateResponseSerializer,
    PaymentInitiateSerializer,
    PaymentSerializer,
)

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────
# Initiate
# ─────────────────────────────────────────────────────────────
class PaymentInitiateView(APIView):
    """
    POST /api/v1/payments/initiate/
    Body: { "booking_number": "YAT-BK-..." }

    Idempotent: if a PENDING/PROCESSING payment exists for this booking,
    returns the existing one rather than creating a duplicate.
    """

    permission_classes = [permissions.IsAuthenticated, IsTourist]

    def post(self, request):
        payload = PaymentInitiateSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        booking_number = payload.validated_data["booking_number"]

        # Look up booking
        booking = (
            Booking.objects
            .select_related("tourist", "package", "vendor")
            .filter(booking_number=booking_number)
            .first()
        )
        if booking is None:
            return Response(
                {"detail": "Booking not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        # Only the booking's tourist can pay
        if booking.tourist_id != request.user.id:
            return Response(
                {"detail": "You cannot pay for this booking."},
                status=status.HTTP_403_FORBIDDEN,
            )

        # Only PENDING bookings can be paid
        if booking.status != BookingStatus.PENDING:
            return Response(
                {"detail": f"This booking is {booking.status} and cannot be paid."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Idempotency: reuse existing PENDING/PROCESSING payment if any
        existing = (
            Payment.objects
            .filter(
                booking=booking,
                status__in=[PaymentStatus.PENDING, PaymentStatus.PROCESSING],
            )
            .order_by("-created_at")
            .first()
        )

        if existing is not None:
            # If we already have a payment_url cached, return it
            meta = existing.metadata or {}
            cached = meta.get("initiate_response") or {}
            if cached.get("payment_url"):
                return Response(
                    PaymentInitiateResponseSerializer({
                        "payment_number": existing.payment_number,
                        "pidx": existing.transaction_id,
                        "payment_url": cached["payment_url"],
                        "expires_at": cached.get("expires_at"),
                        "expires_in": cached.get("expires_in"),
                        "amount": existing.amount,
                        "status": existing.status,
                    }).data,
                    status=status.HTTP_200_OK,
                )
            payment = existing
        else:
            payment = Payment.objects.create(
                tourist=request.user,
                booking=booking,
                provider="KHALTI",
                amount=booking.total_price,
                currency="NPR",
                status=PaymentStatus.PENDING,
            )

        # Call Khalti
        try:
            result = khalti.initiate_payment(payment)
        except khalti.KhaltiError as exc:
            logger.warning("Khalti initiate failed: %s", exc.message)
            payment.status = PaymentStatus.FAILED
            payment.failed_at = payment.updated_at  # save() will refresh
            payment.metadata = {
                "initiate_error": {
                    "message": exc.message,
                    "status_code": exc.status_code,
                    "response": exc.response,
                }
            }
            payment.save()
            return Response(
                {"detail": f"Payment gateway error: {exc.message}"},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        # Success — persist pidx + raw response, move to PROCESSING
        payment.transaction_id = result["pidx"]
        payment.status = PaymentStatus.PROCESSING
        payment.metadata = {
            **(payment.metadata or {}),
            "initiate_response": result["raw"],
        }
        payment.save(update_fields=[
            "transaction_id", "status", "metadata", "updated_at",
        ])

        return Response(
            PaymentInitiateResponseSerializer({
                "payment_number": payment.payment_number,
                "pidx": result["pidx"],
                "payment_url": result["payment_url"],
                "expires_at": result.get("expires_at"),
                "expires_in": result.get("expires_in"),
                "amount": payment.amount,
                "status": payment.status,
            }).data,
            status=status.HTTP_201_CREATED,
        )


# ─────────────────────────────────────────────────────────────
# List + Detail (tourist)
# ─────────────────────────────────────────────────────────────
class PaymentListView(generics.ListAPIView):
    """
    GET /api/v1/payments/  → list own payments
    """

    serializer_class = PaymentSerializer
    permission_classes = [permissions.IsAuthenticated, IsTourist]

    def get_queryset(self):
        return (
            Payment.objects
            .filter(tourist=self.request.user)
            .select_related("tourist", "booking", "booking__package", "booking__vendor")
            .order_by("-created_at")
        )


class PaymentDetailView(generics.RetrieveAPIView):
    """
    GET /api/v1/payments/{payment_number}/
    """

    serializer_class = PaymentSerializer
    permission_classes = [permissions.IsAuthenticated, IsTourist]
    lookup_field = "payment_number"

    def get_queryset(self):
        return (
            Payment.objects
            .filter(tourist=self.request.user)
            .select_related("tourist", "booking", "booking__package", "booking__vendor")
        )