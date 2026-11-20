import json

from django.contrib import admin
from django.urls import reverse
from django.utils.html import format_html

from .models import Payment, PaymentStatus


@admin.action(description="[Debug] Mark selected payments as FAILED")
def mark_failed(modeladmin, request, queryset):
    queryset.filter(
        status__in=[PaymentStatus.PENDING, PaymentStatus.PROCESSING]
    ).update(status=PaymentStatus.FAILED)


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = (
        "payment_number",
        "tourist_email",
        "booking_number_link",
        "amount",
        "provider",
        "status",
        "transaction_id_short",
        "initiated_at",
    )
    list_filter = (
        "status",
        "provider",
        "created_at",
    )
    search_fields = (
        "payment_number",
        "transaction_id",
        "tourist__email",
        "tourist__phone_number",
        "booking__booking_number",
    )
    readonly_fields = (
        "id",
        "payment_number",
        "tourist",
        "booking",
        "provider",
        "transaction_id",
        "amount",
        "currency",
        "payment_method",
        "initiated_at",
        "completed_at",
        "failed_at",
        "created_at",
        "updated_at",
        "pretty_metadata",
    )
    actions = [mark_failed]
    ordering = ("-created_at",)
    date_hierarchy = "created_at"

    fieldsets = (
        ("Identity", {"fields": ("id", "payment_number", "status")}),
        ("Parties", {"fields": ("tourist", "booking")}),
        ("Provider", {"fields": ("provider", "transaction_id", "payment_method")}),
        ("Amount", {"fields": ("amount", "currency")}),
        (
            "Timestamps",
            {
                "fields": (
                    "initiated_at",
                    "completed_at",
                    "failed_at",
                    "created_at",
                    "updated_at",
                )
            },
        ),
        (
            "Raw provider response (audit)",
            {
                "fields": ("pretty_metadata",),
                "classes": ("collapse",),
            },
        ),
    )

    @admin.display(description="Tourist", ordering="tourist__email")
    def tourist_email(self, obj):
        return obj.tourist.email

    @admin.display(description="Booking", ordering="booking__booking_number")
    def booking_number_link(self, obj):
        url = reverse("admin:bookings_booking_change", args=[obj.booking_id])
        return format_html('<a href="{}">{}</a>', url, obj.booking.booking_number)

    @admin.display(description="Transaction ID")
    def transaction_id_short(self, obj):
        if not obj.transaction_id:
            return "—"
        return obj.transaction_id[:24] + ("…" if len(obj.transaction_id) > 24 else "")

    @admin.display(description="Metadata (pretty JSON)")
    def pretty_metadata(self, obj):
        if not obj.metadata:
            return "—"
        pretty = json.dumps(obj.metadata, indent=2, ensure_ascii=False)
        return format_html(
            '<pre style="white-space:pre-wrap;max-height:400px;overflow:auto;'
            'background:#f8f8f8;padding:10px;border-radius:4px;">{}</pre>',
            pretty,
        )

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def get_readonly_fields(self, request, obj=None):
        return self.readonly_fields
