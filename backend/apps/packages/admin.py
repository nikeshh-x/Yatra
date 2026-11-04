from django.contrib import admin
from django.utils.html import format_html

from .models import Package, PackageCategory, PackageImage


class PackageImageInline(admin.TabularInline):
    model = PackageImage
    extra = 0
    fields = ("image", "thumbnail", "is_primary", "uploaded_at")
    readonly_fields = ("uploaded_at", "thumbnail")
    show_change_link = True

    @admin.display(description="Preview")
    def thumbnail(self, obj):
        if obj.image:
            return format_html(
                '<img src="{}" style="height:60px;border-radius:4px;" />',
                obj.image.url,
            )
        return "—"


@admin.action(description="Activate selected packages")
def activate_packages(modeladmin, request, queryset):
    queryset.update(is_active=True)


@admin.action(description="Deactivate selected packages")
def deactivate_packages(modeladmin, request, queryset):
    queryset.update(is_active=False)


@admin.register(Package)
class PackageAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "slug",
        "vendor",
        "category",
        "zone",
        "price",
        "duration_days",
        "max_people",
        "is_active",
        "created_at",
    )

    list_filter = (
        "category",
        "is_active",
        "zone__district__province",
        "vendor__verification_status",
    )
    search_fields = (
        "title",
        "description",
        "vendor__business_name",
        "slug",
    )
    readonly_fields = ("slug", "created_at", "updated_at")
    autocomplete_fields = ("vendor", "zone")
    inlines = [PackageImageInline]  
    actions = [activate_packages, deactivate_packages]
    ordering = ("-created_at",)

    fieldsets = (
        ("Ownership", {
            "fields": ("vendor", "category", "zone")
        }),
        ("Content", {
            "fields": ("title", "slug", "description")
        }),
        ("Pricing & capacity", {
            "fields": ("price", "duration_days", "max_people")
        }),
        ("Visibility", {
            "fields": ("is_active", "created_at", "updated_at")
        }),
    )

    def get_readonly_fields(self, request, obj=None):
        if obj:
            return self.readonly_fields
        return ("created_at", "updated_at")


@admin.register(PackageImage)
class PackageImageAdmin(admin.ModelAdmin):
    list_display = ("package", "thumbnail", "is_primary", "uploaded_at")
    list_filter = ("is_primary",)
    search_fields = ("package__title",)
    readonly_fields = ("uploaded_at", "thumbnail")
    autocomplete_fields = ("package",)
    ordering = ("-is_primary", "-uploaded_at")

    @admin.display(description="Preview")
    def thumbnail(self, obj):
        if obj.image:
            return format_html(
                '<img src="{}" style="height:50px;border-radius:4px;" />',
                obj.image.url,
            )
        return "—"