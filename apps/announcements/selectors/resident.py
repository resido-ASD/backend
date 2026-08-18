from django.contrib.auth.base_user import AbstractBaseUser
from django.db.models import BooleanField, Exists, OuterRef, QuerySet, Subquery

from apps.announcements.models import Announcement, AnnouncementRead


def _resident_published_announcements(
    *,
    resident: AbstractBaseUser,
) -> QuerySet:
    read_records = AnnouncementRead.objects.filter(
        announcement_id=OuterRef("pk"),
        resident=resident,
    )

    return (
        Announcement.objects.filter(
            status=Announcement.Status.PUBLISHED,
            building__units__unit_residents__resident=resident,
            building__units__unit_residents__moved_out_at__isnull=True,
        )
        .select_related("building", "author")
        .annotate(
            is_read=Exists(read_records),
            resident_read_at=Subquery(
                read_records.values("read_at")[:1],
            ),
        )
        .distinct()
    )


def list_announcements_for_resident(
    *,
    resident: AbstractBaseUser,
) -> QuerySet:
    return _resident_published_announcements(
        resident=resident,
    ).order_by("-published_at", "-id")


def get_announcement_for_resident(
    *,
    resident: AbstractBaseUser,
    announcement_id: int,
) -> Announcement | None:
    return _resident_published_announcements(
        resident=resident,
    ).filter(pk=announcement_id).first()


def count_unread_announcements_for_resident(
    *,
    resident: AbstractBaseUser,
) -> int:
    read_records = AnnouncementRead.objects.filter(
        announcement_id=OuterRef("pk"),
        resident=resident,
    )

    return (
        Announcement.objects.filter(
            status=Announcement.Status.PUBLISHED,
            building__units__unit_residents__resident=resident,
            building__units__unit_residents__moved_out_at__isnull=True,
        )
        .annotate(
            is_read=Exists(
                read_records,
                output_field=BooleanField(),
            ),
        )
        .filter(is_read=False)
        .distinct()
        .count()
    )
