from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _

from apps.buildings.models import Building, UnitResident


class Announcement(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        PUBLISHED = "published", "Published"
        ARCHIVED = "archived", "Archived"

    building = models.ForeignKey(
        Building,
        on_delete=models.CASCADE,
        related_name="announcements",
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="authored_announcements",
        limit_choices_to={"role": "manager"},
    )
    title = models.CharField(max_length=200)
    content = models.TextField()
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    published_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at",)
        indexes = [
            models.Index(
                fields=("building", "status", "published_at"),
                name="announce_build_status_pub_idx",
            ),
            models.Index(
                fields=("author", "created_at"),
                name="announce_author_created_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                check=(
                    Q(status="draft", published_at__isnull=True)
                    | Q(
                        status__in=("published", "archived"),
                        published_at__isnull=False,
                    )
                ),
                name="announcement_pub_time_valid",
            ),
        ]

    def clean(self):
        super().clean()

        errors = {}

        if self.author_id and self.author.role != "manager":
            errors["author"] = _(
                "Only managers can author announcements."
            )

        if (
            self.author_id
            and self.building_id
            and self.building.manager_id != self.author_id
        ):
            errors["author"] = _(
                "The announcement author must manage its building."
            )

        if self.status == self.Status.DRAFT and self.published_at:
            errors["published_at"] = _(
                "Draft announcements cannot have a publication time."
            )

        if (
            self.status in {self.Status.PUBLISHED, self.Status.ARCHIVED}
            and not self.published_at
        ):
            errors["published_at"] = _(
                "Published and archived announcements need a publication time."
            )

        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f"{self.building} - {self.title}"


class AnnouncementRead(models.Model):
    announcement = models.ForeignKey(
        Announcement,
        on_delete=models.CASCADE,
        related_name="read_records",
    )
    resident = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="announcement_reads",
        limit_choices_to={"role": "resident"},
    )
    read_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-read_at",)
        constraints = [
            models.UniqueConstraint(
                fields=("announcement", "resident"),
                name="unique_ann_read_resident",
            ),
        ]
        indexes = [
            models.Index(
                fields=("resident", "read_at"),
                name="ann_read_res_time_idx",
            ),
        ]

    def clean(self):
        super().clean()

        errors = {}

        if self.resident_id and self.resident.role != "resident":
            errors["resident"] = _(
                "Only residents can read announcements."
            )

        if (
            self.resident_id
            and self.announcement_id
            and not UnitResident.objects.filter(
                resident_id=self.resident_id,
                unit__building_id=self.announcement.building_id,
                moved_out_at__isnull=True,
            ).exists()
        ):
            errors["resident"] = _(
                "The resident must actively live in the announcement building."
            )

        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f"{self.announcement} - {self.resident}"
