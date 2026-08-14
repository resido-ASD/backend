from django.contrib.auth.base_user import AbstractBaseUser
from django.db import transaction

from apps.announcements.exceptions import (
    AnnouncementAccessDeniedError,
    AnnouncementNotFoundError,
    BuildingNotFoundError,
    InvalidAnnouncementTransitionError,
)
from apps.announcements.models import Announcement
from apps.buildings.models import Building


@transaction.atomic
def create_announcement(
    *,
    manager: AbstractBaseUser,
    building_id: int,
    title: str,
    content: str,
) -> Announcement:
    building = Building.objects.filter(pk=building_id).first()

    if building is None:
        raise BuildingNotFoundError()

    if building.manager_id != manager.pk:
        raise AnnouncementAccessDeniedError()

    return Announcement.objects.create(
        building=building,
        author=manager,
        title=title,
        content=content,
        status=Announcement.Status.PUBLISHED,
    )


def _get_locked_announcement(
    *,
    manager: AbstractBaseUser,
    announcement_id: int,
) -> Announcement:
    announcement = (
        Announcement.objects.select_for_update()
        .select_related("building", "author")
        .filter(
            pk=announcement_id,
            building__manager=manager,
        )
        .first()
    )

    if announcement is None:
        raise AnnouncementNotFoundError()

    return announcement


@transaction.atomic
def update_announcement(
    *,
    manager: AbstractBaseUser,
    announcement_id: int,
    title: str | None = None,
    content: str | None = None,
) -> Announcement:
    announcement = _get_locked_announcement(
        manager=manager,
        announcement_id=announcement_id,
    )

    if announcement.status == Announcement.Status.ARCHIVED:
        raise InvalidAnnouncementTransitionError()

    update_fields = ["updated_at"]

    if title is not None:
        announcement.title = title
        update_fields.append("title")

    if content is not None:
        announcement.content = content
        update_fields.append("content")

    announcement.save(update_fields=update_fields)

    return announcement


@transaction.atomic
def delete_announcement(
    *,
    manager: AbstractBaseUser,
    announcement_id: int,
) -> None:
    announcement = _get_locked_announcement(
        manager=manager,
        announcement_id=announcement_id,
    )
    announcement.delete()
