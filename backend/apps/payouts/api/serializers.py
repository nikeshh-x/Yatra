from rest_framework import serializers

from apps.vendors.models import VendorProfile
from apps.bookings.models import Booking
from apps.vendors.api.serializers import UserSlimSerializer, VendorSlimSerializer
from apps.payouts.models import (
    CommissionRule,
    CommissionRuleTarget,
    LedgerStatus,
    Payout,
    PayoutLedger,
    PayoutMethod,
    PayoutStatus,
)


class CommissionRuleSerializer(serializers.ModelSerializer):

    applies_to_display = serializers.CharField(
        source="get_applies_to_display", read_only=True
    )
    vendor = VendorSlimSerializer(read_only=True)
    vendor_id = serializers.PrimaryKeyRelatedField(
        queryset=VendorProfile.objects.all(),
        write_only=True,
        required=False,
        allow_null=True,
        source="vendor",
    )

    class Meta:
        model = CommissionRule
        fields = (
            "id",
            "applies_to",
            "applies_to_display",
            "vendor",
            "vendor_id",
            "percentage",
            "is_active",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")

    def validate(self, attrs):
        applies_to = attrs.get(
            "applies_to",
            getattr(self.instance, "applies_to", None),
        )
        vendor = attrs.get(
            "vendor",
            getattr(self.instance, "vendor", None),
        )

        if applies_to == CommissionRuleTarget.GLOBAL:
            if vendor is not None:
                raise serializers.ValidationError(
                    {"vendor_id": "Must be empty when applies_to is GLOBAL."}
                )
        elif applies_to == CommissionRuleTarget.VENDOR:
            if vendor is None:
                raise serializers.ValidationError(
                    {"vendor_id": "Required when applies_to is VENDOR."}
                )

        return attrs


class PayoutLedgerSerializer(serializers.ModelSerializer):

    booking_number = serializers.CharField(
        source="booking.booking_number", read_only=True
    )
    package_title = serializers.CharField(
        source="booking.package.title", read_only=True
    )
    status_display = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = PayoutLedger
        fields = (
            "id",
            "booking_number",
            "package_title",
            "gross_amount",
            "commission_rate",
            "commission_amount",
            "net_amount",
            "status",
            "status_display",
            "settled_at",
            "notes",
            "created_at",
        )
        read_only_fields = fields


class EarningsSummarySerializer(serializers.Serializer):
    """
    Vendor earnings dashboard response.
    The view computes the dict; this serializer exists for Swagger docs.
    """

    total_earned = serializers.DecimalField(max_digits=14, decimal_places=2)
    pending_amount = serializers.DecimalField(max_digits=14, decimal_places=2)
    approved_amount = serializers.DecimalField(max_digits=14, decimal_places=2)
    settled_amount = serializers.DecimalField(max_digits=14, decimal_places=2)
    cancelled_amount = serializers.DecimalField(max_digits=14, decimal_places=2)
    entry_count = serializers.DictField(child=serializers.IntegerField())
    currency = serializers.CharField(default="NPR")


class PayoutLedgerMiniSerializer(serializers.ModelSerializer):
    """
    Tiny ledger snapshot inside a Payout response.
    """

    booking_number = serializers.CharField(
        source="booking.booking_number", read_only=True
    )

    class Meta:
        model = PayoutLedger
        fields = (
            "id",
            "booking_number",
            "gross_amount",
            "commission_amount",
            "net_amount",
            "status",
        )
        read_only_fields = fields


class PayoutSerializer(serializers.ModelSerializer):
    """
    Full payout detail — used by both vendor and admin.
    """

    vendor = VendorSlimSerializer(read_only=True)
    approved_by = UserSlimSerializer(read_only=True)
    status_display = serializers.CharField(
        source="get_status_display", read_only=True
    )
    method_display = serializers.CharField(
        source="get_method_display", read_only=True
    )
    ledger_entries = PayoutLedgerMiniSerializer(many=True, read_only=True)
    entry_count = serializers.SerializerMethodField()

    class Meta:
        model = Payout
        fields = (
            "id",
            "payout_number",
            "vendor",
            "total_amount",
            "method",
            "method_display",
            "reference_number",
            "status",
            "status_display",
            "approved_by",
            "approved_at",
            "settled_at",
            "failed_reason",
            "notes",
            "ledger_entries",
            "entry_count",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields

    def get_entry_count(self, obj):
        return obj.ledger_entries.count()


class PayoutListSerializer(serializers.ModelSerializer):
    """
    Compact payout row for vendor / admin list views.
    """

    vendor_business_name = serializers.CharField(
        source="vendor.business_name", read_only=True
    )
    status_display = serializers.CharField(
        source="get_status_display", read_only=True
    )
    method_display = serializers.CharField(
        source="get_method_display", read_only=True
    )
    entry_count = serializers.SerializerMethodField()

    class Meta:
        model = Payout
        fields = (
            "id",
            "payout_number",
            "vendor_business_name",
            "total_amount",
            "method",
            "method_display",
            "status",
            "status_display",
            "entry_count",
            "created_at",
            "settled_at",
        )
        read_only_fields = fields

    def get_entry_count(self, obj):
        return obj.ledger_entries.count()


class PayoutCreateSerializer(serializers.Serializer):
    """
    Vendor requests a payout.

    - total_amount is computed from PENDING ledger sum (not client-supplied)
    - Validates minimum payout and "no double-dip" rules
    """

    method = serializers.ChoiceField(
        choices=PayoutMethod.choices,
        required=True,
    )
    notes = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        max_length=1000,
    )


class PayoutSettleSerializer(serializers.Serializer):
    """
    Admin marks a PROCESSING payout as SETTLED with a reference.
    """

    reference_number = serializers.CharField(
        required=True,
        allow_blank=False,
        max_length=120,
        help_text="Bank / Khalti transaction reference.",
    )
    notes = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        max_length=1000,
    )


class PayoutFailSerializer(serializers.Serializer):
    """
    Admin marks a PROCESSING payout as FAILED with a reason.
    """

    reason = serializers.CharField(
        required=True,
        allow_blank=False,
        max_length=1000,
    )