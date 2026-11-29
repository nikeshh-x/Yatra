from rest_framework import serializers

from apps.vendors.models import VendorProfile
from apps.vendors.api.serializers import VendorSlimSerializer

from ..models import CommissionRule, CommissionRuleTarget, PayoutLedger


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
                raise serializers.ValidationError({
                    "vendor_id": "Must be empty when applies_to is GLOBAL."
                })
        elif applies_to == CommissionRuleTarget.VENDOR:
            if vendor is None:
                raise serializers.ValidationError({
                    "vendor_id": "Required when applies_to is VENDOR."
                })

        return attrs



class PayoutLedgerSerializer(serializers.ModelSerializer):

    booking_number = serializers.CharField(
        source="booking.booking_number", read_only=True
    )
    package_title = serializers.CharField(
        source="booking.package.title", read_only=True
    )
    status_display = serializers.CharField(
        source="get_status_display", read_only=True
    )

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