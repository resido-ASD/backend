from rest_framework import serializers

from apps.announcements.models import Announcement


class CreateAnnouncementSerializer(serializers.Serializer):
    building_id = serializers.IntegerField(min_value=1)
    title = serializers.CharField(max_length=200, allow_blank=False)
    content = serializers.CharField(allow_blank=False)


class UpdateAnnouncementSerializer(serializers.Serializer):
    title = serializers.CharField(
        max_length=200,
        allow_blank=False,
        required=False,
    )
    content = serializers.CharField(allow_blank=False, required=False)

    def validate(self, attrs):
        if not attrs:
            raise serializers.ValidationError(
                "At least one of title or content must be provided.",
            )

        return attrs


class ManagerAnnouncementSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    building_id = serializers.IntegerField(read_only=True)
    building_name = serializers.CharField(
        source="building.name",
        read_only=True,
    )
    author_id = serializers.IntegerField(read_only=True)
    author_username = serializers.CharField(
        source="author.username",
        read_only=True,
    )
    title = serializers.CharField(read_only=True)
    content = serializers.CharField(read_only=True)
    status = serializers.ChoiceField(
        choices=Announcement.Status.choices,
        read_only=True,
    )
    published_at = serializers.DateTimeField(read_only=True)
    created_at = serializers.DateTimeField(read_only=True)
    updated_at = serializers.DateTimeField(read_only=True)
