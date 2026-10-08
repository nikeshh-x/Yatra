from django.db import models
from apps.accounts.models import User, UserRole
from apps.locations.models import District
import uuid
from django.core.validators import MinValueValidator, MaxValueValidator


class VendorType(models.TextChoices):
    HOTEL = "HOTEL", "Hotel"
    TRAVEL_AGENCY = "TRAVEL_AGENCY", "Travel Agency"
    TOUR_OPERATOR = "TOUR_OPERATOR", "Tour Operator"
    HOMESTAY = "HOMESTAY", "Homestay"
    GUIDE = "GUIDE", "Guide"
    OTHER = "OTHER", "Other"


class VerificationStatus(models.TextChoices):
    PENDING = "PENDING", "Pending"
    APPROVED = "APPROVED", "Approved"
    REJECTED = "REJECTED", "Rejected"
    SUSPENDED = "SUSPENDED", "Suspended"


class DocumentType(models.TextChoices):
    LICENSE = "LICENSE", "Business License"
    CITIZENSHIP = "CITIZENSHIP", "Citizenship"
    PAN = "PAN", "PAN Card"
    REGISTRATION = "REGISTRATION", "Company Registration"
    OTHER = "OTHER", "Other"


class DocumentStatus(models.TextChoices):
    PENDING = "PENDING", "Pending"
    APPROVED = "APPROVED", "Approved"
    REJECTED = "REJECTED", "Rejected"


class VendorProfile(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.OneToOneField(
        User, on_delete=models.CASCADE,limit_choices_to={'role': UserRole.VENDOR}, related_name="vendor_profile"
    )
    business_name = models.CharField(max_length=255)
    vendor_type = models.CharField(
        max_length=20, choices=VendorType.choices, default=VendorType.OTHER
    )
    license_number = models.CharField(max_length=20, blank=True)
    pan_number = models.CharField(max_length=20, blank=True)
    address = models.TextField(blank=True)
    district = models.ForeignKey(
        District,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="vendors",
        help_text="Primary operating district.",
    )
    contact_person = models.CharField(max_length=100, blank=True)
    contact_phone = models.CharField(max_length=15, blank=True)
    verification_status = models.CharField(
        max_length=15,
        choices=VerificationStatus.choices,
        default=VerificationStatus.PENDING,
    )
    rejection_reason = models.TextField(blank=True)
    commission_rate = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
    )
    verified_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        limit_choices_to={'role': UserRole.ADMIN},
        null=True,
        blank=True,
        related_name="verified_vendors",
    )
    verified_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "vendor_profiles"
        ordering = ["-created_at"]
        verbose_name = "Vendor Profile"
        verbose_name_plural = "Vendor Profiles"

    def __str__(self):
        return f"{self.business_name} ({self.verification_status})"

    @property
    def is_approved(self):
        return self.verification_status == VerificationStatus.APPROVED

    @property
    def can_create_packages(self):
        return self.verification_status == VerificationStatus.APPROVED


def vendor_doc_upload_path(instance, filename):
    """
    Store uploaded docs under media/vendor_docs/<vendor_id>/<filename>.
    Keeps files namespaced per vendor — easier cleanup and auditing.
    """
    return f"vendor_docs/{instance.vendor_id}/{filename}"


class VerificationDocument(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    vendor = models.ForeignKey(
        VendorProfile, on_delete=models.CASCADE, related_name="documents"
    )
    doc_type = models.CharField(max_length=25, choices=DocumentType.choices)
    file = models.FileField(upload_to=vendor_doc_upload_path)
    status = models.CharField(
        max_length=20, choices=DocumentStatus.choices, default=DocumentStatus.PENDING
    )
    notes = models.TextField(blank=True, null=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    reviewed_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        limit_choices_to={'role': UserRole.ADMIN},
        null=True,
        blank=True,
        related_name="reviewed_documents",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "vendor_documents"
        ordering = ["-uploaded_at"]
        verbose_name = "Verification Document"
        verbose_name_plural = "Verification Documents"

    def __str__(self):
        return f"{self.vendor.business_name} — {self.get_doc_type_display()}"
