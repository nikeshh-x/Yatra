import uuid
from datetime import date
from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from apps.vendors.models import VendorProfile
from apps.packages.models import Package


class BookingStatus(models.TextChoices):
    PENDING = "PENDING", "Pending"
    CONFIRMED = "CONFIRMED", "Confirmed"
    CANCELLED = "CANCELLED", "Cancelled"
    COMPLETED = "COMPLETED", "Completed"


def generate_booking_number():
    today = date.today().strftime("%Y%m%d")
    prefix = f"YAT-BK-{today}"

    last = (
        Booking.objects.filter(booking_number__startswith=prefix)
        .order_by("-booking_number")
        .first()
    )

    if last is None:
        seq = 1
    else:
        try:
            last_seq = int(last.booking_number[-4:])
        except ValueError:
            last_seq = 0
        seq = last_seq + 1
    return f"{prefix}{seq:04d}"


class Booking(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    booking_number = models.CharField(
        max_length=24,
        unique=True,
        db_index=True,
        editable=False,
        help_text="Auto-generated human readable booking ID.",
    )
    tourist = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="bookings_as_tourist",
    )
    package = models.ForeignKey(
        Package, on_delete=models.PROTECT, related_name="bookings"
    )
    vendor = models.ForeignKey(
        VendorProfile,
        on_delete=models.PROTECT,
        related_name="bookings_recived",
        help_text="Denormalized copy of package.vendot for fast lookups.",
    )

    start_date = models.DateField()
    people = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
    )
    total_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(0.01)],
        help_text="Computed backend as a package.price * people.",
    )
    status = models.CharField(
        max_length=15,
        choices=BookingStatus.choices,
        default=BookingStatus.PENDING,
    )
    notes = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "bookings"
        ordering = ["-created_at"]
        verbose_name = "Booking"
        verbose_name_plural = "Boookings"
        indexes = [
            models.Index(fields=["status"]),
            models.Index(fields=["tourist", "-created_at"]),
            models.Index(fields=["vendor", "-created_at"]),
            models.Index(fields=["package"]),
            models.Index(fields=["start_date"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(people__gt=0),
                name="bookings_people_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(total_price__gt=0),
                name="booking_total_price_positive",
            ),
        ]

    def __str__(self):
        return f"{self.booking_number} - {self.package.title}"

    def save(self, *args, **kwargs):
        if not self.booking_number:
            self.booking_number = generate_booking_number()

        if not self.vendor_id and self.package_id:
            self.vendor_id = self.package.vendor_id

        super().save(*args, **kwargs)

    @property
    def is_pending(self):
        return self.status == BookingStatus.PENDING

    @property
    def is_confirmed(self):
        return self.status == BookingStatus.CONFIRMED

    @property
    def is_cancelled(self):
        return self.status == BookingStatus.CANCELLED

    @property
    def is_completed(self):
        return self.status == BookingStatus.COMPLETED
