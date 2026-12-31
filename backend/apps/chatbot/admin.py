from django.contrib import admin
from django.utils import timezone
from django.utils.html import format_html

from .models import ChatMessage, ChatStatus


# ─────────────────────────────────────────────────────────────
# Admin actions
# ─────────────────────────────────────────────────────────────
@admin.action(description="[Debug] Mark selected PENDING/PROCESSING as FAILED")
def mark_as_failed(modeladmin, request, queryset):
    count = queryset.filter(
        status__in=[ChatStatus.PENDING, ChatStatus.PROCESSING]
    ).update(
        status=ChatStatus.FAILED,
        error="Manually marked FAILED from admin (worker likely crashed).",
        completed_at=timezone.now(),
    )
    modeladmin.message_user(
        request,
        f"{count} chat message(s) marked FAILED.",
        level="warning",
    )


# ─────────────────────────────────────────────────────────────
# ChatMessageAdmin
# ─────────────────────────────────────────────────────────────
@admin.register(ChatMessage)
class ChatMessageAdmin(admin.ModelAdmin):
    list_display = (
        "short_message",
        "user_email",
        "status",
        "created_at",
        "completed_at",
    )
    list_filter = (
        "status",
        "created_at",
    )
    search_fields = (
        "message",
        "response",
        "user__email",
        "user__phone_number",
        "task_id",
    )
    readonly_fields = (
        "id",
        "user",
        "message",
        "response",
        "task_id",
        "status",
        "error",
        "created_at",
        "completed_at",
    )
    actions = [mark_as_failed]
    ordering = ("-created_at",)
    date_hierarchy = "created_at"

    fieldsets = (
        (
            "Owner",
            {
                "fields": ("id", "user"),
            },
        ),
        (
            "Question",
            {
                "fields": ("message",),
            },
        ),
        (
            "Response",
            {
                "fields": ("response",),
            },
        ),
        (
            "Task",
            {
                "fields": ("task_id", "status", "error"),
            },
        ),
        (
            "Timestamps",
            {
                "fields": ("created_at", "completed_at"),
            },
        ),
    )

    # ── Columns ─────────────────────────────────────────────
    @admin.display(description="Question", ordering="message")
    def short_message(self, obj):
        return obj.message[:80] + ("…" if len(obj.message) > 80 else "")

    @admin.display(description="User", ordering="user__email")
    def user_email(self, obj):
        return obj.user.email

    # ── Disable add / delete ────────────────────────────────
    def has_add_permission(self, request):
        # Chats come from the API, not hand-created.
        return False

    def has_delete_permission(self, request, obj=None):
        # Keep history for analytics/debugging.
        # A future cron (Phase 12) can prune old chats > 30 days.
        return False
