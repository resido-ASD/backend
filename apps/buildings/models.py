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
        limit_choices_to={
            "role": "manager",
            "manager_approval_status": "approved",
        },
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

        if self.manager_id and not self.manager.is_approved_manager:
            raise ValidationError(
                {
                    "manager": _(
                        "Only approved managers can manage a building."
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
    residents = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        through="UnitResident",
        related_name="residential_units",
        blank=True,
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

        if (
            self.building_id
            and self.building.total_floors is not None
            and self.floor_number > self.building.total_floors
        ):
            errors["floor_number"] = _(
                "Floor number cannot be greater than the building floor count."
            )

        if self.pk:
            has_active_residents = self.unit_residents.filter(
                moved_out_at__isnull=True,
            ).exists()

            if (
                self.occupancy_status == self.OccupancyStatus.VACANT
                and has_active_residents
            ):
                errors["occupancy_status"] = _(
                    "Vacant units cannot have residents."
                )

            if (
                self.occupancy_status == self.OccupancyStatus.OCCUPIED
                and not has_active_residents
            ):
                errors["occupancy_status"] = _(
                    "Occupied units must have at least one resident."
                )

        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f"{self.building} - Unit {self.unit_number}"


class UnitResident(models.Model):
    unit = models.ForeignKey(
        Unit,
        on_delete=models.CASCADE,
        related_name="unit_residents",
    )
    resident = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="unit_residencies",
        limit_choices_to={"role": "resident"},
    )
    is_primary = models.BooleanField(default=False)
    moved_in_at = models.DateField(null=True, blank=True)
    moved_out_at = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("unit__building__name", "unit__unit_number", "resident__username")
        constraints = [
            models.UniqueConstraint(
                fields=("unit", "resident"),
                name="unique_resident_per_unit",
            ),
            models.UniqueConstraint(
                fields=("unit",),
                condition=Q(is_primary=True),
                name="unique_primary_resident_per_unit",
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
            self.moved_in_at
            and self.moved_out_at
            and self.moved_out_at < self.moved_in_at
        ):
            errors["moved_out_at"] = _(
                "Move-out date cannot be before move-in date."
            )

        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f"{self.resident} in {self.unit}"


class ResidencyRequest(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"

    resident = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="residency_requests",
        limit_choices_to={"role": "resident"},
    )
    unit = models.ForeignKey(
        Unit,
        on_delete=models.CASCADE,
        related_name="residency_requests",
    )
    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.PENDING,
    )
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="reviewed_residency_requests",
        limit_choices_to={
            "role": "manager",
            "manager_approval_status": "approved",
        },
        null=True,
        blank=True,
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_note = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at",)
        constraints = [
            models.UniqueConstraint(
                fields=("resident",),
                condition=Q(status="pending"),
                name="unique_pending_residency_request_per_resident",
            ),
            models.CheckConstraint(
                check=(
                    Q(
                        status="pending",
                        reviewed_by__isnull=True,
                        reviewed_at__isnull=True,
                    )
                    | Q(
                        status__in=("approved", "rejected"),
                        reviewed_by__isnull=False,
                        reviewed_at__isnull=False,
                    )
                ),
                name="residency_request_review_state_valid",
            ),
        ]

    def clean(self):
        super().clean()

        if self.resident_id and self.resident.role != "resident":
            raise ValidationError(
                {"resident": _("Only residents can request a residency.")}
            )

    def __str__(self):
        return f"{self.resident} requested {self.unit}"
