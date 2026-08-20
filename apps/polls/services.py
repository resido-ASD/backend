from collections.abc import Iterable

from django.contrib.auth.base_user import AbstractBaseUser
from django.db import IntegrityError, transaction

from apps.buildings.models import Building, UnitResident
from apps.polls.exceptions import (
    BuildingNotFoundError,
    DuplicateVoteError,
    InsufficientPollOptionsError,
    InvalidPollOptionError,
    InvalidPollOptionSelectionError,
    InvalidPollQuestionError,
    InvalidPollTransitionError,
    InvalidTextResponseError,
    PollClosedError,
    PollNotFoundError,
)
from apps.polls.models import Poll, PollOption, Vote


MIN_POLL_OPTIONS = 2


def _normalize_text(value) -> str:
    if value is None:
        return ""

    return str(value).strip()


@transaction.atomic
def create_poll(
    *,
    building: Building,
    question: str,
    option_texts: Iterable[str],
    description: str = "",
    has_text_box: bool = False,
) -> Poll:
    normalized_question = _normalize_text(question)

    if not normalized_question:
        raise InvalidPollQuestionError(
            "Poll question cannot be blank.",
        )

    normalized_options = [
        _normalize_text(option_text)
        for option_text in option_texts
    ]

    if len(normalized_options) < MIN_POLL_OPTIONS:
        raise InsufficientPollOptionsError(
            "A poll must have at least two options.",
        )

    if any(not option_text for option_text in normalized_options):
        raise InvalidPollOptionError(
            "Poll options cannot be blank.",
        )

    poll = Poll.objects.create(
        building=building,
        question=normalized_question,
        description=_normalize_text(description),
        has_text_box=has_text_box,
        status=Poll.Status.OPEN,
    )

    PollOption.objects.bulk_create(
        [
            PollOption(
                poll=poll,
                text=option_text,
            )
            for option_text in normalized_options
        ],
    )

    return poll


@transaction.atomic
def create_poll_for_manager(
    *,
    manager: AbstractBaseUser,
    building_id: int,
    question: str,
    option_texts: Iterable[str],
    description: str = "",
    has_text_box: bool = False,
) -> Poll:
    building = Building.objects.filter(
        pk=building_id,
        manager=manager,
    ).first()

    if building is None:
        raise BuildingNotFoundError()

    return create_poll(
        building=building,
        question=question,
        option_texts=option_texts,
        description=description,
        has_text_box=has_text_box,
    )

@transaction.atomic
def cast_vote(
    *,
    resident: AbstractBaseUser,
    poll_id: int,
    option_id: int,
    text_response: str = "",
) -> Vote:
    active_building_ids = UnitResident.objects.filter(
        resident=resident,
        moved_out_at__isnull=True,
    ).values("unit__building_id")

    poll = (
        Poll.objects.select_for_update(of=("self",))
        .filter(
            pk=poll_id,
            building_id__in=active_building_ids,
        )
        .first()
    )

    if poll is None:
        raise PollNotFoundError()

    if poll.status != Poll.Status.OPEN:
        raise PollClosedError()

    option = PollOption.objects.filter(
        pk=option_id,
        poll=poll,
    ).first()

    if option is None:
        raise InvalidPollOptionSelectionError()

    normalized_text_response = _normalize_text(text_response)

    if normalized_text_response and not poll.has_text_box:
        raise InvalidTextResponseError()

    if Vote.objects.filter(
        poll=poll,
        voter=resident,
    ).exists():
        raise DuplicateVoteError()

    try:
        with transaction.atomic():
            return Vote.objects.create(
                poll=poll,
                option=option,
                voter=resident,
                text_response=normalized_text_response,
            )
    except IntegrityError as exc:
        raise DuplicateVoteError() from exc


@transaction.atomic
def close_poll_for_manager(
    *,
    manager: AbstractBaseUser,
    poll_id: int,
) -> Poll:
    poll = (
        Poll.objects.select_for_update(of=("self",))
        .filter(
            pk=poll_id,
            building__manager=manager,
        )
        .first()
    )

    if poll is None:
        raise PollNotFoundError()

    if poll.status != Poll.Status.OPEN:
        raise InvalidPollTransitionError()

    poll.status = Poll.Status.CLOSED
    poll.save(update_fields=("status", "updated_at"))

    return poll
