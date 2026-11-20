from rest_framework import serializers
from apps.bookings.api.serializers import BookingSlimSerializer
from apps.vendors.api.serializers import UserSlimSerializer

from ..models import Payment


class PaymentInitiateSerializer(serializers.Serializer):
    booking_number = serializers.CharField(
        max_length=24,
        help_text="The booking number to pay for (e.g. YAT-BK-20261120-0001)",
    )


class PaymentSerializer(serializers.ModelSerializer):
    booking = BookingSlimSerializer(read_only=True)
    tourist = UserSlimSerializer(read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    provider_display = serializers.CharField(
        source="get_provider_display", read_only=True
    )

    class Meta:
        model = Payment
        fields = (
            "id",
            "payment_number",
            "tourist",
            "booking",
            "provider",
            "provider_display",
            "transaction_id",
            "amount",
            "currency",
            "status",
            "status_display",
            "payment_method",
            "initiated_at",
            "completed_at",
            "failed_at",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


class PaymentInitiateResponseSerializer(serializers.Serializer):
    payment_number = serializers.CharField()
    pidx = serializers.CharField()
    payment_url = serializers.URLField()
    expires_at = serializers.CharField(allow_null=True)
    expires_in = serializers.IntegerField(allow_null=True)
    amount = serializers.DecimalField(max_digits=12, decimal_places=2)
    status = serializers.CharField()