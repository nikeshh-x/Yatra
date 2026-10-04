from django.db import models


class Province(models.Model):
    name = models.CharField(max_length=50, unique=True)
    name_nepali = models.CharField(max_length=50, blank=True)
    code = models.CharField(
        max_length=10, unique=True, help_text="Short code, e.g. 'BAG' for Bagmati"
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "proviences"
        ordering = ["name"]
        verbose_name = "Proviencce"
        verbose_name_plural = "Proviences"

    def __str__(self):
        return self.name


class District(models.Model):
    province = models.ForeignKey(
        Province, on_delete=models.CASCADE, related_name="districts"
    )
    name = models.CharField(max_length=50)
    name_nepali = models.CharField(max_length=50, blank=True)
    code = models.CharField(max_length=10, unique=True)
    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "districts"
        ordering = ["name"]
        verbose_name = "District"
        verbose_name_plural = "Districts"
        constraints = [
            models.UniqueConstraint(
                fields=["province", "name"], name="unique_district_per_provience"
            )
        ]

    def __str__(self):
        return f"{self.name}, {self.province.name}"


class TourismZone(models.Model):
    name = models.CharField(max_length=50, unique=True)
    code = models.CharField(max_length=10, unique=True)
    district = models.ForeignKey(
        District,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="tourism_zones",
        help_text="Optional primary district, some zones span multiple distict",
    )
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "tourism_zones"
        ordering = ["name"]
        verbose_name = "Tourism Zone"
        verbose_name_plural = "Tourism Zones"

    def __str__(self):
        return self.name
