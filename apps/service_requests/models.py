from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils.translation import gettext_lazy as _

from apps.buildings.models import Building, Unit


class ServiceRequest(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        ASSIGNED = "assigned", "Assigned"
        IN_PROGRESS = "in_progress", "In Progress"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"

    title = models.CharField(max_length=150)
    description = models.TextField()
    resident = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="service_requests",
        limit_choices_to={"role": "resident"},
    )
    building = models.ForeignKey(
        Building,
        on_delete=models.PROTECT,
        related_name="service_requests",
    )
    unit = models.ForeignKey(
        Unit,
        on_delete=models.SET_NULL,
        related_name="service_requests",
        null=True,
        blank=True,
    )
    assigned_worker = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="assigned_service_requests",
        null=True,
        blank=True,
        limit_choices_to={"role": "service_worker"},
    )
    assigned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="assigned_service_requests_by_manager",
        null=True,
        blank=True,
        limit_choices_to={"role": "manager"},
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
    )
    assigned_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at",)

    def clean(self):
        super().clean()

        errors = {}

        if self.resident_id and self.resident.role != "resident":
            errors["resident"] = _(
                "Only residents can create service requests."
            )

        if self.assigned_worker_id and self.assigned_worker.role != (
            "service_worker"
        ):
            errors["assigned_worker"] = _(
                "Assigned worker must have the service worker role."
            )

        if self.assigned_by_id and self.assigned_by.role != "manager":
            errors["assigned_by"] = _(
                "Only managers can assign service requests."
            )

        if self.unit_id and self.unit.building_id != self.building_id:
            errors["unit"] = _(
                "The selected unit must belong to the request building."
            )

        if (
            self.unit_id
            and self.resident_id
            and not self.unit.unit_residents.filter(
                resident_id=self.resident_id,
                moved_out_at__isnull=True,
            ).exists()
        ):
            errors["resident"] = _(
                "The request resident must be an active resident of the selected unit."
            )

        if (
            not self.unit_id
            and self.resident_id
            and self.building_id
            and not Unit.objects.filter(
                building_id=self.building_id,
                unit_residents__resident_id=self.resident_id,
                unit_residents__moved_out_at__isnull=True,
            ).exists()
        ):
            errors["resident"] = _(
                "The request resident must belong to the selected building."
            )

        if (
            self.assigned_by_id
            and self.building_id
            and self.building.manager_id != self.assigned_by_id
        ):
            errors["assigned_by"] = _(
                "Only the manager of this building can assign the request."
            )

        assigned_statuses = {
            self.Status.ASSIGNED,
            self.Status.IN_PROGRESS,
            self.Status.COMPLETED,
        }

        if self.status in assigned_statuses:
            if not self.assigned_worker_id:
                errors["assigned_worker"] = _(
                    "Assigned, in-progress, and completed requests need an assigned worker."
                )

            if not self.assigned_by_id:
                errors["assigned_by"] = _(
                    "Assigned, in-progress, and completed requests need an assigning manager."
                )

            if not self.assigned_at:
                errors["assigned_at"] = _(
                    "Assigned, in-progress, and completed requests need an assignment time."
                )

        if self.status == self.Status.COMPLETED and not self.completed_at:
            errors["completed_at"] = _(
                "Completed requests need a completion time."
            )

        if self.status != self.Status.COMPLETED and self.completed_at:
            errors["completed_at"] = _(
                "Only completed requests can have a completion time."
            )

        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return self.title


class WorkReport(models.Model):
    class Status(models.TextChoices):
        READY = "ready", "Ready"
        IN_PROGRESS = "in_progress", "In Progress"
        PENDING = "pending", "Pending"
        DONE = "done", "Done"

    service_request = models.OneToOneField(
        ServiceRequest,
        on_delete=models.PROTECT,
        related_name="work_report",
    )
    worker = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="work_reports",
        limit_choices_to={"role": "service_worker"},
    )
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    description = models.TextField()
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.READY,
    )
    submitted_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    closed_at = models.DateTimeField(null=True, blank=True)
    closed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="closed_work_reports",
        null=True,
        blank=True,
        limit_choices_to={"role": "manager"},
    )

    class Meta:
        ordering = ("-submitted_at", "-id")
        constraints = [
            models.CheckConstraint(
                check=models.Q(amount__gt=0),
                name="work_report_amount_positive",
            ),
        ]

    def __str__(self):
        return f"Work report for {self.service_request_id}"
