from django.contrib.auth.base_user import AbstractBaseUser
from django.db import transaction

from apps.announcements.exceptions import AnnouncementNotFoundError
from apps.announcements.models import Announcement, AnnouncementRead


@transaction.atomic
def mark_announcement_as_read(
    *,
    resident: AbstractBaseUser,
    announcement_id: int,
) -> AnnouncementRead:
    announcement = (
        Announcement.objects.filter(
            pk=announcement_id,
            status=Announcement.Status.PUBLISHED,
            building__units__unit_residents__resident=resident,
            building__units__unit_residents__moved_out_at__isnull=True,
        )
        .distinct()
        .first()
    )

    if announcement is None:
        raise AnnouncementNotFoundError()

    read_record, _ = AnnouncementRead.objects.get_or_create(
        announcement=announcement,
        resident=resident,
    )

    return read_record
