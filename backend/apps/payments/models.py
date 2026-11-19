import uuid
from datetime import date
from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from apps.bookings.models import Booking


class PaymentStatus(models.TextChoices):
    PENDING = "PENDING", "Pending"
    PROCESSING = "PROCESSING", "Processing"
    SUCCESS = "SUCCESS", "Success"
    FAILED = "FAILED", "Failed"
    CANCELLED = "CANCELLED", "Cancelled"
    REFUNDED = "REFUNDED", "Refunded"


class PaymentProvider(models.TextChoices):
    KHALTI = "KHALTI", "Khalti"
    ESEWA = "ESEWA", "eSewa"
    STRIPE = "STRIPE", "Stripe"
    BANK = "BANK", "Bank Transfer"
    CASH = "CASH", "Cash"


def generate_payment_number():
    today = date.today().strftime("%Y%m%d")
    prefix = f"YAT-PAY-{today}-"

    last = (
        Payment.objects.filter(payment_number__startswith=prefix)
        .order_by("-payment_number")
        .first()
    )
    if last is None:
        seq = 1
    else:
        try:
            last_seq = int(last.payment_number[-4:])
        except ValueError:
            last_seq = 0
        seq = last_seq + 1
    return f"{prefix}{seq:04d}"


class Payment(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    payment_number = models.CharField(
        max_length=28, unique=True, db_index=True, editable=False
    )
    tourist = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="payments"
    )
    booking = models.ForeignKey(
        Booking, on_delete=models.PROTECT, related_name="payments"
    )
    provider = models.CharField(
        max_length=10, choices=PaymentProvider.choices, default=PaymentProvider.KHALTI
    )
    transaction_id = models.CharField(
        max_length=120,
        blank=True,
        default="",
        db_index=True,
        help_text="Provider's transaction ID (Khalti pidx during initiate, "
        "transaction_id after completion).",
    )
    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(0.01)],
        help_text="Must equal booking.total_price.",
    )
    currency = models.CharField(max_length=3, default="NPR")
    status = models.CharField(
        max_length=15, choices=PaymentStatus.choices, default=PaymentStatus.PENDING
    )
    payment_method = models.CharField(max_length=50, blank=True)

    initiated_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(auto_now=True)

    failed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        db_table = "payments"
        ordering = ["-created_at"]
        verbose_name = "Payment"
        verbose_name_plural = "Payments"
        indexes = [
            models.Index(fields=["status"]),
            models.Index(fields=["tourist", "-created_at"]),
            models.Index(fields=["booking"]),
            models.Index(fields=["provider", "transaction_id"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(amount__gt=0), name="payment_amount_positive"
            ),
            # Idempotency: a provider's transaction can only be recorded once
            models.UniqueConstraint(
                fields=["provider", "transaction_id"],
                condition=~models.Q(transaction_id=""),
                name="unique_provider_transaction",
            ),
            # At most one SUCCESS per booking
            models.UniqueConstraint(
                fields=["booking"],
                condition=models.Q(status="SUCCESS"),
                name="one_success_payment_per_booking",
            ),
        ]

    def __str__(self):
        return f"{self.payment_number} - {self.amount} {self.currency} ({self.status})"

    def save(self, *args, **kwargs):
        if not self.payment_number:
            self.payment_number = generate_payment_number()
        super().save(*args, **kwargs)

    @property
    def is_pending(self):
        return self.status == PaymentStatus.PENDING

    @property
    def is_success(self):
        return self.status == PaymentStatus.SUCCESS

    @property
    def is_failed(self):
        return self.status == PaymentStatus.FAILED

    @property
    def is_cancelled(self):
        return self.status == PaymentStatus.CANCELLED
