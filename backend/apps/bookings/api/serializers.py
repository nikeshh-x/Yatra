from datetime import date as date_cls
from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework import serializers
from apps.packages.models import Package
from apps.packages.api.serializers import PackageSlimSerializer
from apps.vendors.api.serializers import VendorSlimSerializer, UserSlimSerializer

from apps.bookings.models import BookingStatus, Booking

User = get_user_model()


class BookingCreateSerializer(serializers.Serializer):
    package = serializers.PrimaryKeyRelatedField(
        queryset=Package.objects.filter(is_active=True),
        help_text="UUID of the package being booked",
    )
    start_date = serializers.DateField()
    people = serializers.IntegerField(min_value=1)
    notes = serializers.CharField(required=False, allow_blank=True, default="")

    def validate_start_date(self, value):
        if value < date_cls.today():
            raise serializers.ValidationError("Start date cannot be in the past.")
        return value

    def validate(self, attrs):
        package = attrs["package"]
        people = attrs["people"]
        request = self.context.get("request")
        user = getattr(request, "user", None)

        vendor = package.vendor
        if vendor.verification_status != "APPROVED":
            raise serializers.ValidationError(
                {"package": "This vendor is not currently accepting bookings"}
            )
        if user and vendor.user_id == user.id:
            raise serializers.ValidationError(
                {"package": "You cannot book your own package."}
            )
        if people > package.max_people:
            raise serializers.ValidationError(
                {
                    "people": f"This package allows a maximum of {package.max_people} people."
                }
            )
        return attrs

    def create(self, validated_data):
        package = validated_data["package"]
        people = validated_data["people"]
        request = self.context["request"]

        from decimal import Decimal

        total_price = (package.price * Decimal(people)).quantize(Decimal("0.01"))
        return Booking.objects.create(
            tourist=request.user,
            package=package,
            vendor=package.vendor,
            start_date=self.validated_data["start_date"],
            people=people,
            total_price=total_price,
            notes=validated_data.get("notes", ""),
            status=BookingStatus.PENDING,
        )


class BookingReadSerializer(serializers.ModelSerializer):
    tourist = UserSlimSerializer(read_only=True)
    package = PackageSlimSerializer(read_only=True)
    vendor = VendorSlimSerializer(read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = Booking
        fields = (
            "id",
            "booking_number",
            "tourist",
            "package",
            "vendor",
            "start_date",
            "people",
            "total_price",
            "status",
            "status_display",
            "notes",
            "created_at",
            "updated_at",
        )


class BookingListSerializer(serializers.ModelSerializer):
    package_title = serializers.CharField(source="package.title", read_only=True)
    package_slug = serializers.CharField(source="package.slug", read_only=True)
    vendor_name = serializers.CharField(source="vendor.business_name", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = Booking
        fields = (
            "id",
            "booking_number",
            "package_title",
            "package_slug",
            "vendor_name",
            "start_date",
            "people",
            "total_price",
            "status",
            "status_display",
            "created_at",
        )


class BookingSlimSerializer(serializers.ModelSerializer):
    package_title = serializers.CharField(source="package.title", read_only=True)

    class Meta:
        model = Booking
        fields = (
            "id",
            "booking_number",
            "package_title",
            "total_price",
            "status",
        )

class BookingCancelSerializer(serializers.Serializer):
    reason = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=500,
        default="",
    )