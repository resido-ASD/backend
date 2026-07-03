from rest_framework import serializers

from apps.accounts.api.serializers.user import UserSummarySerializer


class ServiceRequestListSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    title = serializers.CharField(read_only=True)
    description = serializers.CharField(read_only=True)
    status = serializers.CharField(read_only=True)

    resident = UserSummarySerializer(read_only=True)
    assigned_worker = UserSummarySerializer(
        read_only=True,
        allow_null=True,
    )

    building_id = serializers.IntegerField(read_only=True)
    unit_id = serializers.IntegerField(
        read_only=True,
        allow_null=True,
    )

    created_at = serializers.DateTimeField(read_only=True)
    updated_at = serializers.DateTimeField(read_only=True)