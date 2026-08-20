from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q
from django.utils.translation import gettext_lazy as _


class Conversation(models.Model):
    participant_one = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="conversations_as_first_participant",
    )
    participant_two = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="conversations_as_second_participant",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-updated_at",)
        constraints = [
            models.CheckConstraint(
                check=~Q(participant_one=F("participant_two")),
                name="conversation_participants_different",
            ),
            models.CheckConstraint(
                check=Q(participant_one__lt=F("participant_two")),
                name="conversation_participants_canonical_order",
            ),
            models.UniqueConstraint(
                fields=("participant_one", "participant_two"),
                name="unique_direct_conversation",
            ),
        ]
        indexes = [
            models.Index(
                fields=("participant_one", "updated_at"),
                name="conversation_one_updated_idx",
            ),
            models.Index(
                fields=("participant_two", "updated_at"),
                name="conversation_two_updated_idx",
            ),
        ]

    def clean(self):
        super().clean()

        if (
            self.participant_one_id
            and self.participant_two_id
            and self.participant_one_id == self.participant_two_id
        ):
            raise ValidationError(
                _("A conversation must have two different participants.")
            )

    def save(self, *args, **kwargs):
        if (
            self.participant_one_id
            and self.participant_two_id
            and self.participant_one_id > self.participant_two_id
        ):
            self.participant_one_id, self.participant_two_id = (
                self.participant_two_id,
                self.participant_one_id,
            )

        self.full_clean()
        return super().save(*args, **kwargs)

    def has_participant(self, user_id: int) -> bool:
        return user_id in {
            self.participant_one_id,
            self.participant_two_id,
        }

    def __str__(self):
        return (
            f"Conversation {self.pk}: "
            f"{self.participant_one} and {self.participant_two}"
        )


class Message(models.Model):
    conversation = models.ForeignKey(
        Conversation,
        on_delete=models.CASCADE,
        related_name="messages",
    )
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="sent_messages",
    )
    text = models.TextField()
    sent_at = models.DateTimeField(auto_now_add=True)
    is_read = models.BooleanField(default=False)

    class Meta:
        ordering = ("sent_at", "pk")
        indexes = [
            models.Index(
                fields=("conversation", "sent_at"),
                name="message_conversation_sent_idx",
            ),
            models.Index(
                fields=("conversation", "is_read"),
                name="message_conversation_read_idx",
            ),
        ]

    def clean(self):
        super().clean()

        if self.sender_id and self.conversation_id:
            if not self.conversation.has_participant(self.sender_id):
                raise ValidationError(
                    {"sender": _("The sender must be a conversation participant.")}
                )

        if not self.text or not self.text.strip():
            raise ValidationError({"text": _("Message text cannot be empty.")})

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        return f"Message {self.pk} in conversation {self.conversation_id}"
