from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Count, Prefetch, Q, QuerySet
from rest_framework.exceptions import NotFound, ValidationError

from apps.messenger.models import Conversation, Message


def list_user_conversations(*, user) -> QuerySet:
    latest_message = (
        Message.objects.select_related("sender")
        .order_by("-sent_at", "-pk")
    )

    return (
        Conversation.objects.filter(
            Q(participant_one=user) | Q(participant_two=user)
        )
        .annotate(
            unread_count=Count(
                "messages",
                filter=Q(messages__is_read=False)
                & ~Q(messages__sender=user),
                distinct=True,
            )
        )
        .select_related("participant_one", "participant_two")
        .prefetch_related(
            Prefetch(
                "messages",
                queryset=latest_message,
                to_attr="latest_messages",
            )
        )
        .order_by("-updated_at", "-pk")
    )


@transaction.atomic
def get_or_create_conversation(*, user, participant_id: int) -> Conversation:
    User = get_user_model()

    if user.pk == participant_id:
        raise ValidationError(
            {"participant_id": "You cannot start a conversation with yourself."}
        )

    try:
        participant = User.objects.get(
            pk=participant_id,
            is_active=True,
        )
    except User.DoesNotExist as exc:
        raise NotFound("The selected user was not found.") from exc

    first_id, second_id = sorted((user.pk, participant.pk))
    conversation, _ = Conversation.objects.get_or_create(
        participant_one_id=first_id,
        participant_two_id=second_id,
    )
    return conversation


def get_user_conversation(*, user, conversation_id: int) -> Conversation:
    try:
        return Conversation.objects.get(
            Q(participant_one=user) | Q(participant_two=user),
            pk=conversation_id,
        )
    except Conversation.DoesNotExist as exc:
        raise NotFound("Conversation not found.") from exc


def list_conversation_messages(
    *,
    user,
    conversation_id: int,
) -> QuerySet:
    conversation = get_user_conversation(
        user=user,
        conversation_id=conversation_id,
    )
    return Message.objects.filter(
        conversation=conversation,
    ).select_related("sender")


@transaction.atomic
def mark_conversation_messages_read(*, user, conversation_id: int) -> int:
    conversation = get_user_conversation(
        user=user,
        conversation_id=conversation_id,
    )
    updated_count = Message.objects.filter(
        conversation=conversation,
        is_read=False,
    ).exclude(sender=user).update(is_read=True)
    return updated_count


@transaction.atomic
def send_message(
    *,
    user,
    conversation_id: int,
    text: str,
) -> Message:
    conversation = get_user_conversation(
        user=user,
        conversation_id=conversation_id,
    )
    message = Message(
        conversation=conversation,
        sender=user,
        text=text,
    )
    message.save()

    conversation.save(update_fields=("updated_at",))
    return message
