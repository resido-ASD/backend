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