from django.contrib.auth.base_user import AbstractBaseUser
from django.db.models import Count, Prefetch, QuerySet

from apps.polls.models import Poll, PollOption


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


def get_poll_results_for_manager(
    *,
    manager: AbstractBaseUser,
    poll_id: int,
) -> dict | None:
    poll = (
        Poll.objects.filter(
            pk=poll_id,
            building__manager=manager,
        )
        .select_related("building")
        .prefetch_related(
            Prefetch(
                "options",
                queryset=PollOption.objects.annotate(
                    vote_count=Count("votes"),
                ).order_by("id"),
            ),
        )
        .first()
    )

    if poll is None:
        return None

    options = list(poll.options.all())
    total_votes = sum(option.vote_count for option in options)

    return {
        "id": poll.id,
        "building_id": poll.building_id,
        "building_name": poll.building.name,
        "question": poll.question,
        "status": poll.status,
        "total_votes": total_votes,
        "options": [
            {
                "id": option.id,
                "text": option.text,
                "vote_count": option.vote_count,
                "percentage": (
                    round(option.vote_count * 100 / total_votes, 2)
                    if total_votes
                    else 0.0
                ),
            }
            for option in options
        ],
    }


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
