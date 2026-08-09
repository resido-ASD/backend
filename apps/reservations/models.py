from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q
from django.utils.translation import gettext_lazy as _

from apps.buildings.models import Building, UnitResident


class Amenity(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        INACTIVE = "inactive", "Inactive"

    building = models.ForeignKey(
        Building,
        on_delete=models.CASCADE,
        related_name="amenities",
    )
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    capacity = models.PositiveIntegerField()
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("building__name", "name")
        constraints = [
            models.UniqueConstraint(
                fields=("building", "name"),
                name="unique_amenity_name_per_building",
            ),
            models.CheckConstraint(
                check=Q(capacity__gte=1),
                name="amenity_capacity_gte_1",
            ),
        ]

    def __str__(self):
        return f"{self.building} - {self.name}"


class AmenitySession(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        INACTIVE = "inactive", "Inactive"

    amenity = models.ForeignKey(
        Amenity,
        on_delete=models.CASCADE,
        related_name="sessions",
    )
    start_time = models.DateTimeField()
    end_time = models.DateTimeField()
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("start_time",)
        indexes = [
            models.Index(
                fields=("amenity", "status", "start_time"),
                name="session_am_status_start_idx",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=("amenity", "start_time", "end_time"),
                name="unique_session_time_per_amenity",
            ),
            models.CheckConstraint(
                check=Q(end_time__gt=F("start_time")),
                name="amenity_session_end_after_start",
            ),
        ]

    def __str__(self):
        return f"{self.amenity} - {self.start_time}"


class Reservation(models.Model):
    class Status(models.TextChoices):
        CONFIRMED = "confirmed", "Confirmed"
        CANCELLED = "cancelled", "Cancelled"
        ATTENDED = "attended", "Attended"

    amenity = models.ForeignKey(
        Amenity,
        on_delete=models.PROTECT,
        related_name="reservations",
    )
    session = models.ForeignKey(
        AmenitySession,
        on_delete=models.PROTECT,
        related_name="reservations",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="amenity_reservations",
        limit_choices_to={"role": "resident"},
    )
    start_time = models.DateTimeField()
    end_time = models.DateTimeField()
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.CONFIRMED,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-start_time",)
        indexes = [
            models.Index(
                fields=("session", "status"),
                name="reserv_session_status_idx",
            ),
            models.Index(
                fields=("amenity", "status", "start_time", "end_time"),
                name="reserv_am_status_time_idx",
            ),
            models.Index(
                fields=("user", "start_time"),
                name="reserv_user_start_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                check=Q(end_time__gt=F("start_time")),
                name="reservation_end_after_start",
            ),
        ]

    def clean(self):
        super().clean()

        errors = {}

        if self.user_id and self.user.role != "resident":
            errors["user"] = _(
                "Only residents can reserve amenities."
            )

        if self.session_id and self.amenity_id:
            if self.session.amenity_id != self.amenity_id:
                errors["session"] = _(
                    "The selected session must belong to the reservation amenity."
                )

            if (
                self.start_time != self.session.start_time
                or self.end_time != self.session.end_time
            ):
                errors["session"] = _(
                    "Reservation times must match the selected session."
                )

        if (
            self.user_id
            and self.amenity_id
            and not UnitResident.objects.filter(
                resident_id=self.user_id,
                unit__building_id=self.amenity.building_id,
                moved_out_at__isnull=True,
            ).exists()
        ):
            errors["user"] = _(
                "The reservation user must be an active resident "
                "of the amenity building."
            )

        if (
            self.start_time
            and self.end_time
            and self.end_time <= self.start_time
        ):
            errors["end_time"] = _(
                "Reservation end time must be after its start time."
            )

        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f"{self.amenity} - {self.user} - {self.start_time}"
