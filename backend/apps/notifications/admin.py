"""
Admin for notifications.

Optimized for support:
    - Find a user's notifications by email
    - Filter by type / read status / date
    - All fields read-only (except a "mark as read" action)
"""
from django.contrib import admin
from django.utils import timezone
from django.utils.html import format_html

from .models import Notification, NotificationType


# ─────────────────────────────────────────────────────────────
# Admin actions
# ─────────────────────────────────────────────────────────────
@admin.action(description="Mark selected as read")
def mark_as_read(modeladmin, request, queryset):
    queryset.filter(is_read=False).update(
        is_read=True,
        read_at=timezone.now(),
    )


# ─────────────────────────────────────────────────────────────
# NotificationAdmin
# ─────────────────────────────────────────────────────────────
@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = (
        "short_title",
        "user_email",
        "type",
        "is_read",
        "created_at",
    )
    list_filter = (
        "type",
        "is_read",
        "created_at",
    )
    search_fields = (
        "title",
        "body",
        "user__email",
        "user__phone_number",
    )
    readonly_fields = (
        "id",
        "user",
        "type",
        "title",
        "body",
        "data_pretty",
        "is_read",
        "read_at",
        "created_at",
    )
    actions = [mark_as_read]
    ordering = ("-created_at",)
    date_hierarchy = "created_at"

    fieldsets = (
        ("Recipient", {
            "fields": ("id", "user"),
        }),
        ("Message", {
            "fields": ("type", "title", "body"),
        }),
        ("Context data", {
            "fields": ("data_pretty",),
            "classes": ("collapse",),
        }),
        ("State", {
            "fields": ("is_read", "read_at", "created_at"),
        }),
    )

    # ── Columns ─────────────────────────────────────────────
    @admin.display(description="Title", ordering="title")
    def short_title(self, obj):
        return obj.title[:80] + ("…" if len(obj.title) > 80 else "")

    @admin.display(description="User", ordering="user__email")
    def user_email(self, obj):
        return obj.user.email

    # ── Pretty-printed JSON ────────────────────────────────
    @admin.display(description="Data (JSON)")
    def data_pretty(self, obj):
        import json
        if not obj.data:
            return "—"
        pretty = json.dumps(obj.data, indent=2, ensure_ascii=False)
        return format_html(
            '<pre style="white-space:pre-wrap;max-height:300px;overflow:auto;'
            'background:#f8f8f8;padding:8px;border-radius:4px;">{}</pre>',
            pretty,
        )

    # ── Disable add / delete ────────────────────────────────
    def has_add_permission(self, request):
        # Notifications are created by the notification service, never hand-added.
        return False

    def has_delete_permission(self, request, obj=None):
        # Keep full history for audit / debugging.
        # Later phases may add an admin "prune read > 30 days" action.
        return False