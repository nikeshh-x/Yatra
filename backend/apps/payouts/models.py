from decimal import Decimal
import uuid
from django.db import models
from django.conf import settings
from django.core.validators import MinValueValidator, MaxValueValidator
from apps.vendors.models import VendorProfile
from apps.bookings.models import Booking
from apps.payments.models import Payment


class CommissionRuleTarget(models.TextChoices):
    GLOBAL = "GLOBAL", "Global"
    VENDOR = "VENDOR", "Vendor-Specific"


class LedgerStatus(models.TextChoices):
    PENDING = "PENDING", "Pending"
    APPROVED = "APPROVED", "Approved for payout"
    SETTLED = "SETTLED", "Settled"
    CANCELLED = "CANCELLED", "Cancelled"


class PayoutStatus(models.TextChoices):
    PENDING = "PENDING", "Pending"
    PROCESSING = "PROCESSING", "Processing"
    SETTLED = "SETTLED", "Settled"
    FAILED = "FAILED", "Failed"


class PayoutMethod(models.TextChoices):
    BANK = "BANK", "Bank Transfer"
    KHALTI = "KHALTI", "Khalti Wallet"


class CommissionRule(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    applies_to = models.CharField(
        max_length=10,
        choices=CommissionRuleTarget.choices,
        default=CommissionRuleTarget.GLOBAL,
    )
    vendor = models.ForeignKey(
        VendorProfile,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="commission_rules",
        help_text="Required when applies_to=VENDOR. Must be null for GLOBAL.",
    )
    percentage = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
        help_text="Commission percentage, e.g. 10.00 for 10%.",
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "commission_rules"
        ordering = ["applies_to", "-created_at"]
        verbose_name = "Commission Rule"
        verbose_name_plural = "Commission Rules"
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(applies_to="GLOBAL", vendor__isnull=True)
                    | models.Q(applies_to="VENDOR", vendor__isnull=False)
                ),
                name="commission_rule_target_consistent",
            ),
            models.UniqueConstraint(
                fields=["applies_to"],
                condition=models.Q(applies_to="GLOBAL", is_active=True),
                name="unique_active_global_rule",
            ),
            models.UniqueConstraint(
                fields=["vendor"],
                condition=models.Q(applies_to="VENDOR", is_active=True),
                name="unique_active_vendor_rule",
            ),
        ]

    def __str__(self):
        target = (
            "GLOBAL"
            if self.applies_to == "GLOBAL"
            else (f"vendor={self.vendor.business_name}" if self.vendor else "vendor=?")
        )
        status = "active" if self.is_active else "inactive"
        return f"{target} — {self.percentage}% ({status})"


class PayoutLedger(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    vendor = models.ForeignKey(
        VendorProfile, on_delete=models.PROTECT, related_name="ledger_entries"
    )
    booking = models.OneToOneField(
        Booking,
        on_delete=models.PROTECT,
        related_name="ledger_entry",
        help_text="One ledger per booking(unique).",
    )
    payment = models.ForeignKey(
        Payment,
        on_delete=models.PROTECT,
        related_name="ledger_entries",
        help_text="The Successful payment that created this entry.",
    )
    gross_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
        help_text="The gross amount of the transaction.",
    )
    commission_rate = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
        help_text="Snapshot of the rate applied at booking time.",
    )
    commission_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00"))],
        help_text="The commission amount deducted from the gross amount.",
    )
    net_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00"))],
        help_text="The net amount after deducting commission.",
    )
    payout = models.ForeignKey(
        "payouts.Payout",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="ledger_entries",
    )
    status = models.CharField(
        max_length=15,
        choices=LedgerStatus.choices,
        default=LedgerStatus.PENDING,
        help_text="The current status of the ledger entry.",
    )
    settled_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "payout_ledger"
        ordering = ["-created_at"]
        verbose_name = "Payout Ledger Entry"
        verbose_name_plural = "Payout Ledger Entries"
        indexes = [
            models.Index(fields=["vendor", "status"]),
            models.Index(fields=["status"]),
            models.Index(fields=["created_at"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    gross_amount__gt=0,
                ),
                name="ledger_gross_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    commission_amount__gte=0,
                ),
                name="ledger_commission_non_negative",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    net_amount__gte=0,
                ),
                name="ledger_net_non_negative",
            ),
        ]

    def __str__(self):
        return (
            f"{self.booking.booking_number} — "
            f"gross={self.gross_amount} net={self.net_amount} "
            f"({self.status})"
        )

    def save(self, *args, **kwargs):
        if self.commission_amount is not None and self.net_amount is not None:
            if self.commission_amount + self.net_amount != self.gross_amount:
                raise ValueError(
                    f"Money invariant violated: "
                    f"commission ({self.commission_amount}) + "
                    f"net ({self.net_amount}) != "
                    f"gross ({self.gross_amount})."
                )
        super().save(*args, **kwargs)

    @property
    def is_pending(self):
        return self.status == LedgerStatus.PENDING

    @property
    def is_settled(self):
        return self.status == LedgerStatus.SETTLED


def generate_payout_number():
    from datetime import date as date_cls

    today = date_cls.today().strftime("%Y%m%d")
    prefix = f"YAT-PO-{today}-"

    last = (
        Payout.objects
        .filter(payout_number__startswith=prefix)
        .order_by("-payout_number")
        .first()
    )

    if last is None:
        seq = 1
    else:
        try:
            last_seq = int(last.payout_number[-4:])
        except ValueError:
            last_seq = 0
        seq = last_seq + 1

    return f"{prefix}{seq:04d}"


class Payout(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    payout_number = models.CharField(
        max_length=28,
        unique=True,
        db_index=True,
        editable=False,
    )

    vendor = models.ForeignKey(
        "vendors.VendorProfile",
        on_delete=models.PROTECT,
        related_name="payouts",
    )
    total_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    method = models.CharField(
        max_length=10,
        choices=PayoutMethod.choices,
        default=PayoutMethod.BANK,
    )
    reference_number = models.CharField(max_length=120, blank=True, default="")

    status = models.CharField(
        max_length=15,
        choices=PayoutStatus.choices,
        default=PayoutStatus.PENDING,
    )

    # Audit
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="approved_payouts",
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    settled_at = models.DateTimeField(null=True, blank=True)
    failed_reason = models.TextField(blank=True)
    notes = models.TextField(blank=True)

    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "payouts"
        ordering = ["-created_at"]
        verbose_name = "Payout"
        verbose_name_plural = "Payouts"
        indexes = [
            models.Index(fields=["status"]),
            models.Index(fields=["vendor", "-created_at"]),
            models.Index(fields=["-created_at"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(total_amount__gt=0),
                name="payout_total_positive",
            ),
        ]

    def __str__(self):
        return (
            f"{self.payout_number} — {self.vendor.business_name} — "
            f"{self.total_amount} ({self.status})"
        )

    def save(self, *args, **kwargs):
        if not self.payout_number:
            self.payout_number = generate_payout_number()
        super().save(*args, **kwargs)

    @property
    def is_pending(self):
        return self.status == PayoutStatus.PENDING

    @property
    def is_settled(self):
        return self.status == PayoutStatus.SETTLED

    @property
    def is_failed(self):
        return self.status == PayoutStatus.FAILED