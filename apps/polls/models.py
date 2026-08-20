from django.conf import settings
from django.db import models
from django.db.models import Q


class Poll(models.Model):
    class Status(models.TextChoices):
        OPEN = "OPEN", "Open"
        CLOSED = "CLOSED", "Closed"

    building = models.ForeignKey(
        "buildings.Building",
        on_delete=models.CASCADE,
        related_name="polls",
    )
    question = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    has_text_box = models.BooleanField(default=False)
    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.OPEN,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at",)
        constraints = [
            models.CheckConstraint(
                check=Q(status__in=("OPEN", "CLOSED")),
                name="poll_valid_status",
            ),
            models.CheckConstraint(
                check=~Q(question=""),
                name="poll_question_not_empty",
            ),
        ]

    def __str__(self):
        return self.question


class PollOption(models.Model):
    poll = models.ForeignKey(
        Poll,
        on_delete=models.CASCADE,
        related_name="options",
    )
    text = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("id",)
        constraints = [
            models.CheckConstraint(
                check=~Q(text=""),
                name="poll_option_text_not_empty",
            ),
        ]

    def __str__(self):
        return self.text


class Vote(models.Model):
    poll = models.ForeignKey(
        Poll,
        on_delete=models.CASCADE,
        related_name="votes",
    )
    option = models.ForeignKey(
        PollOption,
        on_delete=models.CASCADE,
        related_name="votes",
    )
    voter = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="poll_votes",
    )
    text_response = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("created_at",)
        constraints = [
            models.UniqueConstraint(
                fields=("poll", "voter"),
                name="unique_vote_per_user_per_poll",
            ),
        ]

    def __str__(self):
        return f"Vote #{self.pk} on poll #{self.poll_id}"