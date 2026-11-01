import uuid
from django.core.validators import MinValueValidator
from django.db import models
from django.utils.text import slugify
from apps.locations.models import TourismZone
from apps.vendors.models import VendorProfile


class PackageCategory(models.TextChoices):
    TREK = "TREK", "Trek"
    TOUR = "TOUR", "Tour"
    HOTEL = "HOTEL", "Hotel"
    HOMESTAY = "HOMESTAY", "Homestay"


def generate_unique_slug(instance, base_slug):
    slug = base_slug
    Package = instance.__class__
    counter = 1
    while Package.objects.filter(slug=slug).exclude(pk=instance.pk).exists():
        counter += 1
        slug = f"{base_slug}-{counter}"
    return slug


class Package(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    vendor = models.ForeignKey(
        VendorProfile, on_delete=models.CASCADE, related_name="packages"
    )
    title = models.CharField(max_length=200)
    slug = models.SlugField(max_length=220, unique=True, db_index=True)
    category = models.CharField(
        max_length=20, choices=PackageCategory.choices, default=PackageCategory.TOUR
    )
    zone = models.ForeignKey(
        TourismZone,
        on_delete=models.PROTECT,
        related_name="packages",
        help_text="Tourism region this package belongs to.",
    )
    description = models.TextField(blank=True)

    price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(0.01)],
        help_text="Price per person in NPR",
    )
    duration_days = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    max_people = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    is_active = models.DateTimeField(auto_now_add=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "packages"
        ordering = ["-created_at"]
        verbose_name = "Package"
        verbose_name_plural = "Packages"
        indexes = [
            models.Index(fields=["category"]),
            models.Index(fields=["is_active"]),
            models.Index(fields=["vendor", "is_active"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(price__gt=0),
                name="package_price_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(duration_days__gt=0),
                name="package_duration_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(max_people__gt=0),
                name="package_max_people_positive",
            ),
        ]

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.title) or "package"
            self.slug = generate_unique_slug(self, base[:200])
        super().save(*args, **kwargs)

    @property
    def primary_image(self):
        return self.images.filter(is_primary=True).first()


def package_image_upload_path(instance, filename):
    return f"package_images/{instance.package_id}/{filename}"


class PackageImage(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    package = models.ForeignKey(
        Package, on_delete=models.CASCADE, related_name="images"
    )
    image = models.ImageField(upload_to=package_image_upload_path)
    is_primary = models.BooleanField(default=False)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "package_images"
        ordering = ["-is_primary", "-uploaded_at"]
        verbose_name = "Package Image"
        verbose_name_plural = "Package Images"
        constraints = [
            models.UniqueConstraint(
                fields=["package"],
                condition=models.Q(is_primary=True),
                name="one_primary_image_per_package",
            ),
        ]

    def __str__(self):
        return f"{self.package.title} - {'primary' if self.is_primary else 'extra'}"

    def save(self, *args, **kwargs):
        if self.is_primary:
            PackageImage.objects.filter(package=self.package, is_primary=True).exclude(
                pk=self.pk
            ).update(is_primary=False)
        super().save(*args, **kwargs)



