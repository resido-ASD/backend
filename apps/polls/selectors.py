from django.contrib.auth.base_user import AbstractBaseUser
from django.db.models import QuerySet

from apps.polls.models import Poll


def list_polls_for_manager(
    *,
    manager: AbstractBaseUser,
) -> QuerySet[Poll]:
    return (
        Poll.objects.filter(building__manager=manager)
        .select_related("building")
        .prefetch_related("options")
        .order_by("-created_at")
    )


def get_poll_for_manager(
    *,
    manager: AbstractBaseUser,
    poll_id: int,
) -> Poll | None:
    return (
        Poll.objects.filter(
            pk=poll_id,
            building__manager=manager,
        )
        .select_related("building")
        .prefetch_related("options")
        .first()
    )

def _resident_polls(
    *,
    resident: AbstractBaseUser,
) -> QuerySet[Poll]:
    return (
        Poll.objects.filter(
            building__units__unit_residents__resident=resident,
            building__units__unit_residents__moved_out_at__isnull=True,
        )
        .select_related("building")
        .prefetch_related("options")
        .distinct()
    )


def list_polls_for_resident(
    *,
    resident: AbstractBaseUser,
) -> QuerySet[Poll]:
    return _resident_polls(
        resident=resident,
    ).order_by("-created_at", "-id")


def get_poll_for_resident(
    *,
    resident: AbstractBaseUser,
    poll_id: int,
) -> Poll | None:
    return _resident_polls(
        resident=resident,
    ).filter(pk=poll_id).first()