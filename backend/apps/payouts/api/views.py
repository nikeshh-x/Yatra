from decimal import Decimal
from django.db.models import Count, Q, Sum
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from django.utils import timezone
from common.permissions import IsVendor, IsAdmin

from apps.payouts.models import (
    CommissionRule,
    LedgerStatus,
    Payout,
    PayoutLedger,
    PayoutStatus,
    PayoutMethod,
)
from django.conf import settings
from django.db import transaction
from django.db.models import Sum

from apps.payouts.api.serializers import (
    CommissionRuleSerializer,
    EarningsSummarySerializer,
    PayoutCreateSerializer,
    PayoutFailSerializer,
    PayoutListSerializer,
    PayoutSerializer,
    PayoutSettleSerializer,
    PayoutLedgerSerializer,
)


def _get_vendor_profile_or_none(request):
    return getattr(request.user, "vendor_profile", None)


def _zero_summary():
    return {
        "total_earned": Decimal("0.00"),
        "pending_amount": Decimal("0.00"),
        "approved_amount": Decimal("0.00"),
        "setteled_amount": Decimal("0.00"),
        "cancelled_amount": Decimal("0.00"),
        "entry_count": {
            "PENDING": 0,
            "APPROVED": 0,
            "SETTLED": 0,
            "CANCELLED": 0,
        },
        "currency": "NPR",
    }


def _notify_payout_status_change(payout, new_status, reason=""):
    from apps.notifications.services import send_notification
    from apps.notifications.models import NotificationType

    user = payout.vendor.user
    amount = payout.total_amount
    payout_number = payout.payout_number
    method_display = payout.get_method_display()

    if new_status == "SETTLED":
        reference = payout.reference_number or "N/A"
        send_notification(
            user=user,
            type=NotificationType.PAYOUT_SETTLED,
            title=f"Payout settled - Rs.{amount}",
            body=(
                f"Your payout of Rs. {amount} was sent via {method_display}."
                f" Reference: {reference}."
                f"It should reach your account within 1-3 business days. Thank you for partnering with us!"
            ),
            data={
                "payout_number": payout_number,
                "amount": str(amount),
                "method": payout.method,
                "reference_number": reference,
                "url": f"/vendor/payouts/{payout_number}",
            },
        )
    elif new_status == "FAILED":
        send_notification(
            user=user,
            type=NotificationType.PAYOUT_FAILED,
            title="Payout Failed - Rs. {amount}",
            body=(
                f"Your payout of Rs. {amount} counld not be precessed."
                f"Reason: {reason}."
                f"your earnings are back in your pending balance - you can request a new payout."
            ),
            data={
                "payout_number": payout_number,
                "amount": str(amount),
                "method": payout.method,
                "reason": reason,
                "url": f"/vendor/payouts/{payout_number}",
            },
        )


class VendorEarningsView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsVendor]

    def get(self, request):
        profile = _get_vendor_profile_or_none(request)
        if profile is None:
            return Response(_zero_summary(), status=status.HTTP_200_OK)

        base_qs = PayoutLedger.objects.filter(vendor=profile)

        agg = base_qs.aggregate(
            pending=Sum("net_amount", filter=Q(status=LedgerStatus.PENDING)),
            approved=Sum("net_amount", filter=Q(status=LedgerStatus.APPROVED)),
            settled=Sum("net_amount", filter=Q(status=LedgerStatus.SETTLED)),
            cancelled=Sum("net_amount", filter=Q(status=LedgerStatus.CANCELLED)),
        )
        pending = agg["pending"] or Decimal("0.00")
        approved = agg["approved"] or Decimal("0.00")
        settled = agg["settled"] or Decimal("0.00")
        cancelled = agg["cancelled"] or Decimal("0.00")

        total_earned = pending + approved + settled

        counts_qs = base_qs.values("status").annotate(count=Count("id"))
        entry_count = {status_key: 0 for status_key in LedgerStatus.values}
        for row in counts_qs:
            entry_count[row["status"]] = row["count"]
        data = {
            "total_earned": total_earned,
            "pending_amount": pending,
            "approved_amount": approved,
            "settled_amount": settled,
            "cancelled_amount": cancelled,
            "entry_count": entry_count,
            "currency": "NPR",
        }
        serializer = EarningsSummarySerializer(data=data)
        serializer.is_valid(raise_exception=True)
        return Response(serializer.validated_data, status=status.HTTP_200_OK)


