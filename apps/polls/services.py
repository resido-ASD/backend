from collections.abc import Iterable

from django.db import transaction

from apps.buildings.models import Building

from .exceptions import (
    InsufficientPollOptionsError,
    InvalidPollOptionError,
    InvalidPollQuestionError,
)
from .models import Poll, PollOption


MIN_POLL_OPTIONS = 2


def _normalize_text(value):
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
            "Poll question cannot be blank."
        )

    normalized_options = [
        _normalize_text(option_text)
        for option_text in option_texts
    ]

    if len(normalized_options) < MIN_POLL_OPTIONS:
        raise InsufficientPollOptionsError(
            "A poll must have at least two options."
        )

    if any(not option_text for option_text in normalized_options):
        raise InvalidPollOptionError(
            "Poll options cannot be blank."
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
        ]
    )

    return poll