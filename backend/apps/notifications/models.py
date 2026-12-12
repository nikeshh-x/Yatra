from django.db import models
import uuid
from django.conf import settings


class NotificationType(models.TextChoices):
    WELCOME = "WELCOME", "Welcome"
    SYSTEM = "SYSTEM", "System Message"

    # Vendor verification
    VENDOR_APPROVED = "VENDOR_APPROVED", "Vendor Approved"
    VENDOR_REJECTED = "VENDOR_REJECTED", "Vendor Rejected"
    VENDOR_SUSPENDED = "VENDOR_SUSPENDED", "Vendor Suspended"

    # Booking
    BOOKING_CREATED = "BOOKING_CREATED", "Booking Created"
    BOOKING_RECEIVED = "BOOKING_RECEIVED", "Booking Received"
    BOOKING_CANCELLED = "BOOKING_CANCELLED", "Booking Cancelled"
    # Payment
    PAYMENT_SUCCESS = "PAYMENT_SUCCESS", "Payment Successful"
    PAYMENT_RECEIVED = "PAYMENT_RECEIVED", "Payment Received"
    PAYMENT_FAILED = "PAYMENT_FAILED", "Payment Failed"

    # Payout
    PAYOUT_REQUESTED = "PAYOUT_REQUESTED", "Payout Requested"
    PAYOUT_APPROVED = "PAYOUT_APPROVED", "Payout Approved"
    PAYOUT_SETTLED = "PAYOUT_SETTLED", "Payout Settled"
    PAYOUT_FAILED = "PAYOUT_FAILED", "Payout Failed"


class Notification(models.Model):
    id = models.UUIDField(primary_key=True, editable=False, default=uuid.uuid4)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
        help_text="Recipient",
    )
    type = models.CharField(
        max_length=30,
        choices=NotificationType.choices,
        default=NotificationType.SYSTEM,
        db_index=True,
    )
    title = models.CharField(max_length=200)
    body = models.TextField(blank=True)
    data = models.JSONField(default=dict, blank=True)
    is_read = models.BooleanField(default=False)
    read_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "notifications"
        ordering = ["created_at"]
        verbose_name = "Notification"
        verbose_name_plural = "Notifications"
        indexes = [
            models.Index(fields=["user", "is_read", "-created_at"]),
            models.Index(fields=["user", "-created_at"]),
        ]

    def __str__(self):
        status = "read" if self.is_read else "unread"
        return f"[{self.type}] {self.title} → {self.user.email} ({status})"

    def mark_read(self):
        from django.utils import timezone

        if not self.is_read:
            self.is_read = True
            self.read_at = timezone.now()
            self.save(update_fields=["is_read", "read_at"])

