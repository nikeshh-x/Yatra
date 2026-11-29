from django.contrib import admin
from django.urls import reverse
from django.utils import timezone
from django.utils.html import format_html

from .models import CommissionRule, CommissionRuleTarget, LedgerStatus, PayoutLedger


@admin.action(description="Cancel selected ledger entries (for refunds).")
def cancel_ledger_entries(modeladmin, request, queryset):
    queryset.filter(status=LedgerStatus.PENDING).update(
        status=LedgerStatus.CANCELLED, updated_at=timezone.now()
    )


@admin.register(CommissionRule)
class CommissionRuleAdmin(admin.ModelAdmin):
    list_display = ("target_display", "vendor", "percentage", "is_active", "created_at")
    list_filter = ("applies_to", "is_active",)
    search_fields = ("vendor__business_name",)
    autocomplete_fields = ("vendor",)
    ordering = ("applies_to", "-created_at")
    readonly_fields = ("id", "created_at", "updated_at")

    fieldsets = (
        (
            "Target",
            {
                "fields": ("id", "applies_to", "vendor"),
                "description": (
                    "Choose GLOBAL for the default rate applied to all vendors. "
                    "Choose VENDOR for a specific override. Vendor must be empty for GLOBAL."
                ),
            },
        ),
        (
            "Rate",
            {
                "fields": ("percentage", "is_active"),
            },
        ),
        (
            "Timestamps",
            {
                "fields": ("created_at", "updated_at"),
            },
        ),
    )

    @admin.display(description="Target", ordering="applies_to")
    def target_display(self, obj):
        return obj.applies_to

    def get_readonly_fields(self, request, obj=None):
        if obj:
            return self.readonly_fields + ("applies_to",)
        return self.readonly_fields


@admin.register(PayoutLedger)
class PayoutLedgerAdmin(admin.ModelAdmin):
    list_display = (
        "booking_number_link",
        "vendor_link",
        "gross_amount",
        "commission_amount",
        "net_amount",
        "status",
        "created_at",
    )
    list_filter = (
        "status",
        "vendor__verification_status",
        "created_at",
    )
    search_fields = (
        "booking__booking_number",
        "vendor__business_name",
        "payment__payment_number",
    )
    readonly_fields = (
        "id",
        "vendor",
        "booking",
        "payment",
        "gross_amount",
        "commission_rate",
        "commission_amount",
        "net_amount",
        "created_at",
        "updated_at",
    )
    actions = [cancel_ledger_entries]
    ordering = ("-created_at",)
    date_hierarchy = "created_at"

    fieldsets = (
        (
            "Booking & payment",
            {
                "fields": ("id", "vendor", "booking", "payment"),
            },
        ),
        (
            "Money",
            {
                "fields": (
                    "gross_amount",
                    "commission_rate",
                    "commission_amount",
                    "net_amount",
                ),
            },
        ),
        (
            "Status",
            {
                "fields": ("status", "settled_at", "notes"),
            },
        ),
        (
            "Timestamps",
            {
                "fields": ("created_at", "updated_at"),
            },
        ),
    )

    @admin.display(description="Booking", ordering="booking__booking_number")
    def booking_number_link(self, obj):
        url = reverse("admin:bookings_booking_change", args=[obj.booking_id])
        return format_html('<a href="{}">{}</a>', url, obj.booking.booking_number)

    @admin.display(description="Vendor", ordering="vendor__business_name")
    def vendor_link(self, obj):
        url = reverse("admin:vendors_vendorprofile_change", args=[obj.vendor_id])
        return format_html('<a href="{}">{}</a>', url, obj.vendor.business_name)

    def has_add_permission(self, request):

        return False

    def has_delete_permission(self, request, obj=None):

        return False

    def get_readonly_fields(self, request, obj=None):

        return self.readonly_fields
