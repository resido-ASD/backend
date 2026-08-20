from rest_framework import serializers

from apps.polls.models import Poll


class PollOptionSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    text = serializers.CharField(read_only=True)


class CreatePollSerializer(serializers.Serializer):
    building_id = serializers.IntegerField(min_value=1)
    question = serializers.CharField(
        max_length=255,
        allow_blank=False,
    )
    description = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
    )
    has_text_box = serializers.BooleanField(
        required=False,
        default=False,
    )
    options = serializers.ListField(
        child=serializers.CharField(
            max_length=255,
            allow_blank=False,
        ),
        min_length=2,
        allow_empty=False,
    )


class ManagerPollSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    building_id = serializers.IntegerField(read_only=True)
    building_name = serializers.CharField(
        source="building.name",
        read_only=True,
    )
    question = serializers.CharField(read_only=True)
    description = serializers.CharField(read_only=True)
    has_text_box = serializers.BooleanField(read_only=True)
    status = serializers.ChoiceField(
        choices=Poll.Status.choices,
        read_only=True,
    )
    options = PollOptionSerializer(
        many=True,
        read_only=True,
    )
    created_at = serializers.DateTimeField(read_only=True)
    updated_at = serializers.DateTimeField(read_only=True)

class ResidentPollSerializer(ManagerPollSerializer):
    pass


class CastVoteSerializer(serializers.Serializer):
    option_id = serializers.IntegerField(min_value=1)
    text_response = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
    )


class ResidentVoteSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    poll_id = serializers.IntegerField(read_only=True)
    option_id = serializers.IntegerField(read_only=True)
    text_response = serializers.CharField(read_only=True)
    created_at = serializers.DateTimeField(read_only=True)


class PollOptionResultSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    text = serializers.CharField(read_only=True)
    vote_count = serializers.IntegerField(read_only=True)
    percentage = serializers.FloatField(read_only=True)


class ManagerPollResultsSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    building_id = serializers.IntegerField(read_only=True)
    building_name = serializers.CharField(read_only=True)
    question = serializers.CharField(read_only=True)
    status = serializers.ChoiceField(
        choices=Poll.Status.choices,
        read_only=True,
    )
    total_votes = serializers.IntegerField(read_only=True)
    options = PollOptionResultSerializer(
        many=True,
        read_only=True,
    )
