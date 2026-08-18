from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


class User(AbstractUser):
    class Role(models.TextChoices):
        RESIDENT = "resident", "Resident"
        MANAGER = "manager", "Manager"
        SERVICE_WORKER = "service_worker", "Service Worker"

    class ManagerApprovalStatus(models.TextChoices):
        PENDING = "pending", "Pending"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"

    first_name = models.CharField(max_length=150)
    last_name = models.CharField(max_length=150)
    email = models.EmailField(unique=True)
    role = models.CharField(max_length=20, choices=Role.choices)
    manager_approval_status = models.CharField(
        max_length=10,
        choices=ManagerApprovalStatus.choices,
        default=None,
        null=True,
        blank=True,
    )
    manager_reviewed_at = models.DateTimeField(null=True, blank=True)

    REQUIRED_FIELDS = ["email", "first_name", "last_name", "role"]

    class Meta(AbstractUser.Meta):
        constraints = [
            models.CheckConstraint(
                check=(
                    models.Q(
                        role="manager",
                        manager_approval_status="pending",
                        manager_reviewed_at__isnull=True,
                    )
                    | models.Q(
                        role="manager",
                        manager_approval_status__in=(
                            "approved",
                            "rejected",
                        ),
                        manager_reviewed_at__isnull=False,
                    )
                    | (
                        ~models.Q(role="manager")
                        & models.Q(manager_approval_status__isnull=True)
                        & models.Q(manager_reviewed_at__isnull=True)
                    )
                ),
                name="user_manager_approval_valid",
            ),
        ]

    def clean(self):
        super().clean()
        self._normalize_manager_approval()

        if self.role == self.Role.MANAGER:
            if self.manager_approval_status not in (
                self.ManagerApprovalStatus.PENDING,
                self.ManagerApprovalStatus.APPROVED,
                self.ManagerApprovalStatus.REJECTED,
            ):
                raise ValidationError(
                    {
                        "manager_approval_status": (
                            "Managers must have a valid approval status."
                        )
                    }
                )

    def save(self, *args, **kwargs):
        self._normalize_manager_approval()

        update_fields = kwargs.get("update_fields")
        approval_fields = {
            "role",
            "manager_approval_status",
            "manager_reviewed_at",
        }
        if (
            update_fields is not None
            and approval_fields.intersection(update_fields)
        ):
            kwargs["update_fields"] = set(update_fields) | approval_fields

        return super().save(*args, **kwargs)

    def _normalize_manager_approval(self):
        if self.role != self.Role.MANAGER:
            self.manager_approval_status = None
            self.manager_reviewed_at = None
            return

        if not self.manager_approval_status:
            self.manager_approval_status = self.ManagerApprovalStatus.PENDING

        if self.manager_approval_status == self.ManagerApprovalStatus.PENDING:
            self.manager_reviewed_at = None
        elif self.manager_reviewed_at is None:
            self.manager_reviewed_at = timezone.now()

    def __str__(self):
        return self.username

    @property
    def is_approved_manager(self) -> bool:
        return (
            self.role == self.Role.MANAGER
            and self.manager_approval_status
            == self.ManagerApprovalStatus.APPROVED
        )
