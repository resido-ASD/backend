from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _


class Building(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        INACTIVE = "inactive", "Inactive"

    name = models.CharField(max_length=150)
    address = models.TextField()
    postal_code = models.CharField(max_length=20, blank=True)
    manager = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="managed_buildings",
        limit_choices_to={"role": "manager"},
    )
    total_floors = models.PositiveSmallIntegerField()
    total_units = models.PositiveIntegerField()
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("name",)
        constraints = [
            models.CheckConstraint(
                check=Q(total_floors__gte=1),
                name="building_total_floors_gte_1",
            ),
            models.CheckConstraint(
                check=Q(total_units__gte=1),
                name="building_total_units_gte_1",
            ),
        ]

    def clean(self):
        super().clean()

        if self.manager_id and self.manager.role != "manager":
            raise ValidationError(
                {
                    "manager": _(
                        "Only users with the manager role can manage a building."
                    )
                }
            )

    def __str__(self):
        return self.name


class Unit(models.Model):
    class OccupancyStatus(models.TextChoices):
        VACANT = "vacant", "Vacant"
        OCCUPIED = "occupied", "Occupied"
        MAINTENANCE = "maintenance", "Maintenance"

    building = models.ForeignKey(
        Building,
        on_delete=models.CASCADE,
        related_name="units",
    )
    unit_number = models.CharField(max_length=30)
    floor_number = models.IntegerField()
    area_square_meters = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        null=True,
        blank=True,
    )
    resident = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="residential_units",
        null=True,
        blank=True,
        limit_choices_to={"role": "resident"},
    )
    occupancy_status = models.CharField(
        max_length=20,
        choices=OccupancyStatus.choices,
        default=OccupancyStatus.VACANT,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("building__name", "floor_number", "unit_number")
        constraints = [
            models.UniqueConstraint(
                fields=("building", "unit_number"),
                name="unique_unit_number_per_building",
            ),
            models.CheckConstraint(
                check=Q(area_square_meters__isnull=True)
                | Q(area_square_meters__gt=0),
                name="unit_area_square_meters_positive",
            ),
            models.CheckConstraint(
                check=Q(floor_number__gte=0),
                name="unit_floor_number_gte_0",
            ),
        ]

    def clean(self):
        super().clean()

        errors = {}

        if self.resident_id and self.resident.role != "resident":
            errors["resident"] = _(
                "Only users with the resident role can be assigned to a unit."
            )

        if (
            self.building_id
            and self.building.total_floors is not None
            and self.floor_number > self.building.total_floors
        ):
            errors["floor_number"] = _(
                "Floor number cannot be greater than the building floor count."
            )

        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f"{self.building} - Unit {self.unit_number}"
