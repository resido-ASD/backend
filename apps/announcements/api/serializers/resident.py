from rest_framework import serializers


class ResidentAnnouncementSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    building_id = serializers.IntegerField(read_only=True)
    building_name = serializers.CharField(
        source="building.name",
        read_only=True,
    )
    author_username = serializers.CharField(
        source="author.username",
        read_only=True,
    )
    title = serializers.CharField(read_only=True)
    content = serializers.CharField(read_only=True)
    published_at = serializers.DateTimeField(read_only=True)
    updated_at = serializers.DateTimeField(read_only=True)
    is_read = serializers.BooleanField(read_only=True)
    read_at = serializers.DateTimeField(
        source="resident_read_at",
        read_only=True,
        allow_null=True,
    )


class UnreadAnnouncementCountSerializer(serializers.Serializer):
    unread_count = serializers.IntegerField(read_only=True)


class AnnouncementReadSerializer(serializers.Serializer):
    announcement_id = serializers.IntegerField(read_only=True)
    is_read = serializers.BooleanField(read_only=True)
    read_at = serializers.DateTimeField(read_only=True)
