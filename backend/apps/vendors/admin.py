from django.contrib import admin
from django.utils import timezone
from .models import (
    DocumentStatus,
    VendorProfile,
    VerificationDocument,
    VerificationStatus,
)


class VerificationDocumentInline(admin.TabularInline):
    model = VerificationDocument
    extra = 0
    fields = ["doc_type", "file", "status", "uploaded_at", "reviewed_by", "reviewed_at"]
    readonly_fields = ["uploaded_at", "reviewed_by", "reviewed_at"]
    show_change_link = True


@admin.action(description="Approve selected vendors")
def approve_vendors(modeladmin, request, queryset):
    queryset.update(
        verification_status=VerificationStatus.APPROVED,
        verified_by=request.user,
        verified_at=timezone.now(),
        rejection_reason="",
    )


@admin.action(description="Reject selected vendors")
def reject_vendors(modeladmin, request, queryset):
    queryset.update(
        verification_status=VerificationStatus.REJECTED,
        verified_by=request.user,
        verified_at=timezone.now(),
    )


@admin.action(description="Suspend selected vendors")
def suspend_vendors(modeladmin, request, queryset):
    queryset.update(
        verification_status=VerificationStatus.SUSPENDED,
        verified_by=request.user,
        verified_at=timezone.now(),
    )


@admin.register(VendorProfile)
class VendorProfileAdmin(admin.ModelAdmin):
    list_display = [
        "business_name",
        "vendor_type",
        "verification_status",
        "district",
        "commission_rate",
        "created_at",
    ]
    list_filter = [
        "verification_status",
        "vendor_type",
        "district__province",
    ]
    search_fields = (
        "business_name",
        "license_number",
        "pan_number",
        "contact_person",
        "contact_phone",
        "user__email",
        "user__phone_number",
    )
    readonly_fields = ("created_at", "updated_at", "verified_at", "verified_by")
    autocomplete_fields = ("user", "district", "verified_by")
    inlines = [VerificationDocumentInline]
    actions = [approve_vendors, reject_vendors, suspend_vendors]
    ordering = ("-created_at",)

    fieldsets = (
        ("Account", {"fields": ("user", "created_at", "updated_at")}),
        (
            "Business",
            {
                "fields": (
                    "business_name",
                    "vendor_type",
                    "license_number",
                    "pan_number",
                    "address",
                    "district",
                    "contact_person",
                    "contact_phone",
                )
            },
        ),
        (
            "Verification",
            {
                "fields": (
                    "verification_status",
                    "rejection_reason",
                    "verified_by",
                    "verified_at",
                )
            },
        ),
        ("Commission", {"fields": ("commission_rate",)}),
    )

@admin.register(VerificationDocument)
class VerificationDocumentAdmin(admin.ModelAdmin):
    list_display = (
        "vendor",
        "doc_type",
        "status",
        "uploaded_at",
        "reviewed_by",
        "reviewed_at",
    )
    list_filter = ("status", "doc_type")
    search_fields = ("vendor__business_name", "notes")
    readonly_fields = ("uploaded_at",)
    autocomplete_fields = ("vendor", "reviewed_by")
    ordering = ("-uploaded_at",)
