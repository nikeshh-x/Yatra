from decimal import Decimal
from django.db.models import Count, Q, Sum
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from common.permissions import IsVendor, IsAdmin

from apps.payouts.models import (
    CommissionRule,
    LedgerStatus,
    Payout,
    PayoutLedger,
    PayoutStatus,
)
from django.conf import settings
from django.db import transaction
from django.db.models import Sum

from apps.payouts.api.serializers import (
    CommissionRuleSerializer,
    EarningsSummarySerializer,
    PayoutCreateSerializer,
    PayoutListSerializer,
    PayoutSerializer,
    PayoutLedgerSerializer,
    CommissionRuleSerializer,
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
