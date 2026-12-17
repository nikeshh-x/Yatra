import logging

from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from django.db import transaction
from django.utils import timezone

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


def _create_ledger_for_payment(payment):
    """
    Create a PayoutLedger entry for a successful payment.

    Idempotent: skips silently if a ledger already exists for this booking.
    Runs inside the caller's transaction.atomic() — if this raises,
    the whole confirm rolls back.
    """
    from apps.payouts.models import PayoutLedger
    from apps.payouts.services import resolve_commission

    booking = payment.booking
    vendor = booking.vendor

    # Idempotency — the OneToOne on booking is the ultimate guarantee,
    # but this check prevents the IntegrityError from firing in the
    # common case (duplicate callback).
    if PayoutLedger.objects.filter(booking=booking).exists():
        return

    split = resolve_commission(vendor, payment.amount)

    PayoutLedger.objects.create(
        vendor=vendor,
        booking=booking,
        payment=payment,
        gross_amount=payment.amount,
        commission_rate=split["rate"],
        commission_amount=split["commission_amount"],
        net_amount=split["net_amount"],
    )

def _send_payment_success_notifications(payment):
    from apps.notifications.services import send_notification
    from apps.notifications.models import NotificationType

    booking = payment.booking
    package_title = booking.package.title
    amount = payment.amount
    booking_number = booking.booking_number
    payment_number = payment.payment_number

    send_notification(
        user=booking.tourist,
        type=NotificationType.PAYMENT_SUCCESS,
        title=f"Payment confirmed - {package_title}",
        body=(
            f"Your payment of Rs. {amount} for {package_title} was successful."
            f"Booking {booking_number} is now confirmed."
            f"Happy Travels!"
        ),
        data={
            "booking_number": booking_number,
            "payment_number": payment_number,
            "amount": str(amount),
        },
    )
    send_notification(
        user=booking.vendor.user,
        type=NotificationType.PAYMENT_RECEIVED,
        title=f"New paid booking - {package_title}",
        body=(
            f"{booking.tourist.full_name} paid Rs.{amount}  for {package_title}."
            f"Booking {booking_number} is confirmed."
            f"Your earnings will appear in your ledger shortly."
        ),
        data={
            "booking_number": booking_number,
            "payment_number": payment_number,
            "amount": str(amount),
        },
    )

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
            Booking.objects.select_related("tourist", "package", "vendor")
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
            Payment.objects.filter(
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
                    PaymentInitiateResponseSerializer(
                        {
                            "payment_number": existing.payment_number,
                            "pidx": existing.transaction_id,
                            "payment_url": cached["payment_url"],
                            "expires_at": cached.get("expires_at"),
                            "expires_in": cached.get("expires_in"),
                            "amount": existing.amount,
                            "status": existing.status,
                        }
                    ).data,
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
        payment.save(
            update_fields=[
                "transaction_id",
                "status",
                "metadata",
                "updated_at",
            ]
        )

        return Response(
            PaymentInitiateResponseSerializer(
                {
                    "payment_number": payment.payment_number,
                    "pidx": result["pidx"],
                    "payment_url": result["payment_url"],
                    "expires_at": result.get("expires_at"),
                    "expires_in": result.get("expires_in"),
                    "amount": payment.amount,
                    "status": payment.status,
                }
            ).data,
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
            Payment.objects.filter(tourist=self.request.user)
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
        return Payment.objects.filter(tourist=self.request.user).select_related(
            "tourist", "booking", "booking__package", "booking__vendor"
        )


# ─────────────────────────────────────────────────────────────
# Shared: confirm a successful payment (idempotent, race-safe)
def _confirm_payment_if_eligible(payment, khalti_data):
    """
    Called when Khalti says "Completed".
    Idempotent: if payment already SUCCESS, returns unchanged.

    Side effects (atomic):
        - payment.status = SUCCESS
        - booking.status = CONFIRMED (if PENDING)
        - PayoutLedger entry created (if not already existing)

    Returns (payment, changed: bool).
    """
    with transaction.atomic():
        # Re-fetch with locks + eager-load vendor/package for ledger creation
        payment = (
            Payment.objects.select_for_update()
            .select_related("booking", "booking__vendor", "booking__package")
            .get(pk=payment.pk)
        )

        # Idempotency — no side effects if already confirmed
        if payment.status == PaymentStatus.SUCCESS:
            return payment, False

        # Verify amount
        expected_paisa = int(payment.amount * 100)
        actual_paisa = khalti_data.get("total_amount")
        if actual_paisa is None or int(actual_paisa) != expected_paisa:
            payment.status = PaymentStatus.FAILED
            payment.failed_at = timezone.now()
            payment.metadata = {
                **(payment.metadata or {}),
                "lookup_response": khalti_data,
                "failure_reason": "amount_mismatch",
                "expected_paisa": expected_paisa,
                "actual_paisa": actual_paisa,
            }
            payment.save(
                update_fields=[
                    "status",
                    "failed_at",
                    "metadata",
                    "updated_at",
                ]
            )
            return payment, True

        # Update payment
        payment.status = PaymentStatus.SUCCESS
        payment.completed_at = timezone.now()
        payment.metadata = {
            **(payment.metadata or {}),
            "lookup_response": khalti_data,
        }
        payment.save(
            update_fields=[
                "status",
                "completed_at",
                "metadata",
                "updated_at",
            ]
        )

        # Update booking
        booking = payment.booking
        booking = booking.__class__.objects.select_for_update().get(pk=booking.pk)
        if booking.status == BookingStatus.PENDING:
            booking.status = BookingStatus.CONFIRMED
            booking.save(update_fields=["status", "updated_at"])

        # Create ledger entry (idempotent)
        _create_ledger_for_payment(payment)
        _send_payment_success_notifications(payment)
        return payment, True


def _update_payment_from_lookup(payment, khalti_data):
    """
    Apply Khalti's status to our Payment (without confirming).
    Used for non-COMPLETED Khalti statuses.
    """
    khalti_status = khalti_data.get("status", "")
    new_status = khalti.map_khalti_status(khalti_status, current_status=payment.status)

    with transaction.atomic():
        payment = Payment.objects.select_for_update().get(pk=payment.pk)
        if payment.status == new_status:
            return payment

        payment.status = new_status
        if new_status == PaymentStatus.FAILED:
            payment.failed_at = timezone.now()
        if new_status == PaymentStatus.SUCCESS:
            payment.completed_at = timezone.now()

        payment.metadata = {
            **(payment.metadata or {}),
            "lookup_response": khalti_data,
        }
        payment.save(
            update_fields=[
                "status",
                "failed_at",
                "completed_at",
                "metadata",
                "updated_at",
            ]
        )
    return payment


def _apply_lookup_result(payment, khalti_data):
    """
    Entry point: given a payment and the Khalti lookup response,
    apply the correct transition. Idempotent.
    """
    status_str = khalti_data.get("status", "")
    if status_str == "Completed":
        payment, _ = _confirm_payment_if_eligible(payment, khalti_data)
    else:
        payment = _update_payment_from_lookup(payment, khalti_data)
    return payment


# ─────────────────────────────────────────────────────────────
# Callback (browser redirect from Khalti)
# ─────────────────────────────────────────────────────────────
class PaymentCallbackView(APIView):
    """
    GET /api/v1/payments/khalti/callback/?pidx=...&status=...&...

    Khalti redirects the tourist's browser here after payment.
    Do NOT trust the query params — always call lookup_payment(pidx).

    AllowAny: the browser redirect has no session.
    """

    permission_classes = [permissions.AllowAny]
    authentication_classes = []  # ignore Authorization header if present

    def get(self, request):
        pidx = request.query_params.get("pidx", "").strip()
        if not pidx:
            return Response(
                {"detail": "Missing pidx in callback."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Find payment
        payment = (
            Payment.objects.select_related("tourist", "booking")
            .filter(transaction_id=pidx)
            .first()
        )
        if payment is None:
            # Unknown pidx — don't leak anything
            return Response(
                {"detail": "Payment not found for this transaction."},
                status=status.HTTP_404_NOT_FOUND,
            )

        # Call Khalti lookup (source of truth)
        try:
            khalti_data = khalti.lookup_payment(pidx)
        except khalti.KhaltiError as exc:
            logger.warning("Khalti lookup failed during callback: %s", exc.message)
            return Response(
                {"detail": f"Could not verify payment: {exc.message}"},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        # Apply
        payment = _apply_lookup_result(payment, khalti_data)

        return Response(
            {
                "payment_number": payment.payment_number,
                "status": payment.status,
                "booking_number": payment.booking.booking_number,
                "booking_status": payment.booking.status,
            },
            status=status.HTTP_200_OK,
        )


# ─────────────────────────────────────────────────────────────
# Manual verify (called by frontend "Refresh status")
# ─────────────────────────────────────────────────────────────
class PaymentVerifyView(APIView):
    """
    POST /api/v1/payments/{payment_number}/verify/

    Tourist-initiated: "Refresh my payment status."
    Same logic as callback, but requires ownership.
    """

    permission_classes = [permissions.IsAuthenticated, IsTourist]

    def post(self, request, payment_number):
        payment = (
            Payment.objects.select_related("tourist", "booking")
            .filter(payment_number=payment_number, tourist=request.user)
            .first()
        )
        if payment is None:
            return Response(
                {"detail": "Payment not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        # Idempotency — if already resolved, return current state
        if payment.status in (
            PaymentStatus.SUCCESS,
            PaymentStatus.FAILED,
            PaymentStatus.CANCELLED,
            PaymentStatus.REFUNDED,
        ):
            return Response(
                PaymentSerializer(payment, context={"request": request}).data,
                status=status.HTTP_200_OK,
            )

        pidx = payment.transaction_id
        if not pidx:
            return Response(
                {"detail": "This payment has no Khalti transaction ID yet."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            khalti_data = khalti.lookup_payment(pidx)
        except khalti.KhaltiError as exc:
            logger.warning("Khalti lookup failed during verify: %s", exc.message)
            return Response(
                {"detail": f"Could not verify payment: {exc.message}"},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        payment = _apply_lookup_result(payment, khalti_data)

        return Response(
            PaymentSerializer(payment, context={"request": request}).data,
            status=status.HTTP_200_OK,
        )
