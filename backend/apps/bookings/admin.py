from django.contrib import admin
from django.urls import reverse
from django.utils.html import format_html

from .models import Booking, BookingStatus


@admin.action(description="Confirm selected bookings")
def confirm_bookings(modeladmin, request, queryset):
    queryset.filter(status=BookingStatus.PENDING).update(status=BookingStatus.CONFIRMED)


@admin.action(description="Cancel selected bookings")
def cancel_bookings(modeladmin, request, queryset):
    queryset.filter(status__in=[BookingStatus.PENDING, BookingStatus.CONFIRMED]).update(
        status=BookingStatus.CANCELLED
    )


@admin.action(description="Mark selected bookings as COMPLETED")
def complete_bookings(modeladmin, request, queryset):
    queryset.filter(status=BookingStatus.CONFIRMED).update(
        status=BookingStatus.COMPLETED
    )


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = (
        "booking_number",
        "tourist_email",
        "package_link",
        "vendor_link",
        "start_date",
        "people",
        "total_price",
        "status",
        "created_at",
    )
    list_filter = (
        "status",
        "start_date",
        "vendor__verification_status",
        "created_at",
    )
    search_fields = (
        "booking_number",
        "tourist__email",
        "tourist__phone_number",
        "package__title",
        "vendor__business_name",
    )
    readonly_fields = (
        "id",
        "booking_number",
        "tourist",
        "package",
        "vendor",
        "total_price",
        "created_at",
        "updated_at",
    )
    autocomplete_fields = ()
    actions = [confirm_bookings, cancel_bookings, complete_bookings]
    ordering = ("-created_at",)
    date_hierarchy = "created_at"

    fieldsets = (
        ("Identity", {"fields": ("id", "booking_number", "status")}),
        ("Participants", {"fields": ("tourist", "package", "vendor")}),
        ("Trip", {"fields": ("start_date", "people", "total_price")}),
        ("Notes", {"fields": ("notes",)}),
        ("Timestamps", {"fields": ("created_at", "updated_at")}),
    )

    @admin.display(description="Tourist", ordering="tourist__email")
    def tourist_email(self, obj):
        return obj.tourist.email

    @admin.display(description="Package", ordering="package__title")
    def package_link(self, obj):
        url = reverse("admin:packages_package_change", args=[obj.package_id])
        return format_html('<a href="{}">{}</a>', url, obj.package.title)

    @admin.display(description="Vendor", ordering="vendor__business_name")
    def vendor_link(self, obj):
        url = reverse("admin:vendors_vendorprofile_change", args=[obj.vendor_id])
        return format_html('<a href="{}">{}</a>', url, obj.vendor.business_name)

    def get_readonly_fields(self, request, obj=None):
        return self.readonly_fields

    def has_add_permission(self, request):
        return False
