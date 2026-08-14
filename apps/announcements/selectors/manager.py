from django.contrib.auth.base_user import AbstractBaseUser
from django.db.models import QuerySet

from apps.announcements.models import Announcement


def list_announcements_for_manager(
    *,
    manager: AbstractBaseUser,
) -> QuerySet:
    return (
        Announcement.objects.filter(building__manager=manager)
        .select_related("building", "author")
        .order_by("-created_at")
    )


def get_announcement_for_manager(
    *,
    manager: AbstractBaseUser,
    announcement_id: int,
) -> Announcement | None:
    return (
        Announcement.objects.filter(
            pk=announcement_id,
            building__manager=manager,
        )
        .select_related("building", "author")
        .first()
    )