class VendorLedgerListView(generics.ListAPIView):
    serializer_class = PayoutLedgerSerializer
    permission_classes = [permissions.IsAuthenticated, IsVendor]

    def get_queryset(self):
        profile = _get_vendor_profile_or_none(self.request)
        if profile is None:
            return PayoutLedger.objects.none()

        qs = (
            PayoutLedger.objects.filter(vendor=profile)
            .select_related("booking", "booking__package")
            .order_by("-created_at")
        )
        params = self.request.query_params

        status_param = params.get("status")
        if status_param:
            qs = qs.filter(status=status_param.upper())
        from_param = params.get("from")
        if from_param:
            qs = qs.filter(created_at__date__gte=from_param)

        to_param = params.get("to")
        if to_param:
            qs = qs.filter(created_at__date__lte=to_param)
        return qs


class AdminCommissionRuleListCreateView(generics.ListCreateAPIView):
    serializer_class = CommissionRuleSerializer
    permission_classes = [permissions.IsAuthenticated, IsAdmin]

    def get_queryset(self):
        qs = CommissionRule.objects.select_related("vendor").order_by(
            "-is_active", "applies_to", "-created_at"
        )
        params = self.request.query_params

        applies_to = params.get("applies_to")
        if applies_to:
            qs = qs.filter(applies_to=applies_to.upper())

        vendor_param = params.get("vendor")
        if vendor_param:
            qs = qs.filter(vendor_id=vendor_param)

        is_active_param = params.get("is_active")
        if is_active_param is not None:
            is_active_param = is_active_param.lower()
            if is_active_param in ("true", "1", "yes"):
                qs = qs.filter(is_active=True)
            elif is_active_param in ("false", "0", "no"):
                qs = qs.filter(is_active=False)

        return qs


class AdminCommissionRuleDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = CommissionRuleSerializer
    permission_classes = [permissions.IsAuthenticated, IsAdmin]

    lookup_field = "id"

    def get_queryset(self):
        return CommissionRule.objects.select_related("vendor")

    def destroy(self, request, *args, **kwargs):
        rule = self.get_object()
        if not rule.is_active:
            return Response(
                {"detail": "Rule is already inactive."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        rule.is_acitve = False
        rule.save(update_fields=["is_acitve", "updated_at"])
        return Response(status=status.HTTP_204_NO_CONTENT)


class VendorPayoutListCreateView(generics.ListCreateAPIView):
    permission_classes = [permissions.IsAuthenticated, IsVendor]

    def get_serializer_class(self):
        if self.request.method == "POST":
            return PayoutCreateSerializer
        return PayoutListSerializer

    def get_queryset(self):
        profile = _get_vendor_profile_or_none(self.request)
        if profile is None:
            return Payout.objects.none()

        qs = (
            Payout.objects.filter(vendor=profile)
            .select_related("vendor", "approved_by")
            .prefetch_related("ledger_entries")
            .order_by("-created_at")
        )
        status_param = self.request.query_params.get("status")

        if status_param:
            qs = qs.filter(status=status_param.upper())
        return qs

    def create(self, request, *args, **kwargs):
        profile = _get_vendor_profile_or_none(request)
        if profile is None:
            return Response(
                {"detail": "You must have a vendor profile to request payouts."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        payload = PayoutCreateSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        method = payload.validated_data["method"]
        notes = payload.validated_data.get("notes", "")

        active_payouts = Payout.objects.filter(
            vendor=profile,
            status__in=[PayoutStatus.PENDING, PayoutStatus.PROCESSING],
        ).first()
        if active_payouts:
            return Response(
                {
                    "detail": f"You already have a {active_payouts} payout. {active_payouts.payout_number}. Wait for it to complete before requesting another."
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        pending_ledger = PayoutLedger.objects.filter(
            vendor=profile,
            status=LedgerStatus.PENDING,
            payout__isnull=True,
        )
        total = pending_ledger.aggregate(total=Sum("net_amount"))["total"] or Decimal(
            "0.00"
        )

        if total <= Decimal("0.00"):
            return Response(
                {"decimal": "You have no pending earnigns to withdraw"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        min_amount = Decimal(str(settings.MIN_PAYOUT_AMOUNT))
        if total < min_amount:
            return Response(
                {
                    "detail": f"Minimum payout is Rs.{min_amount}. You have Rs.{total} pending."
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():
            payout = Payout.objects.create(
                vendor=profile,
                total_amount=total,
                method=method,
                notes=notes,
                status=PayoutStatus.PENDING,
            )
            pending_ledger.update(payout=payout)

        return Response(
            PayoutSerializer(payout, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )


class VendorPayoutDetailView(generics.RetrieveAPIView):
    serializer_class = PayoutSerializer
    permission_classes = [permissions.IsAuthenticated, IsVendor]
    lookup_field = "payout_number"

    def get_queryset(self):
        profile = _get_vendor_profile_or_none(self.request)
        if profile is None:
            return Payout.objects.none()
        return (
            Payout.objects.filter(vendor=profile)
            .select_related("vendor", "approved_by")
            .prefetch_related("ledger_entries")
        )


class AdminPayoutListCreateView(generics.ListAPIView):
    serializer_class = PayoutListSerializer
    permission_classes = [permissions.IsAuthenticated, IsAdmin]

    def get_queryset(self):
        qs = (
            Payout.objects.select_related("vendor", "approved_by")
            .prefetch_related("ledger_entries")
            .order_by("-created_at")
        )
        params = self.request.query_params

        status_param = params.get("status")
        if status_param:
            qs = qs.filter(status=status_param.upper())

        vendor_param = params.get("vendor")
        if vendor_param:
            qs = qs.filter(vendor_id=vendor_param)

        method_param = params.get("method")
        if method_param:
            qs = qs.filter(method=method_param.upper())

        from_param = params.get("from")
        if from_param:
            qs = qs.filter(created_at__date__gte=from_param)

        to_param = params.get("to")
        if to_param:
            qs = qs.filter(created_at__date__lte=to_param)

        return qs


class AdminPayoutDetailView(generics.RetrieveAPIView):
    serializer_class = PayoutSerializer
    permission_classes = [permissions.IsAuthenticated, IsAdmin]
    lookup_field = "payout_number"

    def get_queryset(self):
        return Payout.objects.select_related("vendor", "approved_by").prefetch_related(
            "ledger_entries"
        )


class AdminPayoutCreateView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsAdmin]

    def post(self, request):
        vendor_id = request.data.get("vendor_id")
        method = request.data.get("method")
        ledger_ids = request.data.get("ledger_ids", [])
        notes = request.data.get("notes", "")

        if not vendor_id:
            return Response(
                {"detail": "vendor_id is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if method not in PayoutMethod.values:
            return Response(
                {"detail": f"method must be one of {list(PayoutMethod.values)}."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if not ledger_ids or not isinstance(ledger_ids, list):
            return Response(
                {"detail": "ledger_ids must be a non-empty list."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        from apps.vendors.models import VendorProfile

        try:
            vendor = VendorProfile.objects.get(pk=vendor_id)
        except VendorProfile.DoesNotExist:
            return Response(
                {"detail": "Vendor not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        with transaction.atomic():
            ledger_qs = PayoutLedger.objects.select_for_update().filter(
                id__in=ledger_ids,
                vendor=vendor,
                status=LedgerStatus.PENDING,
                payout__isnull=True,
            )
            entries = list(ledger_qs)
            if not entries:
                return Response(
                    {
                        "detail": "No valid PENDING ledger entries found for this vendor."
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            total = sum((e.net_amount for e in entries), Decimal("0.00"))
            if total <= Decimal("0.00"):
                return Response(
                    {"detail": "Selected ledger entries have zero net amount."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            payout = Payout.objects.create(
                vendor=vendor,
                total_amount=total,
                method=method,
                notes=notes,
                status=PayoutStatus.PENDING,
            )
            PayoutLedger.objects.filter(id__in=[e.id for e in entries]).update(
                payout=payout
            )

        return Response(
            PayoutSerializer(payout, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )


def _get_locked_payout(payout_number):
    """
    Fetch a payout with row lock for state transitions.
    Returns (payout, None) or (None, error_response).
    """
    try:
        payout = (
            Payout.objects.select_for_update()
            .select_related("vendor")
            .get(payout_number=payout_number)
        )
    except Payout.DoesNotExist:
        return None, Response(
            {"detail": "Payout not found."},
            status=status.HTTP_404_NOT_FOUND,
        )
    return payout, None


class AdminPayoutApproveView(APIView):

    permission_classes = [permissions.IsAuthenticated, IsAdmin]

    def post(self, request, payout_number):
        with transaction.atomic():
            payout, err = _get_locked_payout(payout_number)
            if err:
                return err

            if payout.status != PayoutStatus.PENDING:
                return Response(
                    {
                        "detail": f"Only PENDING payouts can be approved. "
                        f"Current status: {payout.status}."
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            payout.status = PayoutStatus.PROCESSING
            payout.approved_by = request.user
            payout.approved_at = timezone.now()
            payout.save(
                update_fields=[
                    "status",
                    "approved_by",
                    "approved_at",
                    "updated_at",
                ]
            )

        return Response(
            PayoutSerializer(payout, context={"request": request}).data,
            status=status.HTTP_200_OK,
        )


class AdminPayoutSettleView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsAdmin]

    def post(self, request, payout_number):
        payload = PayoutSettleSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        reference = payload.validated_data["reference_number"]
        notes = payload.validated_data.get("notes", "")

        with transaction.atomic():
            payout, err = _get_locked_payout(payout_number)
            if err:
                return err

            if payout.status != PayoutStatus.PROCESSING:
                return Response(
                    {
                        "detail": f"Only PROCESSING payouts can be settled. "
                        f"Current status: {payout.status}."
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            now = timezone.now()
            payout.status = PayoutStatus.SETTLED
            payout.reference_number = reference
            payout.settled_at = now
            if notes:
                payout.notes = (
                    (payout.notes + "\n" + notes).strip() if payout.notes else notes
                )
            payout.save(
                update_fields=[
                    "status",
                    "reference_number",
                    "settled_at",
                    "notes",
                    "updated_at",
                ]
            )

            # Flip linked ledger entries to SETTLED
            PayoutLedger.objects.filter(payout=payout).update(
                status=LedgerStatus.SETTLED,
                settled_at=now,
                updated_at=now,
            )

        return Response(
            PayoutSerializer(payout, context={"request": request}).data,
            status=status.HTTP_200_OK,
        )


class AdminPayoutFailView(APIView):

    permission_classes = [permissions.IsAuthenticated, IsAdmin]

    def post(self, request, payout_number):
        payload = PayoutFailSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        reason = payload.validated_data["reason"]

        with transaction.atomic():
            payout, err = _get_locked_payout(payout_number)
            if err:
                return err

            if payout.status != PayoutStatus.PROCESSING:
                return Response(
                    {
                        "detail": f"Only PROCESSING payouts can be failed. "
                        f"Current status: {payout.status}."
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            # Unlink ledger entries so they can be included in a new payout
            PayoutLedger.objects.filter(payout=payout).update(
                payout=None,
                updated_at=timezone.now(),
            )

            payout.status = PayoutStatus.FAILED
            payout.failed_reason = reason
            payout.save(
                update_fields=[
                    "status",
                    "failed_reason",
                    "updated_at",
                ]
            )
            _notify_payout_status_change(payout, "FAILED", reason=reason)

        return Response(
            PayoutSerializer(payout, context={"request": request}).data,
            status=status.HTTP_200_OK,
        )
