from rest_framework import serializers
from apps.packages.models import Package, PackageImage, PackageCategory
from apps.locations.api.serializers import (
    DistrictSlimSerializer,
    ProvinceSlimSerializer,
)
from apps.locations.models import TourismZone
from apps.vendors.api.serializers import VendorSlimSerializer

MAX_IMAGE_SIZE_BYTES = 5 * 1024 * 1024
ALLOWED_IMAGE_EXTENSIONS = {"jpg", "jpeg", "png", "webp"}


class TourismZoneSlimSerializer(serializers.ModelSerializer):
    class Meta:
        model = TourismZone
        fields = ("id", "name", "code")


class PackageImageSerializer(serializers.ModelSerializer):
    image_url = serializers.SerializerMethodField()

    class Meta:
        model = PackageImage
        fields = (
            "id",
            "image",
            "image_url",
            "is_primary",
            "uploaded_at",
        )
        read_only_fields = ("id", "image_url", "uploaded_at")

    def get_image_url(self, obj):
        if not obj.image:
            return None
        request = self.context.get("request")
        url = obj.image.url
        return request.build_absolute_uri(url) if request else url

    def validate_image(self, value):
        if value.size > MAX_IMAGE_SIZE_BYTES:
            raise serializers.ValidationError(
                f"Image too large. Maximum size is "
                f"{MAX_IMAGE_SIZE_BYTES // (1024*1024)}MB."
            )
        name = value.name.lower()
        ext = name.rsplit(".", 1)[-1] if "." in name else ""
        if ext not in ALLOWED_IMAGE_EXTENSIONS:
            raise serializers.ValidationError(
                f"Unsupported image type '.{ext}'."
                f"Allowed: {', '.join(sorted(ALLOWED_IMAGE_EXTENSIONS))}."
            )
        return value


class PackageListSerializer(serializers.ModelSerializer):
    category_display = serializers.CharField(
        source="get_category_display", read_only=True
    )
    zone = TourismZoneSlimSerializer(read_only=True)
    vendor = VendorSlimSerializer(read_only=True)
    primary_image = serializers.SerializerMethodField()

    class Meta:
        model = Package
        fields = (
            "id",
            "title",
            "slug",
            "category",
            "category_display",
            "zone",
            "vendor",
            "price",
            "duration_days",
            "max_people",
            "primary_image",
            "is_active",
        )

    def get_primary_image(self, obj):
        img = obj.primary_image
        if not img or not img.image:
            return None
        request = self.context.get("request")
        url = img.image.url
        return request.build_absolute_uri(url) if request else url


class PackageDetailSerializer(serializers.ModelSerializer):
    category_display = serializers.CharField(
        source="get_category_serializer", read_only=True
    )
    zone = TourismZoneSlimSerializer(read_only=True)
    vendor = VendorSlimSerializer(read_only=True)
    images = PackageImageSerializer(many=True, read_only=True)

    class Meta:
        model = Package
        fields = (
            "id",
            "title",
            "slug",
            "category",
            "category_display",
            "zone",
            "vendor",
            "description",
            "price",
            "duration_days",
            "max_people",
            "images",
            "is_active",
            "created_at",
            "updated_at",
        )


class PackageCreateSerializer(serializers.ModelSerializer):
    zone = serializers.PrimaryKeyRelatedField(
        queryset=TourismZone.objects.filter(is_active=True)
    )

    class Meta:
        model = Package
        fields = (
            "title",
            "category",
            "zone",
            "description",
            "price",
            "duration_days",
            "max_people",
            "is_active",
        )

    def validate_title(self, value):
        value = value.strip()
        if len(value) < 5:
            raise serializers.ValidationError("Title must be at least 5 characters.")
        return value

    def validate_category(self, value):
        if value not in PackageCategory.values:
            raise serializers.ValidationError("Invalid category.")
        return value

    def validate_price(self, value):
        if value <= 0:
            raise serializers.ValidationError("Price must be greater then zero.")
        return value

    def create(self, validated_data):
        request = self.context["request"]
        vendor = request.user.vendor_profile
        return Package.objects.create(vendor=vendor, **validated_data)


class PackageUpdateSerializer(serializers.ModelSerializer):
    zone = serializers.PrimaryKeyRelatedField(
        queryset=TourismZone.objects.filter(is_active=True), required=False
    )
    class Meta:
        model = Package
        fields = (
            "title",
            "category",
            "zone",
            "description",
            "price",
            "duration_days",
            "max_people",
            "is_active",
        )

    def validate_price(self, value):
        if value <= 0:
            raise serializers.ValidationError("Price must be greater then zero.")
        return value


class PackageSlimSerializer(serializers.ModelSerializer):
    primary_image = serializers.SerializerMethodField()

    class Meta:
        model = Package
        fields = ("id", "title", "slug", "price", "primary_image")

    def get_primary_image(self, obj):
        img = obj.primary_image
        if not img or not img.image:
            return None
        request = self.context.get('request')
        url = img.image.url
        return request.build_absolute_uri(url) if request else url
