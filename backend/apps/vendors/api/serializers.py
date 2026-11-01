from rest_framework import serializers
from apps.vendors.models import (
    VendorProfile,
    VerificationDocument,
    DocumentType,
    VendorType,
)
from django.contrib.auth import get_user_model
from apps.locations.models import District
from apps.locations.api.serializers import DistrictSlimSerializer

User = get_user_model()

# For file upload
MAX_DOC_SIZE_BYTES = 10 * 1024 * 1024  # 10 MB
ALLOWED_DOC_EXTENSIONS = {"pdf", "jpg", "jpeg", "png"}


# Compact vendor summary used inside other apps responses.
class VendorSlimSerializer(serializers.ModelSerializer):
    class Meta:
        model = VendorProfile
        fields = [
            "id",
            "business_type",
            "vendor_type",
            "verification_status",
        ]


# Minimal User info embedded in vendot responses
class UserSlimSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(read_only=True)

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "phone_number",
            "full_name",
            "role",
        ]


class VendorProfileSerializer(serializers.ModelSerializer):
    user = UserSlimSerializer(read_only=True)
    district = DistrictSlimSerializer(read_only=True)
    vendor_type_display = serializers.CharField(
        source="get_vendor_type_display", read_only=True
    )
    verification_status_display = serializers.CharField(
        source="get_verification_status_display", read_only=True
    )
    document_count = serializers.SerializerMethodField()

    class Meta:
        model = VendorProfile
        fields = [
            "id",
            "user",
            "business_name",
            "vendor_type",
            "vendor_type_display",
            "license_number",
            "pan_number",
            "address",
            "district",
            "contact_person",
            "contact_phone",
            "verification_status",
            "verification_status_display",
            "rejection_reason",
            "commission_rate",
            "verified_at",
            "document_count",
            "created_at",
            "updated_at",
        ]

        read_only_fields = fields

    def get_document_count(self, obj):
        return obj.documents.count()


class VendorProfileCreateSerializer(serializers.ModelSerializer):
    district = serializers.PrimaryKeyRelatedField(
        queryset=District.objects.filter(is_active=True),
        required=False,
        allow_null=True,
    )

    class Meta:
        model = VendorProfile
        fields = [
            "business_name",
            "vendor_type",
            "license_number",
            "pan_number",
            "address",
            "district",
            "contact_person",
            "contact_phone",
        ]

    def validate_business_name(self, value):
        value = value.strip()
        if len(value) < 2:
            raise serializers.ValidationError("Business name is too short")
        return value

    def validate_contact_phone(self, value):
        if not value:
            return value
        value = value.strip()
        if not value.isdigit():
            raise serializers.ValidationError("Phone number must contain only digits")
        if not (10 <= len(value) <= 15):
            raise serializers.ValidationError("Phone number must be 10 to 15 digits")
        return value

    def validate(self, attrs):
        request = self.context.get("request")
        if request and VendorProfile.objects.filter(user=request.user).exists():
            raise serializers.ValidationError("You already have a vendor profile.")
        return attrs

    def create(self, validated_data):
        request = self.context["request"]
        return VendorProfile.objects.create(user=request.user, **validated_data)


class VendorProfileUpdateSerializer(serializers.ModelSerializer):
    district = serializers.PrimaryKeyRelatedField(
        queryset=District.objects.filter(is_active=True),
        required=False,
        allow_null=True,
    )

    class Meta:
        model = VendorProfile
        fields = [
            "business_name",
            "vendor_type",
            "license_number",
            "pan_number",
            "address",
            "district",
            "contact_person",
            "contact_phone",
        ]

    def validate_contact_phone(self, value):
        if not value:
            return value
        value = value.strip()
        if not value.isdigit():
            raise serializers.ValidationError("Phone number must contain only digits")
        if not (10 <= len(value) <= 15):
            raise serializers.ValidationError("Phone number must be 10 to 15 digits")
        return value


class VendorAdminSerializer(serializers.ModelSerializer):
    user = UserSlimSerializer(read_only=True)
    district = DistrictSlimSerializer(read_only=True)
    verified_by = UserSlimSerializer(read_only=True)
    documents = serializers.SerializerMethodField()

    class Meta:
        model = VendorProfile
        fields = [
            "id",
            "user",
            # "business_type", Error aai rha xa...
            "vendor_type",
            "license_number",
            "pan_number",
            "address",
            "district",
            "contact_person",
            "contact_phone",
            "verification_status",
            "rejection_reason",
            "commission_rate",
            "verified_by",
            "verified_at",
            "documents",
            "created_at",
            "updated_at",
        ]

    def get_documents(self, obj):
        return [
            {
                "id": str(d.id),
                "doc_type": d.doc_type,
                "status": d.status,
                "file": d.file.url if d.file else None,
                "uploaded_at": d.uploaded_at,
            }
            for d in obj.documents.all()
        ]


class VerificationDocumentSerializer(serializers.ModelSerializer):
    doc_type_display = serializers.CharField(
        source="get_doc_type_display", read_only=True
    )
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    file_url = serializers.SerializerMethodField()

    class Meta:
        model = VerificationDocument
        fields = [
            "id",
            "doc_type",
            "doc_type_display",
            "file",
            "file_url",
            "status",
            "status_display",
            "notes",
            "uploaded_at",
            "reviewed_at",
        ]

        read_only_fields = [
            "id",
            "status",
            "notes",
            "uploaded_at",
            "reviewed_at",
        ]

    def get_file_url(self, obj):
        if not obj.file:
            return None
        request = self.context.get("request")
        url = obj.file.url
        return request.build_absolute_uri(url) if request else url

    def validate_doc_type(self, value):
        if value not in DocumentType.values:
            raise serializers.ValidationError("Invalid document type.")
        return value

    def validate_file(self, value):
        if value.size > MAX_DOC_SIZE_BYTES:
            raise serializers.ValidationError(
                f"File too large. Maximum is "
                f"{MAX_DOC_SIZE_BYTES // (1024*1024)} MB."
            )
        name = value.name.lower()
        ext = name.rsplit(".", 1)[-1] if "." in name else ""
        if ext not in ALLOWED_DOC_EXTENSIONS:
            raise serializers.ValidationError(
                f"Unsupported file type '.{ext}'."
                f"Allowed: {', '.join(sorted(ALLOWED_DOC_EXTENSIONS))}."
            )
        return value


class VendorRejectSerializer(serializers.Serializer):
    reason = serializers.CharField(required=True, allow_blank=False, max_length=1000)

class VendorSuspendSerializer(serializers.Serializer):
    reason = serializers.CharField(required=True, allow_blank=False, max_length=1000)

