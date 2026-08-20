from rest_framework import serializers

from apps.accounts.api.serializers.user import UserSummarySerializer
from apps.messenger.models import Conversation, Message


class ConversationCreateSerializer(serializers.Serializer):
    participant_id = serializers.IntegerField(min_value=1)


class MessageCreateSerializer(serializers.Serializer):
    text = serializers.CharField(
        allow_blank=False,
        trim_whitespace=True,
    )


class MarkReadResponseSerializer(serializers.Serializer):
    marked_count = serializers.IntegerField(read_only=True)


class MessageSerializer(serializers.ModelSerializer):
    sender = UserSummarySerializer(read_only=True)

    class Meta:
        model = Message
        fields = (
            "id",
            "conversation",
            "sender",
            "text",
            "sent_at",
            "is_read",
        )
        read_only_fields = fields


class ConversationSerializer(serializers.ModelSerializer):
    participant_one = UserSummarySerializer(read_only=True)
    participant_two = UserSummarySerializer(read_only=True)
    last_message = serializers.SerializerMethodField()
    unread_count = serializers.SerializerMethodField()

    class Meta:
        model = Conversation
        fields = (
            "id",
            "participant_one",
            "participant_two",
            "created_at",
            "updated_at",
            "last_message",
            "unread_count",
        )
        read_only_fields = fields

    def get_last_message(self, conversation):
        latest_messages = getattr(conversation, "latest_messages", ())
        message = next(iter(latest_messages), None)
        if message is None:
            return None
        return MessageSerializer(instance=message).data

    def get_unread_count(self, conversation):
        return getattr(conversation, "unread_count", 0)
