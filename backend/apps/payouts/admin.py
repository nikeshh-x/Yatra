from django.contrib import admin
from django.urls import reverse
from django.utils import timezone
from django.utils.html import format_html
from django.db.models import Sum
from django.utils.safestring import mark_safe

from apps.payouts.models import (
    CommissionRule,
    CommissionRuleTarget,
    LedgerStatus,
    Payout,
    PayoutLedger,
    PayoutMethod,
    PayoutStatus,
)


@admin.action(description="Cancel selected ledger entries (for refunds).")
def cancel_ledger_entries(modeladmin, request, queryset):
    queryset.filter(status=LedgerStatus.PENDING).update(
        status=LedgerStatus.CANCELLED, updated_at=timezone.now()
    )


@admin.register(CommissionRule)
class CommissionRuleAdmin(admin.ModelAdmin):
    list_display = ("target_display", "vendor", "percentage", "is_active", "created_at")
    list_filter = (
        "applies_to",
        "is_active",
    )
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


@admin.action(description="Approve selected payouts (PENDING → PROCESSING)")
def approve_payouts_action(modeladmin, request, queryset):
    updated = queryset.filter(status=PayoutStatus.PENDING).update(
        status=PayoutStatus.PROCESSING,
        approved_by=request.user,
        approved_at=timezone.now(),
        updated_at=timezone.now(),
    )
    modeladmin.message_user(
        request,
        f"{updated} payout(s) moved to PROCESSING.",
        level="success",
    )


@admin.action(description="Mark selected payouts as FAILED")
def fail_payouts_action(modeladmin, request, queryset):
    # Only PROCESSING can fail — PENDING should be approved first or deleted
    failed_qs = queryset.filter(status=PayoutStatus.PROCESSING)
    count = failed_qs.count()
    for payout in failed_qs:
        # Unlink ledger entries so they can be included in a future payout
        payout.ledger_entries.all().update(
            payout=None,
            updated_at=timezone.now(),
        )
        payout.status = PayoutStatus.FAILED
        payout.failed_reason = "Marked failed from admin bulk action."
        payout.save(
            update_fields=[
                "status",
                "failed_reason",
                "updated_at",
            ]
        )
    modeladmin.message_user(
        request,
        f"{count} payout(s) marked as FAILED. Ledger entries unlocked.",
        level="warning",
    )


@admin.register(Payout)
class PayoutAdmin(admin.ModelAdmin):
    list_display = (
        "payout_number",
        "vendor_link",
        "total_amount",
        "method",
        "status",
        "approved_at",
        "settled_at",
        "created_at",
    )
    list_filter = (
        "status",
        "method",
        "vendor__verification_status",
        "created_at",
    )
    search_fields = (
        "payout_number",
        "reference_number",
        "vendor__business_name",
    )
    readonly_fields = (
        "id",
        "payout_number",
        "vendor",
        "total_amount",
        "created_at",
        "updated_at",
        "ledger_count",
        "ledger_total",
        "ledger_links",
    )
    autocomplete_fields = ("approved_by",)
    actions = [approve_payouts_action, fail_payouts_action]
    ordering = ("-created_at",)
    date_hierarchy = "created_at"

    fieldsets = (
        (
            "Payout",
            {
                "fields": ("id", "payout_number", "vendor", "total_amount"),
            },
        ),
        (
            "Method",
            {
                "fields": ("method", "reference_number"),
            },
        ),
        (
            "Status",
            {
                "fields": (
                    "status",
                    "approved_by",
                    "approved_at",
                    "settled_at",
                    "failed_reason",
                    "notes",
                ),
            },
        ),
        (
            "Linked ledger",
            {
                "fields": ("ledger_count", "ledger_total", "ledger_links"),
                "description": "Read-only summary of the ledger entries "
                "included in this payout.",
            },
        ),
        (
            "Timestamps",
            {
                "fields": ("created_at", "updated_at"),
            },
        ),
    )

    # ── Columns ─────────────────────────────────────────────
    @admin.display(description="Vendor", ordering="vendor__business_name")
    def vendor_link(self, obj):
        url = reverse("admin:vendors_vendorprofile_change", args=[obj.vendor_id])
        return format_html('<a href="{}">{}</a>', url, obj.vendor.business_name)

    # ── Ledger summary (read-only inline-ish) ───────────────
    @admin.display(description="Entry count")
    def ledger_count(self, obj):
        return obj.ledger_entries.count()

    @admin.display(description="Ledger net total")
    def ledger_total(self, obj):
        total = obj.ledger_entries.aggregate(total=Sum("net_amount")).get("total") or 0
        return f"Rs. {total}"

    @admin.display(description="Ledger entries")
    def ledger_links(self, obj):
        entries = obj.ledger_entries.all()[:20]
        if not entries:
            return "—"
        links = []
        for e in entries:
            url = reverse("admin:payouts_payoutledger_change", args=[e.id])
            links.append(format_html('<a href="{}">{}</a>', url, e.booking.booking_number))
        # Join already-safe HTML — no need for format_html here
        return mark_safe("<br>".join(links))

    # ── Disable add / delete ────────────────────────────────
    def has_add_permission(self, request):
        # Payouts are created by the API (vendor request or admin API endpoint).
        return False

    def has_delete_permission(self, request, obj=None):
        # Financial records — never deleted. Use FAILED status instead.
        return False

    # ── Enforce status transition rules on manual save ──────
    def save_model(self, request, obj, form, change):
        # If admin marks this as SETTLED, stamp the settled_at
        if obj.status == PayoutStatus.SETTLED and not obj.settled_at:
            obj.settled_at = timezone.now()
            # Flip linked ledger entries to SETTLED
            obj.ledger_entries.all().update(
                status=LedgerStatus.SETTLED,
                settled_at=timezone.now(),
                updated_at=timezone.now(),
            )
        # If admin marks this as FAILED, unlink ledger entries
        if obj.status == PayoutStatus.FAILED:
            obj.ledger_entries.all().update(
                payout=None,
                updated_at=timezone.now(),
            )
        super().save_model(request, obj, form, change)
